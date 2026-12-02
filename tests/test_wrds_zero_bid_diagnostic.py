import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from wrds_zero_bid_diagnostic import economics


def fixture():
    event = {'secid':'1','entry':'2022-01-05','exit':'2022-02-03',
             'expiry':'2022-02-18','call_optionid':'10','put_optionid':'20'}
    quotes = {}
    for day in (event['entry'],event['exit']):
        for oid, kind in (('10','C'),('20','P')):
            quotes[day,oid] = {'secid':'1','cp_flag':kind,'exdate':event['expiry'],
                               'ss_flag':'0','contract_size':'100','exercise_style':'A',
                               'am_settlement':'0','cfadj':'1','strike_price':'100000',
                               'best_bid':'1.5' if day == event['entry'] else '3',
                               'best_offer':'2' if day == event['entry'] else '3.5'}
    return event,quotes,{event['entry']:100,event['exit']:101}


class ZeroBidDiagnosticTests(unittest.TestCase):
    def test_zero_leg_does_not_destroy_positive_other_leg_and_fees_still_apply(self):
        e,q,cash = fixture(); q[e['exit'],'20']['best_bid'] = '0'
        result = economics(e,q,cash)
        conservative = result['scenarios']['zero_recovery']
        self.assertEqual(result['observed_zero_bid_exit_legs'],1)
        self.assertAlmostEqual(conservative['entry_cost'],401.3)
        self.assertAlmostEqual(conservative['exit_recovery'],298.7)
        self.assertAlmostEqual(conservative['net_option_pnl'],-102.6)
        self.assertAlmostEqual(conservative['cash_relative_return'],298.7/401.3-1-.01)
        self.assertAlmostEqual(result['scenarios']['frictionless_midpoint']['exit_recovery'],500)

    def test_missing_sentinel_and_zero_entry_are_not_zero_recovery(self):
        e,q,cash = fixture()
        for bad in ('','-99','NaN','Infinity'):
            changed = copy.deepcopy(q); changed[e['exit'],'20']['best_bid'] = bad
            with self.assertRaises(ValueError): economics(e,changed,cash)
        changed = copy.deepcopy(q); del changed[e['exit'],'20']
        with self.assertRaises(ValueError): economics(e,changed,cash)
        q[e['entry'],'20']['best_bid'] = '0'
        with self.assertRaises(ValueError): economics(e,q,cash)

    def test_split_quantity_and_incompatible_deliverables(self):
        e,q,cash = fixture()
        for oid in ('10','20'):
            q[e['exit'],oid].update(cfadj='2',strike_price='50000',best_bid='1.5',best_offer='1.75')
        result = economics(e,q,cash)
        self.assertEqual(result['exit_quantity'],2)
        self.assertAlmostEqual(result['scenarios']['zero_recovery']['exit_recovery'],597.4)
        q[e['exit'],'20']['contract_size'] = '64'
        with self.assertRaises(ValueError): economics(e,q,cash)


if __name__ == '__main__':
    unittest.main()
