import copy
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
from evaluate_sec_earnings_graph import COMPARATORS, bootstrap_indices, compare_primary


def fixtures():
    books = {}; summaries = {}
    for mode in ('customer',*COMPARATORS):
        ret = .02 if mode=='customer' else .01
        books[mode]={'complete_account':True,'monthly':[
            {'period':h,'monthly_return':ret} for h in range(24228,24312)]}
        summaries[mode]={'cagr':(1+ret)**12-1}
    return books,summaries


class FixedPrimaryScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.indices = bootstrap_indices()

    def test_draws_are_reproducible_contiguous_twelve_month_blocks(self):
        self.assertTrue(np.array_equal(self.indices,bootstrap_indices()))
        self.assertEqual(self.indices.shape,(5000,84))
        blocks = self.indices.reshape(5000,7,12)
        self.assertTrue(np.all(np.diff(blocks,axis=2)==1))
        self.assertGreaterEqual(self.indices.min(),0)
        self.assertLessEqual(self.indices.max(),83)

    def test_requires_all_six_comparators_and_uses_fixed_strict_bound(self):
        books,summaries = fixtures()
        result,passed = compare_primary(books,summaries,True,self.indices)
        self.assertTrue(passed)
        self.assertEqual(set(result),set(COMPARATORS))
        for comparison in result.values():
            self.assertAlmostEqual(comparison['lower_one_sided_99_1667'],.01)
        books['own_earnings']['complete_account']=False
        result,passed = compare_primary(books,summaries,True,self.indices)
        self.assertFalse(passed)
        self.assertFalse(result['own_earnings']['assessable'])

    def test_missing_or_misaligned_month_cannot_be_removed_from_pair(self):
        books,summaries = fixtures()
        books['equal']['monthly'].pop(20)
        result,passed = compare_primary(books,summaries,True,self.indices)
        self.assertFalse(result['equal']['assessable'])
        self.assertFalse(passed)
        books,summaries = fixtures()
        books['cash']['monthly'][0]['period']=24229
        self.assertFalse(compare_primary(books,summaries,True,self.indices)[1])

    def test_absolute_profit_or_good_subset_does_not_pass(self):
        books,summaries = fixtures()
        books['market']=copy.deepcopy(books['customer'])
        summaries['market']=copy.deepcopy(summaries['customer'])
        self.assertFalse(compare_primary(books,summaries,True,self.indices)[1])
        books,summaries = fixtures()
        self.assertFalse(compare_primary(books,summaries,False,self.indices)[1])
        books['customer']['monthly'][2]['monthly_return']=float('nan')
        self.assertFalse(compare_primary(books,summaries,True,self.indices)[1])

    def test_invalid_matrix_cannot_change_sample_or_confidence_rule(self):
        books,summaries = fixtures()
        with self.assertRaises(ValueError):
            compare_primary(books,summaries,True,self.indices[:100])


if __name__=='__main__':
    unittest.main()
