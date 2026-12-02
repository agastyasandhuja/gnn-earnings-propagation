import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
from audit_sec_earnings_accounts import COMPARATORS, compare_statistic, independent_draws, independent_screen, independent_summary
from evaluate_sec_earnings_graph import bootstrap_indices, compare_primary


def book(ret):
    nav=100000.;rows=[]
    for period in range(24228,24312):
        nav*=1+ret;rows.append(dict(period=period,nav=nav,monthly_return=ret))
    return dict(complete_account=True,monthly=rows,final_nav=nav,fees=0.,unfilled=[],unresolved=[],terminal_events=[])


class IndependentAccountStatisticsTests(unittest.TestCase):
    def test_vectorized_reference_draws_match_frozen_scalar_draw_stream(self):
        self.assertTrue(np.array_equal(independent_draws(),bootstrap_indices()))

    def test_summary_reconstructs_drawdown_and_annualized_risk(self):
        source=dict(complete_account=True,monthly=[dict(nav=110000.,monthly_return=.1),
            dict(nav=99000.,monthly_return=-.1),dict(nav=108900.,monthly_return=.1)],
            final_nav=108900.,fees=2.,unfilled=[],unresolved=[],terminal_events=[])
        result=independent_summary(source)
        self.assertAlmostEqual(result['maximum_drawdown'],-.1)
        self.assertAlmostEqual(result['annual_volatility'],.4)
        self.assertAlmostEqual(result['cagr'],1.089**4-1)
        source['complete_account']=False;source['final_nav']=None
        self.assertIsNone(independent_summary(source)['cagr'])

    def test_independent_all_comparator_screen_matches_and_preserves_incomplete_accounts(self):
        books={mode:book(.02 if mode=='customer' else .01) for mode in ('customer',*COMPARATORS)}
        summaries={mode:independent_summary(value) for mode,value in books.items()}
        indices=bootstrap_indices()
        expected,passed=independent_screen(books,summaries,True,indices)
        actual,engine_pass=compare_primary(books,summaries,True,indices)
        self.assertTrue(passed);self.assertEqual(passed,engine_pass)
        for mode,fields in expected.items():
            for field,value in fields.items():compare_statistic(value,actual[mode][field])
        books['customer_price']['complete_account']=False;books['customer_price']['final_nav']=None
        summaries['customer_price']=independent_summary(books['customer_price'])
        self.assertFalse(independent_screen(books,summaries,True,indices)[1])
        self.assertFalse(independent_screen(books,summaries,False,indices)[1])

    def test_nonfinite_statistics_and_altered_draws_are_rejected(self):
        for invalid in (float('nan'),float('inf'),None,True):
            with self.assertRaises(ValueError):compare_statistic(.01,invalid)
        with self.assertRaises(ValueError):compare_statistic(True,1)
        books={mode:book(.01) for mode in ('customer',*COMPARATORS)}
        summaries={mode:independent_summary(value) for mode,value in books.items()}
        self.assertFalse(independent_screen(books,summaries,True,bootstrap_indices())[1])
        altered=bootstrap_indices();altered[0,0]=83
        with self.assertRaises(ValueError):independent_screen(books,summaries,True,altered)


if __name__=='__main__':unittest.main()
