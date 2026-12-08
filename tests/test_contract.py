import unittest
from rebase_slate.stream.contract import Bad, integer, unique
from rebase_slate.numeric.audit import Audit
from rebase_slate.numeric.fragments import blocks


class TestContract(unittest.TestCase):
    def test_duplicate_probe_is_rejected(self):
        with self.assertRaisesRegex(Bad,'duplicate_row'):
            Audit.parse([['a',[1]],['a',[2]]],1)

    def test_bool_is_not_integer(self):
        with self.assertRaisesRegex(Bad,'bad_integer'):
            integer(True,0,20)

    def test_largest_declared_scale(self):
        self.assertEqual(blocks([[20,[[0,-2147483648]]]],1),[(20,[(0,-2147483648)])])

    def test_duplicate_json_key(self):
        with self.assertRaisesRegex(Bad,'duplicate_key'):
            unique([('op','start'),('op','end')])
