import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
from audit_sec_earnings_graph import active_pairs, signals_for_month, targets_for_month


class IndependentGraphAuditTests(unittest.TestCase):
    def test_strict_snapshot_endpoints_and_overlapping_versions_count_one_pair(self):
        days=[dt.date(2023,1,31),dt.date(2023,2,28),dt.date(2023,3,31)]
        intervals=[('s','c',days[0],days[2])]
        self.assertEqual([pairs for _,pairs in active_pairs(days,intervals)],[set(),{('s','c')},set()])
        intervals+=[('s','d',dt.date(2023,1,1),dt.date(2023,4,1))]*2
        snapshots=[pairs for _,pairs in active_pairs(days,intervals)]
        self.assertEqual(snapshots[1],{('s','c'),('s','d')})
        self.assertEqual(snapshots[2],{('s','d')})

    def test_industry_control_missing_customer_and_self_link_are_handled_explicitly(self):
        mapping={'s':1,'c':2,'d':3,'self':1}
        pairs=[('s','c'),('s','c'),('s','d'),('s','private'),('s','self')]
        prices={1:dict(ret=.1,industry_ret=.2,sector=10),
                2:dict(ret=.2,industry_ret=.15,sector=20),3:dict(ret=-.1,industry_ret=.15,sector=20)}
        earnings={1:dict(status='usable',growth=.3,sector=10),
                  2:dict(status='usable',growth=.8,sector=20),
                  3:dict(status='missing_current_eps',sector=20),
                  4:dict(status='usable',growth=-.2,sector=20)}
        result=signals_for_month(24228,dt.date(2018,11,30),dt.date(2018,12,31),pairs,mapping,prices,earnings)[1]
        self.assertAlmostEqual(result['customer_earnings_signal'],.5)
        self.assertAlmostEqual(result['customer_price_signal'],-.1)
        self.assertEqual((result['known_customer_links'],result['mapped_customers'],
                          result['price_usable_customers'],result['earnings_usable_customers']),(4,3,2,1))
        self.assertAlmostEqual(result['own_earnings_signal'],.3)

    def test_independent_cohort_ranks_weights_and_numerical_ties(self):
        signals={n:dict(permno=n,sector=10,customer_earnings_signal=1,own_earnings_signal=-n,
                       own_price_signal=n,customer_price_signal=1) for n in range(1,15)}
        targets=targets_for_month(signals)
        self.assertEqual([p for p,row in targets.items() if row['customer_weight']>0],[1,2])
        self.assertEqual([p for p,row in targets.items() if row['own_price_weight']>0],[13,14])
        for weight in ('customer_weight','own_earnings_weight','own_price_weight','customer_price_weight','equal_weight'):
            self.assertAlmostEqual(sum(row[weight] for row in targets.values()),1)
        self.assertEqual(targets_for_month({p:row for p,row in signals.items() if p<10}),{})


if __name__=='__main__':unittest.main()
