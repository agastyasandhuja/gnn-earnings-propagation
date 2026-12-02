import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from revision_replication import net_factor, required_months


class RevisionReplicationTests(unittest.TestCase):
    def test_half_spread_is_one_gross_dollar_not_double_counted(self):
        self.assertAlmostEqual(net_factor(.1,-.1,replacement=0,fee=0,borrow=0),1.1)

    def test_costs_are_self_financed(self):
        high,low,c,u,b=.1,.05,.0025,.25,.02
        after=net_factor(high,low,replacement=u,fee=c,borrow=b)
        marked=1+.5*(high-low)
        borrow=b*.25*(2+low)/12
        old_gross=1+.5*(high+low)
        self.assertAlmostEqual(after+c*u*(old_gross+after)+borrow,marked)

    def test_borrow_is_charged_on_half_short_not_whole_account(self):
        self.assertAlmostEqual(net_factor(0,0,replacement=0,fee=0,borrow=.02),1-.01/12)

    def test_no_silent_ruin_or_invalid_equity_portfolio_returns(self):
        with self.assertRaisesRegex(ValueError,'exhausted'):
            net_factor(-1,3,replacement=1,fee=.005,borrow=.05)
        with self.assertRaises(ValueError):
            net_factor(0,-1.1,replacement=0,fee=0,borrow=0)

    def test_windows_have_all_fixed_months(self):
        m=required_months()
        self.assertEqual((m[0],m[-1],len(m)),('1997-01','2025-12',348))


if __name__=='__main__':
    unittest.main()
