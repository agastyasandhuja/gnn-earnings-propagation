import copy
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from wrds_options_account import simulate


def fixture():
    dates = []
    day = dt.date(2020, 1, 2)
    while len(dates) < 30:
        if day.weekday() < 5:
            dates.append(day.isoformat())
        day += dt.timedelta(days=1)
    event = {'ticker': 'KO', 'secid': '103125', 'selection': dates[0], 'entry': dates[2],
             'exit': dates[23], 'expiry': '2020-03-20', 'call_optionid': '1', 'put_optionid': '2',
             'provider_iv': .2, 'predictions': {'augmented': .09, 'iv': .01, 'own': .09}}
    quotes = {}
    for d in dates:
        for oid, cp in [('1', 'C'), ('2', 'P')]:
            quotes[(d, oid)] = {'secid': '103125', 'cp_flag': cp, 'exdate': event['expiry'],
                                'ss_flag': '0', 'contract_size': '100', 'exercise_style': 'A',
                                'am_settlement': '0', 'cfadj': '1', 'strike_price': '100000',
                                'best_bid': '1.5', 'best_offer': '2'}
    for oid in ('1', '2'):
        quotes[(event['exit'], oid)].update(best_bid='3', best_offer='3.5')
    return dates, event, quotes, {d: 100. for d in dates}


class WrdsAccountTests(unittest.TestCase):
    def test_whole_contract_budget_and_both_sided_fees(self):
        dates, e, quotes, cash = fixture()
        a = simulate([e], quotes, dates, cash, 'augmented')
        self.assertTrue(a['complete_account'])
        self.assertEqual(a['trades'][0]['entry_quantity'], 6)
        self.assertAlmostEqual(a['actual_option_fees'], 15.6)
        self.assertAlmostEqual(a['final_cash'], 101184.4)
        self.assertAlmostEqual(a['trades'][0]['net_option_pnl'], 1184.4)
        self.assertAlmostEqual(a['daily'][2]['nav'], 99384.4)
        self.assertTrue(all(d['nav'] == 100000 for d in a['daily'][:2]))

    def test_signal_and_cash_carry_match_no_trade_account(self):
        dates, e, q, cash = fixture()
        cash = {d: 100 + i/100 for i, d in enumerate(dates)}
        a = simulate([e], q, dates, cash, 'iv')
        b = simulate([e], q, dates, cash, 'cash')
        self.assertEqual(a['trades'], [])
        self.assertEqual(a['daily'], b['daily'])
        self.assertAlmostEqual(a['final_cash'], 100000*cash[dates[-1]]/cash[dates[0]])

    def test_held_bid_does_not_require_an_ask_but_crossed_quote_is_unknown(self):
        dates, e, q, cash = fixture()
        q[(e['exit'], '1')]['best_offer'] = ''
        a = simulate([e], q, dates, cash, 'augmented')
        self.assertTrue(a['complete_account'])
        q[(dates[7], '1')]['best_offer'] = '1'
        b = simulate([e], q, dates, cash, 'augmented')
        self.assertFalse(b['complete_account'])
        self.assertIsNone(b['daily'][7]['nav'])

    def test_missing_entry_is_unfilled_missing_exit_keeps_unresolved_position(self):
        dates, e, q, cash = fixture()
        missing = copy.deepcopy(q); del missing[(e['entry'], '1')]
        a = simulate([e], missing, dates, cash, 'augmented')
        self.assertEqual(len(a['unfilled']), 1)
        self.assertEqual(a['final_cash'], 100000)
        del q[(e['exit'], '1')]
        b = simulate([e], q, dates, cash, 'augmented')
        self.assertEqual(b['trades'], [])
        self.assertFalse(b['complete_account'])
        self.assertEqual(len(b['final_open_positions']), 1)
        self.assertTrue(any(x['kind'] == 'exit' for x in b['unresolved']))

    def test_standard_split_tracks_contracts_and_exit_commissions(self):
        dates, e, q, cash = fixture()
        for d in dates[10:]:
            for oid in ('1', '2'):
                row = q[(d, oid)]; row['cfadj'] = '2'; row['strike_price'] = '50000'
                row['best_bid'] = str(float(row['best_bid'])/2)
                row['best_offer'] = str(float(row['best_offer'])/2)
        a = simulate([e], q, dates, cash, 'augmented')
        self.assertEqual(a['trades'][0]['exit_quantity'], 12)
        self.assertAlmostEqual(a['actual_option_fees'], 23.4)
        self.assertAlmostEqual(a['final_cash'], 101176.6)
        self.assertEqual(len(a['adjustments']), 1)

    def test_unverified_deliverable_and_invalid_split_never_become_known_nav(self):
        dates, e, q, cash = fixture()
        q[(dates[8], '1')]['contract_size'] = '64'
        a = simulate([e], q, dates, cash, 'augmented')
        self.assertIsNone(a['daily'][8]['nav'])
        self.assertFalse(a['complete_account'])
        q[(dates[9], '1')]['cfadj'] = '2'
        b = simulate([e], q, dates, cash, 'augmented')
        self.assertTrue(any(x['reason'] == 'unequal_leg_adjustments' for x in b['unresolved']))

    def test_unknown_nav_blocks_new_order_budget_without_inventing_quantity(self):
        dates, e, q, cash = fixture()
        second = {**e, 'selection': dates[3], 'entry': dates[5], 'exit': dates[26]}
        del q[(dates[5], '1')]
        a = simulate([e, second], q, dates, cash, 'augmented')
        self.assertTrue(any(x['kind'] == 'entry_budget' for x in a['unresolved']))
        self.assertEqual(len(a['trades']), 1)


if __name__ == '__main__':
    unittest.main()
