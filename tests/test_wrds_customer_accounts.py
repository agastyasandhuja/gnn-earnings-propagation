import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from wrds_customer_momentum_accounts import rebalance,equity_account


def fixture():
    sessions={0:'2020-01-31',1:'2020-02-28',2:'2020-03-31'}
    quotes={(1,p):(10.,'TR',day,'A','RW',1) for p,day in sessions.items()}
    targets={p:{'customer':{1:1.}} for p in (1,2)}
    returns={(1,1):(.1,'CR','N',1),(1,2):(.2,'CR','N',1)}
    return targets,quotes,returns,sessions,{1:0.,2:0.}


class CustomerAccountTests(unittest.TestCase):
    def test_initial_purchase_budget_pays_fees_without_hidden_borrowing(self):
        stocks,cash,fee,turnover=rebalance({},100000.,{1:1.})
        self.assertAlmostEqual(stocks[1],100000/1.0025)
        self.assertAlmostEqual(stocks[1]+fee,100000)
        self.assertAlmostEqual(cash,0.)

    def test_drifted_holdings_not_previous_target_weights_determine_turnover(self):
        stocks,cash,fee,turnover=rebalance({1:55000.,2:50000.},0.,{1:.5,2:.5})
        self.assertAlmostEqual(fee,12.5)
        self.assertAlmostEqual(stocks[1],52493.75)
        self.assertAlmostEqual(stocks[2],52493.75)

    def test_total_return_and_final_sale_fee_match_manual_compounding(self):
        t,q,r,s,rf=fixture()
        a=equity_account([1,2],t,q,r,s,rf,'customer')
        self.assertTrue(a['complete_account'])
        self.assertAlmostEqual(a['final_nav'],100000/1.0025*1.1*1.2*(1-.0025))

    def test_unavailable_new_entry_stays_cash_without_replacement(self):
        t,q,r,s,rf=fixture();q[1,0]=(10.,'BA',s[0],'A','RW',1);rf[1]=.01
        a=equity_account([1],t,q,r,s,rf,'customer')
        self.assertTrue(a['complete_account']);self.assertEqual(len(a['unfilled']),1)
        self.assertAlmostEqual(a['final_nav'],101000.)

    def test_provider_terminal_outcome_is_credited_once_and_flagged_for_receipt_review(self):
        t,q,r,s,rf=fixture();r[1,1]=(-.5,'DE','Y',1)
        a=equity_account([1],t,q,r,s,rf,'customer')
        self.assertTrue(a['complete_account']);self.assertEqual(len(a['terminal_events']),1)
        self.assertFalse(a['terminal_cash_receipts_verified'])
        self.assertAlmostEqual(a['final_nav'],100000/1.0025*.5)

    def test_missing_outcome_or_missing_exit_never_becomes_zero_or_known_nav(self):
        t,q,r,s,rf=fixture();del r[1,1]
        a=equity_account([1,2],t,q,r,s,rf,'customer')
        self.assertFalse(a['complete_account']);self.assertIsNone(a['final_nav'])
        self.assertIsNone(a['monthly'][1]['nav'])
        t,q,r,s,rf=fixture();q[1,1]=(10.,'BA',s[1],'A','RW',1)
        b=equity_account([1],t,q,r,s,rf,'customer')
        self.assertFalse(b['complete_account']);self.assertEqual(b['unresolved'][0]['kind'],'final_liquidation')


if __name__=='__main__':unittest.main()
