import datetime as dt
import math
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from analysis import event_session, excess, build_rows, solve


class EventMathTests(unittest.TestCase):
    def test_market_relative_window_uses_previous_close(self):
        dates = [dt.date(2024,1,i) for i in range(1,6)]
        prices = {(d,'SPY'):100 for d in dates}
        prices.update({(d,'A'):100*(1.1**i) for i,d in enumerate(dates)})
        self.assertAlmostEqual(excess(prices,dates,'A',2,3), math.log(1.1**2))
        self.assertIsNone(excess(prices,dates,'A',0,3))
        self.assertIsNone(excess(prices,dates,'A',2,5))
        del prices[(dates[2], 'A')]
        self.assertIsNone(excess(prices,dates,'A',2,3))

    def test_announcement_session(self):
        dates = [dt.date(2024,1,i) for i in (2,3,4)]
        self.assertEqual(event_session(dates[0],'BMO',dates),0)
        self.assertEqual(event_session(dates[0],'AMC',dates),1)
        self.assertIsNone(event_session(dates[0],'UNKNOWN',dates))

    def test_reconciles_missing_outcome(self):
        dates = [dt.date(2024,1,1)+dt.timedelta(days=i) for i in range(30)]
        prices = {(d,t):100+i for i,d in enumerate(dates) for t in ('SPY','A','B')}
        rows, counts = build_rows(prices,dates,[{'ticker':'A','date':dates[25].isoformat(),'time':'BMO'}],[],{'A','B'},6)
        self.assertEqual(rows,[])
        self.assertEqual(counts['candidate_pairs'],1)
        self.assertEqual(counts['missing_outcome'],1)

    def test_edge_disclosure_prevents_future_knowledge(self):
        dates = [dt.date(2024,1,1)+dt.timedelta(days=i) for i in range(60)]
        prices = {(d,t):100+i for i,d in enumerate(dates) for t in ('SPY','A','B')}
        event = [{'ticker':'A','date':dates[25].isoformat(),'time':'BMO'}]
        edge = [{'supplier':'A','customer':'B','start_date':dates[0].isoformat(),
                 'available_date':dates[26].isoformat(),'end_date':''}]
        rows, counts = build_rows(prices,dates,event,edge,{'A','B'},6)
        self.assertEqual(counts['usable_pairs'],1)
        self.assertEqual(rows[0]['forward'],0)
        edge[0]['available_date'] = dates[25].isoformat()
        rows, _ = build_rows(prices,dates,event,edge,{'A','B'},6)
        self.assertEqual(rows[0]['forward'],1)

    def test_group_control_excludes_announcer_and_recipient(self):
        dates = [dt.date(2024,1,1)+dt.timedelta(days=i) for i in range(60)]
        prices = {(d,t):100.0 for d in dates for t in ('SPY','A','B','C')}
        for i,d in enumerate(dates):
            prices[(d,'A')] = 100.0*(1.1**i)
            prices[(d,'B')] = 100.0*(1.2**i)
            prices[(d,'C')] = 100.0*(1.01**i)
        rows,_ = build_rows(prices,dates,[{'ticker':'A','date':dates[25].isoformat(),'time':'BMO'}],[],{'A','B','C'},6,group_control=True)
        b=next(r for r in rows if r['peer']=='B')
        self.assertAlmostEqual(b['group_momentum'], math.log(1.01**20))

    def test_linear_solver(self):
        self.assertEqual(solve([[2,0],[0,4]],[4,8]),[2,2])

if __name__ == '__main__': unittest.main()
