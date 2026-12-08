import random
import unittest
from rebase_slate.numeric.audit import Audit
from rebase_slate.numeric.fragments import blocks
from rebase_slate.numeric.projection import combine, fits, project, vector
from rebase_slate.stream.contract import Bad


class TestAuditBatch(unittest.TestCase):
    def test_sparse_batch_matches_dense_products(self):
        rng = random.Random(106309)
        for width in (1, 3, 12, 48):
            with self.subTest(width=width):
                rows = [[f'r{i}',[rng.choice((-3, 0, 0, 0, 4)) for _ in range(width)]] for i in range(13)]
                adapters = [('a',tuple(rng.randint(-100,100) for _ in range(width))),
                            ('zero',(0,)*width),
                            ('b',tuple(rng.choice((-7,0,0,2)) for _ in range(width)))]
                batch = Audit.parse(rows,width)
                columns = batch.project_batch(adapters)
                self.assertEqual(list(columns),['a','zero','b'])
                for name, direction in adapters:
                    expected = tuple(sum(a*b for a,b in zip(direction,row)) for _,row in rows)
                    self.assertEqual(columns[name],expected)
                    self.assertEqual(project(direction,batch),expected)

    def test_row_permutation_keeps_labels_and_values_together(self):
        rows = [['m',[2,3]],['a',[0,-7]],['z',[1,0]]]
        weights = (1,9)
        first = Audit.parse(rows,2)
        self.assertEqual(first.name_scores(first.project(weights)),[('m',29),('a',-63),('z',1)])
        second = Audit.parse(list(reversed(rows)),2)
        self.assertEqual(second.name_scores(second.project(weights)),[('z',1),('a',-63),('m',29)])

    def test_empty_adapter_list_has_no_columns(self):
        batch = Audit.parse([['r',[0,9]]],2)
        self.assertEqual(batch.project_batch(iter(())),{})
        self.assertEqual(combine([],len(batch)),(0,))

    def test_numeric_width_rejected_before_computing(self):
        batch = Audit.parse([['r',[0,9]]],2)
        with self.assertRaisesRegex(ValueError,'audit width'):
            batch.project((0,))
        with self.assertRaisesRegex(ValueError,'audit width'):
            batch.project_batch([('r',(0,))])
        with self.assertRaisesRegex(Bad,'bad_array'):
            Audit.parse([['r',[0,9,1]]],2)

    def test_coverage_includes_missing_and_zero_coordinates(self):
        batch = Audit.parse([['a',[3,0,-7]],['b',[4,0,-1]],['c',[0,0,-4]]],3)
        self.assertEqual(batch.envelope(),((0,4),(0,0),(-7,0)))

    def test_large_projection_does_not_wrap(self):
        batch = Audit.parse([['upper',[32767,-32768]],['lower',[-32768,32767]]],2)
        direction = (1<<79,-(1<<79))
        self.assertEqual(batch.project(direction),(65535<<79,-(65535<<79)))
        self.assertFalse(fits(batch.project(direction),1<<48))

    def test_projected_combination_preserves_cancellation(self):
        batch = Audit.parse([['r',[7,11]],['s',[1,0]]],2)
        columns = batch.project_batch([('l',(1<<66,-17)),('r',(-(1<<66),17))])
        self.assertEqual(columns['l'],tuple(-v for v in columns['r']))
        self.assertEqual(combine(columns.values(),2),(0,0))

    def test_only_integer_fragment_fields(self):
        for fragment in ([[True,[[0,1]]]],[[0,[[False,1]]]],[[0,[[0,False]]]],[[0,[[0,1.0]]]]):
            with self.subTest(fragment=fragment), self.assertRaisesRegex(Bad,'bad_integer'):
                blocks(fragment,2)

    def test_update_coordinate_and_fragment_size_edges(self):
        terms = [[1,-2147483648]] * 64
        parsed = blocks([[0,terms]]*64,2)
        numeric = vector(2,parsed)
        self.assertEqual(numeric,(0,-(1<<63)))
        with self.assertRaisesRegex(Bad,'bad_integer'):
            blocks([[0,[[2,0]]]],2)
        with self.assertRaisesRegex(Bad,'bad_array'):
            blocks([[0,terms+terms]],2)

    def test_exact_boundary_around_zero_limit(self):
        self.assertTrue(fits((0,0),0))
        self.assertFalse(fits((-1,0),0))
        self.assertFalse(fits((0,1),0))
