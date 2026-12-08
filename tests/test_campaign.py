import unittest
from rebase_slate.slate.campaign import Campaign
from rebase_slate.stream.contract import Bad


class TestCampaign(unittest.TestCase):
    def setUp(self):
        self.campaign = Campaign('audit',2,1 << 20,[['quiet',[0,0]]])

    def test_worker_owns_ticket(self):
        self.campaign.offer('a','worker',[[0,[[0,1]]]])
        with self.assertRaisesRegex(Bad,'no_ticket'):
            self.campaign.take('a','other')

    def test_issued_name_is_spent(self):
        # TRAP-44
        self.campaign.offer('a','w',[[0,[[0,1]]]])
        with self.assertRaisesRegex(Bad,'spent_ticket'):
            self.campaign.offer('a','w',[[0,[[1,1]]]])

    def test_duplicate_audit_atomic(self):
        # TRAP-41
        with self.assertRaisesRegex(Bad,'duplicate_row'):
            self.campaign.refresh([['x',[1,0]],['x',[0,1]]])
        self.assertEqual(self.campaign.predict()['scores_q'],[('quiet',0)])

    def test_empty_slate_rotates(self):
        change = self.campaign.refresh([['new',[1,-1]]])
        self.assertEqual(change['revision'],1)
        self.assertEqual(self.campaign.predict()['scores_q'],[('new',0)])
