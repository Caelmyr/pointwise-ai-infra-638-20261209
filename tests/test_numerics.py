import unittest
from rebase_slate.numeric.audit import Audit
from rebase_slate.numeric.projection import combine, fits, project, vector


class TestNumerical(unittest.TestCase):
    def test_signed_whole_steps(self):
        q = 1 << 20
        self.assertEqual(vector(2,[(0,[(0,-1),(1,3)]),(0,[(1,-2)])]),(-q,q))

    def test_projection_order(self):
        self.assertEqual(project((3,-7),Audit.parse([['late',[-1,2]],['early',[1,1]]],2)),(-17,-4))

    def test_combined_exact_values(self):
        self.assertEqual(combine([(2**68,-7),(-2**68,3)],2),(0,-4))

    def test_limit_endpoint(self):
        # TRAP-39
        self.assertTrue(fits((-7,0,7),7))
        self.assertFalse(fits((8,),7))
