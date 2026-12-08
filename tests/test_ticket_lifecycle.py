import unittest
from rebase_slate.slate.book import Ticket, TicketBook
from rebase_slate.slate.campaign import Campaign
from rebase_slate.stream.contract import Bad


Q = 1 << 20


def offer(campaign, name, value=1, worker='station'):
    return campaign.offer(name,worker,[[0,[[0,value]]]])


class TestTicketBook(unittest.TestCase):
    def setUp(self):
        self.book = TicketBook(active_limit=2,issue_limit=3)
        self.entry = Ticket('w',(8,)), (8,)

    def test_owner_test_precedes_claimed_test(self):
        self.book.issue('one', self.entry)
        self.assertEqual(self.book.take('one','w',blocked=False),self.entry[0])
        with self.assertRaisesRegex(Bad,'no_ticket'):
            self.book.take('one','outsider',blocked=False)
        with self.assertRaisesRegex(Bad,'already_taken'):
            self.book.take('one','w',blocked=False)
        self.assertEqual(self.book.counters(),{'issued':1,'active':1,'taken':1})

    def test_withdrawal_never_recycles_issued_name(self):
        self.book.issue('one',self.entry)
        self.book.withdraw(['one'])
        self.assertTrue(self.book.has_room())
        self.assertEqual(self.book.counters(),{'issued':1,'active':0,'taken':0})
        with self.assertRaisesRegex(Bad,'spent_ticket'):
            self.book.issue('one',self.entry)
        with self.assertRaisesRegex(Bad,'no_ticket'):
            self.book.take('one','w',blocked=False)

    def test_cap_on_all_issued_names_persists_after_withdrawals(self):
        for w in ('one','two','three'):
            self.book.issue(w,self.entry)
            self.book.withdraw([w])
        with self.assertRaisesRegex(Bad,'ticket_limit'):
            self.book.issue('four',self.entry)
        self.assertEqual(self.book.counters(),{'issued':3,'active':0,'taken':0})

    def test_veto_does_not_pin_ticket(self):
        self.book.issue('one',self.entry)
        with self.assertRaisesRegex(Bad,'no_ticket'):
            self.book.take('one','w',blocked=True)
        self.assertFalse(self.book.claimed)
        self.assertEqual(self.book.take('one','w',blocked=False),self.entry[0])


class TestCampaignLifecycle(unittest.TestCase):
    def test_held_name_can_be_retried_after_refresh(self):
        campaign = Campaign('w',1,Q,[['quiet',[4]]])
        self.assertFalse(offer(campaign,'held')['issued'])
        self.assertEqual(campaign.end()['issued'],0)
        campaign.refresh([['reachable',[1]]])
        granted = offer(campaign,'held')
        self.assertTrue(granted['issued'])
        self.assertEqual(granted['revision'],1)
        self.assertEqual(campaign.take('held','station')['weights_q'],(Q,))

    def test_cohort_cannot_change_ticket_payload(self):
        campaign = Campaign('shadow',1,4*Q,[['before',[1]]])
        offer(campaign,'first',-1)
        changed = campaign.refresh([['middle',[-2]],['last',[1]]])
        self.assertEqual(changed['before_q'],(2*Q,-Q))
        self.assertEqual(changed['staged'],['first'])
        self.assertEqual(campaign.take('first','station')['weights_q'],(-Q,))
        self.assertEqual(campaign.predict()['scores_q'],[('middle',2*Q),('last',-Q)])

    def test_failed_refresh_does_not_change_scores_or_revision(self):
        campaign = Campaign('same',1,3*Q,[['before',[1]]])
        offer(campaign,'first')
        saved = campaign.predict()
        for rows in ([],[['bad',[1,0]]],[['bad',[1]],['bad',[1]]],[['hi',[32768]]]):
            with self.subTest(rows=rows), self.assertRaises(Bad):
                campaign.refresh(rows)
            self.assertEqual(campaign.predict(),saved)
        self.assertEqual(campaign.take('first','station')['revision'],0)

    def test_active_limit_held_offer_leaves_book_unchanged(self):
        campaign = Campaign('same',1,0,[['still',[0]]])
        for slot in range(20):
            self.assertTrue(offer(campaign,f't-{slot}')['issued'])
        receipt = offer(campaign,'outside')
        self.assertFalse(receipt['issued'])
        self.assertEqual(campaign.end()['issued'],20)
        with self.assertRaisesRegex(Bad,'no_ticket'):
            campaign.take('outside','station')

    def test_campaign_objects_can_reuse_label_and_ticket(self):
        for _ in range(3):
            campaign = Campaign('same',1,Q,[['p',[1]]])
            self.assertTrue(offer(campaign,'slot')['issued'])
            self.assertEqual(campaign.take('slot','station')['revision'],0)
            self.assertEqual(campaign.end(),{'label':'same','revision':0,'issued':1,'active':1,'taken':1,'blocked':False})
