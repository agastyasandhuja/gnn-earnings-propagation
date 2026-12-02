import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from wrds_customer_momentum_accounts_ciz_v2 import equity_account


class CizFlagTests(unittest.TestCase):
    def test_vendor_complete_codes_include_payout_once(self):
        for flag in ('A','P'):
            account=equity_account([1],{1:{'customer':{7:1.}}},
              {(7,0):(10.,'TR','2020-01-31','A','RW',1)},
              {(7,1):(.05,'DE',flag,1)},{0:'2020-01-31',1:'2020-02-28'},{1:0.},'customer')
            self.assertTrue(account['complete_account'])
            self.assertAlmostEqual(account['final_nav'],100000/1.0025*1.05)
            self.assertFalse(account['terminal_cash_receipts_verified'])

    def test_partial_missing_gap_and_legacy_assumption_stay_unresolved(self):
        for flag in ('V','G','M','Y','N'):
            account=equity_account([1],{1:{'customer':{7:1.}}},
              {(7,0):(10.,'TR','2020-01-31','A','RW',1)},
              {(7,1):(.05,'DE',flag,1)},{0:'2020-01-31',1:'2020-02-28'},{1:0.},'customer')
            self.assertFalse(account['complete_account']);self.assertIsNone(account['final_nav'])


if __name__=='__main__':unittest.main()
