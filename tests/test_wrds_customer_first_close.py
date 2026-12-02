import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from wrds_customer_first_close_accounts import equity_account, bridge_error


class FirstCloseAccountingTests(unittest.TestCase):
    def setUp(self):
        self.h = 24000
        self.calendar = {
            self.h-1: (dt.date(1999, 12, 1), dt.date(1999, 12, 31), 22),
            self.h: (dt.date(2000, 1, 3), dt.date(2000, 1, 31), 20),
            self.h+1: (dt.date(2000, 2, 1), dt.date(2000, 2, 29), 21),
        }
        self.rf = {self.h: 0., self.h+1: 0.}
        self.first = {}; self.quotes = {}; self.returns = {}; self.targets = {}
        for h in (self.h, self.h+1):
            self.targets[h] = {'customer': {1: 1.}}
            self.first[1, h] = dict(variants=1, price=110., priceflag='TR', trading_status='A',
                                    conditional_type='RW', ret=.1, missing_flag='NA', duration_flag='D1',
                                    delisting_flag='N', previous_date=self.calendar[h-1][1],
                                    previous_priceflag='TR', previous_price=100.)
            self.returns[1, h] = dict(ret=.21, retflag='CR', delflag='N', variants=1)
        for h in (self.h-1, self.h, self.h+1):
            self.quotes[1, h] = dict(price=100., priceflag='TR', price_date=self.calendar[h][1],
                                     variants=1, trading_status='A', conditional_type='RW')

    def run_book(self, periods):
        return equity_account(periods, self.targets, self.first, self.quotes, self.returns,
                              self.calendar, self.rf, 'customer')

    def test_new_entry_does_not_earn_the_first_day(self):
        result = self.run_book([self.h])
        # First close to month end earns 1.21/1.10, not the whole 21% month.
        expected = 100000 / 1.0025 * 1.1 * .9975
        self.assertTrue(result['complete_account'])
        self.assertAlmostEqual(result['final_nav'], expected, places=7)

    def test_existing_holding_earns_next_first_day_before_rebalance(self):
        result = self.run_book([self.h, self.h+1])
        # The second month is held continuously; its first day must not disappear.
        expected = 100000 / 1.0025 * 1.1 * 1.21 * .9975
        self.assertAlmostEqual(result['final_nav'], expected, places=7)

    def test_unfilled_target_stays_cash_without_reallocation(self):
        self.targets[self.h]['customer'] = {1: .5, 2: .5}
        result = self.run_book([self.h])
        expected = 100000 / 1.00125 * (.5 + .5 * 1.1 * .9975)
        self.assertAlmostEqual(result['final_nav'], expected, places=7)
        self.assertAlmostEqual(result['monthly'][0]['initial_cash_fraction'], .5)
        self.assertEqual(len(result['unfilled']), 1)

    def test_later_bad_return_does_not_prevent_the_entry(self):
        self.returns[1, self.h]['retflag'] = 'MP'
        result = self.run_book([self.h])
        self.assertFalse(result['complete_account'])
        self.assertIsNone(result['final_nav'])
        self.assertEqual(result['unfilled'], [])
        self.assertGreater(result['fees'], 0)
        self.assertEqual(result['unresolved'][0]['kind'], 'held_tail_outcome')

    def test_missing_existing_trade_stops_instead_of_inventing_exit(self):
        del self.first[1, self.h+1]
        result = self.run_book([self.h, self.h+1])
        self.assertIsNotNone(result['monthly'][0]['nav'])
        self.assertIsNone(result['monthly'][1]['nav'])
        self.assertEqual(result['unresolved'][0]['kind'], 'existing_first_close')

    def test_stale_or_conflicting_bridge_is_rejected(self):
        row = self.first[1, self.h]; quote = self.quotes[1, self.h-1]
        row['previous_price'] = 101.
        self.assertEqual(bridge_error(row, quote, self.calendar[self.h-1][1]), 'daily_monthly_previous_price_conflict')
        row['previous_price'] = 100.; row['duration_flag'] = 'P2'
        self.assertEqual(bridge_error(row, quote, self.calendar[self.h-1][1]), 'not_single_session_return')


if __name__ == '__main__': unittest.main()
