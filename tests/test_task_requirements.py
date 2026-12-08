"""Regression tests for the Rebase Slate replay contract fixes.

Covers the task requirements:
* equivalent fragment packaging/ordering yields identical exact values;
* examples/repacked.ndjson and examples/rotation.ndjson settle correctly;
* every installed audit sees a compliant, inclusion-maximal deliverable
  slate containing all taken tickets;
* blocked campaigns suspend prediction/new claims and recover on a later
  legal audit;
* withdrawn and cross-campaign reused names follow the existing contract;
* 768 consecutive same-named shifts produce correct receipts.
"""
import io
import json
import random
import unittest
from pathlib import Path

from rebase_slate.__main__ import run
from rebase_slate.slate.campaign import Campaign
from rebase_slate.slate.selection import choose_slate
from rebase_slate.numeric.projection import vector

BASE = Path(__file__).resolve().parents[1]
Q = 1 << 20


def replay_path(relative):
    with (BASE / relative).open('rb') as source:
        output = io.StringIO()
        assert run(source, output) == 0
    return [json.loads(line) for line in output.getvalue().splitlines()]


def tape(*requests):
    return io.BytesIO(b''.join(
        json.dumps(req, separators=(',', ':')).encode() + b'\n' for req in requests))


def replay_requests(*requests):
    output = io.StringIO()
    assert run(tape(*requests), output) == 0
    return [json.loads(line) for line in output.getvalue().splitlines()]


class TestFragmentEquivalence(unittest.TestCase):
    def test_repacked_packages_are_exactly_equal(self):
        folded = vector(2, [[1, [[0, 2]]]])
        parts = vector(2, [[1, [[0, 1]]], [1, [[0, 1]]]])
        self.assertEqual(folded, parts)
        self.assertEqual(folded, (Q, 0))

    def test_split_reorder_and_renormalize_are_invariant(self):
        rng = random.Random(9137)
        for _ in range(500):
            width = rng.randint(1, 8)
            terms = []
            logical = [0] * width
            for _ in range(rng.randint(1, 24)):
                col = rng.randrange(width)
                shift = rng.randint(0, 20)
                mantissa = rng.randint(-300, 300)
                terms.append((col, mantissa, shift))
                logical[col] += mantissa * (1 << (20 - shift))
            canonical = [[s, [[c, m]]] for c, m, s in terms]
            rng.shuffle(canonical)
            repacked = []
            for c, m, s in terms:
                style = rng.randrange(3)
                if style == 0:
                    repacked.append([s, [[c, m]]])
                elif style == 1 and s < 20:
                    repacked.append([s + 1, [[c, 2 * m]]])
                else:
                    first = rng.randint(-40, 40)
                    repacked.append([s, [[c, first], [c, m - first]]])
            rng.shuffle(repacked)
            self.assertEqual(vector(width, canonical), tuple(logical))
            self.assertEqual(vector(width, repacked), tuple(logical))


class TestPublicExamples(unittest.TestCase):
    def test_repacked_two_packagings_deliver_identical_weights(self):
        receipts = replay_path(Path('examples') / 'repacked.ndjson')
        offers = [r for r in receipts if r['event'] == 'offer']
        takes = [r for r in receipts if r['event'] == 'take']
        self.assertEqual([o['alone_q'] for o in offers], [[Q], [Q]])
        self.assertEqual([t['weights_q'] for t in takes], [[Q, 0], [Q, 0]])
        self.assertEqual([t['ticket'] for t in takes], ['folded', 'parts'])

    def test_rotation_settles_to_compliant_maximal_slate(self):
        r = replay_path(Path('examples') / 'rotation.ndjson')
        self.assertEqual(len(r), 10)
        refresh = r[5]
        self.assertEqual(refresh['revision'], 1)
        self.assertEqual(refresh['before_q'], [-2 * Q, 0])
        self.assertEqual(refresh['withdrawn'], ['b'])
        self.assertEqual(refresh['staged'], ['pin', 'a'])
        self.assertEqual(refresh['claimed'], ['pin'])
        self.assertFalse(refresh['blocked'])
        predict = r[6]
        self.assertFalse(predict['blocked'])
        self.assertEqual(predict['scores_q'], [['r', 0], ['s', Q]])
        for _name, value in predict['scores_q']:
            self.assertLessEqual(abs(value), Q)
        self.assertEqual(r[7]['event'], 'take')
        self.assertEqual(r[7]['ticket'], 'a')
        self.assertEqual(r[7]['weights_q'], [-2 * Q, Q])
        self.assertEqual(r[8], {'event': 'error', 'op': 'take', 'code': 'no_ticket'})
        self.assertEqual(r[9], {'event': 'end', 'label': 'slate', 'revision': 1,
                                 'issued': 3, 'active': 2, 'taken': 2, 'blocked': False})


class TestSelectionOracle(unittest.TestCase):
    def test_solver_matches_bruteforce_objective(self):
        rng = random.Random(20261208)

        def brute(entries, claimed, limit):
            n = len(entries)
            if n == 0:
                return 0
            claimed_mask = 0
            for i, (name, _) in enumerate(entries):
                if name in claimed:
                    claimed_mask |= 1 << i
            best = None
            for mask in range(1 << n):
                if mask & claimed_mask != claimed_mask:
                    continue
                total = [0] * len(entries[0][1])
                for i, (_name, scores) in enumerate(entries):
                    if mask >> i & 1:
                        for row, value in enumerate(scores):
                            total[row] += value
                if all(-limit <= v <= limit for v in total):
                    key = (mask.bit_count(), -mask)
                    if best is None or key > best[0]:
                        best = (key, mask)
            return None if best is None else best[1]

        for n in range(0, 11):
            for rows in (1, 3):
                for _ in range(120):
                    entries = [(f'n{i}', tuple(rng.randint(-6, 6) for _ in range(rows)))
                               for i in range(n)]
                    claimed = {f'n{i}' for i in range(n) if rng.random() < 0.35}
                    limit = rng.randint(0, 9)
                    kept, blocked = choose_slate(entries, claimed, limit)
                    expected_mask = brute(entries, claimed, limit)
                    if expected_mask is None:
                        self.assertTrue(blocked)
                        self.assertEqual(kept, ())
                    else:
                        self.assertFalse(blocked)
                        expected = tuple(entries[i][0] for i in range(n)
                                         if expected_mask >> i & 1)
                        self.assertEqual(kept, expected)


class TestCampaignSettlement(unittest.TestCase):
    def test_offer_admits_whole_slate_not_alone_projection(self):
        campaign = Campaign('slate', 1, 100, [['r', [1]]])
        self.assertTrue(campaign.offer('t1', 'w', [[20, [[0, 60]]]])['issued'])
        # t2 alone fits (60 <= 100) but the combined slate is 120 > 100.
        held = campaign.offer('t2', 'w', [[20, [[0, 60]]]])
        self.assertFalse(held['issued'])
        self.assertNotIn('t2', campaign.book.spent)
        # The held name can be retried with a payload that completes exactly
        # at the endpoint (60 + 40 == 100).
        granted = campaign.offer('t2', 'w', [[20, [[0, 40]]]])
        self.assertTrue(granted['issued'])
        self.assertEqual(campaign.take('t2', 'w')['weights_q'], (40,))
        self.assertEqual(campaign.predict()['scores_q'], [('r', 100)])

    def test_blocked_suspends_and_later_audit_recovers(self):
        campaign = Campaign('block', 1, 100, [['r', [1]]])
        campaign.offer('pin', 'w', [[20, [[0, 5]]]])
        campaign.take('pin', 'w')
        change = campaign.refresh([['big', [1000]]])
        self.assertTrue(change['blocked'])
        self.assertEqual(change['withdrawn'], [])
        self.assertEqual(change['staged'], ['pin'])
        self.assertEqual(campaign.predict()['scores_q'], None)
        held = campaign.offer('new', 'w', [[20, [[0, 1]]]])
        self.assertFalse(held['issued'])
        with self.assertRaisesRegex(Exception, 'no_ticket'):
            campaign.take('pin', 'w')
        recovery = campaign.refresh([['ok', [1]]])
        self.assertFalse(recovery['blocked'])
        self.assertEqual(recovery['withdrawn'], [])
        self.assertEqual(campaign.predict()['scores_q'], [('ok', 5)])
        self.assertTrue(campaign.offer('new', 'w', [[20, [[0, 1]]]])['issued'])
        self.assertEqual(campaign.take('new', 'w')['weights_q'], (1,))

    def test_withdrawn_name_is_spent_and_cannot_be_retaken(self):
        receipts = replay_path(Path('examples') / 'rotation.ndjson')
        # Through the Campaign API the same contract settles directly.
        campaign = Campaign('slate', 2, Q, [['r', [0, 0]], ['s', [0, 0]]])
        campaign.offer('pin', 'pin', [[0, [[0, 2], [1, 0]]]])
        campaign.take('pin', 'pin')
        campaign.offer('a', 'a', [[0, [[0, -2], [1, 1]]]])
        campaign.offer('b', 'b', [[0, [[0, -2], [1, -1]]]])
        change = campaign.refresh([['r', [1, 0]], ['s', [0, 1]]])
        self.assertEqual(change['withdrawn'], ['b'])
        with self.assertRaisesRegex(Exception, 'no_ticket'):
            campaign.take('b', 'b')
        with self.assertRaisesRegex(Exception, 'spent_ticket'):
            campaign.offer('b', 'b', [[0, [[0, 1]]]])
        # The retained ticket keeps delivering its exact weights.
        self.assertEqual(campaign.take('a', 'a')['weights_q'], (-2 * Q, Q))
        self.assertEqual(receipts[8]['code'], 'no_ticket')


class Test768SameNameShifts(unittest.TestCase):
    def test_768_consecutive_reused_name_shifts(self):
        requests = []
        for _ in range(768):
            requests.extend([
                {'op': 'start', 'label': 'shift', 'width': 1, 'limit_q': Q,
                 'rows': [['r', [0]]]},
                {'op': 'offer', 'ticket': 'same', 'worker': 'w',
                 'blocks': [[0, [[0, 1]]]]},
                {'op': 'take', 'ticket': 'same', 'worker': 'w'},
                {'op': 'refresh', 'rows': [['r', [1]]]},
                {'op': 'predict'},
                {'op': 'end'},
            ])
        receipts = replay_requests(*requests)
        self.assertEqual(len(receipts), 768 * 6)
        self.assertEqual(sum(r['event'] == 'start' for r in receipts), 768)
        self.assertEqual(sum(r['event'] == 'end' for r in receipts), 768)
        takes = [r for r in receipts if r['event'] == 'take']
        predicts = [r for r in receipts if r['event'] == 'predict']
        refreshes = [r for r in receipts if r['event'] == 'refresh']
        self.assertEqual(len(takes), 768)
        self.assertTrue(all(t['weights_q'] == [Q] for t in takes))
        self.assertTrue(all(p['scores_q'] == [['r', Q]] for p in predicts))
        self.assertTrue(all(not r['blocked'] and r['staged'] == ['same']
                            and r['withdrawn'] == [] for r in refreshes))
        ends = [r for r in receipts if r['event'] == 'end']
        self.assertTrue(all(e['issued'] == 1 and e['active'] == 1 and e['taken'] == 1
                            and e['blocked'] is False for e in ends))


if __name__ == '__main__':
    unittest.main()
