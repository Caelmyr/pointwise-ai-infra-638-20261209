import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from rebase_slate.slate.report import summarize
from rebase_slate.stream.client import ReplayError, child_client
from rebase_slate.stream.contract import Bad
from rebase_slate.stream.replay import compare, run


BASE = Path(__file__).resolve().parents[1]
COMMAND = [sys.executable,'-B','-m','rebase_slate']


def tape(*rows):
    return io.BytesIO(b''.join(json.dumps(row).encode()+b'\n' for row in rows))


def begin(label='campaign'):
    return {'op':'start','width':1,'label':label,'limit_q':0,'rows':[['sample',[0]]]}


class TestPacedReplay(unittest.TestCase):
    def test_an_open_pipe_can_get_each_receipt(self):
        request = tape(begin(),{'op':'predict'},{'op':'end'})
        sink = io.BytesIO()
        with child_client(COMMAND,1,3) as client:
            count, longest = run(client,request,None,sink)
        self.assertEqual(count,3)
        self.assertLess(longest,3)
        rows = list(map(json.loads,sink.getvalue().splitlines()))
        self.assertEqual([row['event'] for row in rows],['start','predict','end'])
        self.assertEqual(rows[1]['scores_q'],[['sample',0]])

    def test_paced_replay_compares_saved_results(self):
        want = tape({'event':'start','label':'campaign','revision':0},
                    {'event':'end','label':'campaign','revision':0,'issued':0,'active':0,'taken':0,'blocked':False})
        sink = io.BytesIO()
        with child_client(COMMAND,7,3) as client:
            count, _ = run(client,tape(begin(),{'op':'end'}),want,sink)
        self.assertEqual(count,2)
        self.assertEqual(len(sink.getvalue().splitlines()),2)

    def test_short_or_incorrect_recorded_result_is_rejected(self):
        for expected in (tape(),tape({'event':'start','label':'wrong','revision':0})):
            with self.subTest(expect=expected), self.assertRaises(ReplayError):
                with child_client(COMMAND,4000,3) as client:
                    run(client,tape(begin()),expected,io.BytesIO())

    def test_semantic_compare_ignores_json_key_order(self):
        one = b'{"event":"error","op":"take","code":"no_ticket"}'
        two = b'{ "code":"no_ticket", "event":"error", "op":"take" }'
        self.assertIsNone(compare(one,two))
        with self.assertRaisesRegex(ReplayError,'receipt differs'):
            compare(one,two.replace(b'no_ticket',b'already_taken'))

    def test_child_quitting_without_receipt_reports_failure(self):
        child = [sys.executable,'-c','import sys; sys.stdin.readline()']
        with self.assertRaisesRegex(ReplayError,'closed output'):
            with child_client(child,1,3) as client:
                client.request(b'anything')


class TestReceiptSummary(unittest.TestCase):
    def test_summarize_actual_cli_prediction_and_hold(self):
        req = tape(begin(),{'op':'offer','ticket':'held','worker':'w','blocks':[[0,[[0,1]]]]},
                   {'op':'take','ticket':'wrong','worker':'w'},{'op':'predict'},{'op':'end'})
        actual = subprocess.run(COMMAND,input=req.getvalue(),capture_output=True,cwd=BASE,check=True)
        report = list(summarize(io.BytesIO(actual.stdout)))
        self.assertEqual(len(report),1)
        self.assertTrue(report[0]['complete'])
        self.assertEqual(report[0]['issued'],1)
        self.assertEqual(report[0]['taken'],0)
        self.assertEqual(report[0]['served_predictions'],1)
        self.assertEqual(report[0]['errors'],{'no_ticket':1})

    def test_summary_marks_truncated_capture(self):
        receipt = tape({'event':'start','label':'x','revision':0},
                       {'event':'predict','revision':0,'blocked':False,'scores_q':[['large',-999]]})
        summary, = summarize(receipt)
        self.assertFalse(summary['complete'])
        self.assertEqual(summary['peak_abs_q'],999)

    def test_wrong_end_label_rejected(self):
        receipt = tape({'event':'start','label':'x'},{'event':'end','label':'y'})
        with self.assertRaisesRegex(Bad,'line 2: different_end_label'):
            list(summarize(receipt))

    def test_capture_coverage_returns_to_prior_revision_after_bad_refresh(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'check.ndjson'
            capture = tape(begin(),{'op':'refresh','rows':[['oops',[1,2]]]},
                           {'op':'refresh','rows':[['new',[-7]]]},{'op':'end'})
            target.write_bytes(capture.getvalue())
            result = subprocess.run([sys.executable,'-B','tools/check-capture.py',str(target)],
                                    cwd=BASE,capture_output=True,check=True)
        output = list(map(json.loads,result.stdout.splitlines()))
        self.assertEqual(output,[{'line':1,'label':'campaign','revision':0,'row_count':1,'feature_ranges_including_zero':[[0,0]]},
                                 {'line':2,'error':'bad_array'},
                                 {'line':3,'label':'campaign','revision':1,'row_count':1,'feature_ranges_including_zero':[[-7,0]]}])
