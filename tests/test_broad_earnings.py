import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from broad_earnings_prepare import threshold_and_exposure,first_session_after_observation,build_events
from broad_earnings_engine import simulate,PriceCoverageError
from broad_identity_exposure_audit import audit
import datetime as dt

class BroadTests(unittest.TestCase):
    def test_nearest_rank_and_strict_greater(self):
        rows=[{'act_symbol':'A','period_end_date':f'2022-{i+1:02}-01','estimate':'1','reported':str(1+x)} for i,x in enumerate([.1,.2,.3,.4,.5])]
        r=threshold_and_exposure(rows,{'A'});self.assertAlmostEqual(r['threshold'],.4);self.assertAlmostEqual(r['historical_positive_signal_fraction'],.2)
    def test_observation_must_precede_session_open(self):
        dates=['2026-06-01','2026-06-02']
        self.assertEqual(first_session_after_observation('2026-06-01T13:29:59Z',dates),dates[0])
        self.assertEqual(first_session_after_observation('2026-06-01T13:30:00Z',dates),dates[1])
    def test_delayed_close_entry_and_open_position_are_accounted(self):
        dates=[(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat() for i in range(4)]
        universe={'A'}|{f'F{i}' for i in range(99)}
        prices={(d,'BIL'):100.0 for d in dates};prices.update({(d,'A'):v for d,v in zip(dates,(100,200,220,242))})
        events=[{'ticker':'A','entry_date':dates[1],'period_end':'2024-12','buy':True}]
        daily,trades,open_positions=simulate(dates,prices,universe,events,mode='signal',exposure=.2,cost_bps=0)
        self.assertAlmostEqual(daily[1]['nav'],1.0)
        self.assertAlmostEqual(daily[-1]['nav'],1.0021)
        self.assertEqual(len(open_positions),1);self.assertEqual(open_positions[0]['ticker'],'A')
        self.assertEqual(trades[0]['date'],dates[1])

    def test_sixty_subsequent_sessions_and_non_signal_exit(self):
        dates=[(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat() for i in range(65)]
        universe={'A'}|{f'F{i}' for i in range(99)};prices={(d,t):100.0 for d in dates for t in ('A','BIL')}
        event={'ticker':'A','entry_date':dates[1],'period_end':'2024-12','buy':True}
        _,trades,opens=simulate(dates,prices,universe,[event],mode='signal',exposure=.2,cost_bps=0)
        self.assertEqual(trades[-1]['date'],dates[61]);self.assertEqual(trades[-1]['reason'],'expiry');self.assertEqual(opens,[])
        reset={'ticker':'A','entry_date':dates[10],'period_end':'2025-03','buy':False}
        _,trades,_=simulate(dates,prices,universe,[event,reset],mode='signal',exposure=.2,cost_bps=0)
        self.assertEqual(trades[-1]['date'],dates[10]);self.assertEqual(trades[-1]['target_stock_weight'],0)

    def test_held_position_crossing_identity_cutoff_fails_closed(self):
        dates=['2025-01-01','2025-01-02','2025-01-03'];universe={'A'}|{f'F{i}' for i in range(99)}
        prices={(d,t):100.0 for d in dates for t in ('A','BIL')}
        with self.assertRaisesRegex(PriceCoverageError,'identity cutoff'):
            simulate(dates,prices,universe,[{'ticker':'A','entry_date':dates[1],'period_end':'2024-12','buy':True}],mode='signal',exposure=.2,cost_bps=0,identity_ends={'A':dates[2]})

    def test_missing_held_price_fails_instead_of_dropping_loss(self):
        dates=['2025-01-01','2025-01-02','2025-01-03'];universe={'A'}|{f'F{i}' for i in range(99)}
        prices={(d,'BIL'):100.0 for d in dates};prices[(dates[1],'A')]=100
        with self.assertRaisesRegex(PriceCoverageError,'A 2025-01-03'):
            simulate(dates,prices,universe,[{'ticker':'A','entry_date':dates[1],'period_end':'2024-12','buy':True}],mode='signal',exposure=.2,cost_bps=0)

    def test_comparator_buys_fraction_even_on_non_signal_event(self):
        dates=['2025-01-01','2025-01-02'];universe={'A'}|{f'F{i}' for i in range(99)}
        prices={(d,'BIL'):100.0 for d in dates};prices[(dates[1],'A')]=100
        event={'ticker':'A','entry_date':dates[1],'period_end':'2024-12','buy':False}
        _,trades,_=simulate(dates,prices,universe,[event],mode='exposure',exposure=.2,cost_bps=0)
        self.assertEqual(trades[0]['target_stock_weight'],.2)

    def test_identity_end_blocks_new_event_without_deleting_slot(self):
        event={'act_symbol':'A','period_end_date':'2025-09-30','observed_utc':'2025-10-17 01:00:00','commit':'a','reported':'2','estimate':'1'}
        details=[]
        events,counts=build_events([event],{'A'},['2025-10-17'],.2,[],{'A':'2025-10-15'},details)
        self.assertEqual(events,[]);self.assertEqual(counts['identity_cutoff_no_new_entry'],1)
        self.assertEqual(details[0]['ticker'],'A')

    def test_price_free_identity_audit_accounts_for_non_signal_exit(self):
        dates=[(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat() for i in range(70)]
        prepared={'identity_ends':{'A':dates[20]},'threshold':{'historical_positive_signal_fraction':.2},'events':[{'ticker':'A','period_end':'2024-12','entry_date':dates[1],'buy':True},{'ticker':'A','period_end':'2025-03','entry_date':dates[10],'buy':False}]}
        records=audit(prepared,dates)['records']
        self.assertFalse(next(r for r in records if r['mode']=='signal')['held_at_cutoff'])
        self.assertTrue(next(r for r in records if r['mode']=='exposure')['held_at_cutoff'])

    def test_ineligible_first_record_cannot_be_replaced(self):
        base=[];rows=[{'act_symbol':'A','period_end_date':'2026-01-01','observed_utc':'2026-01-10 01:00:00','commit':'a','reported':'1','estimate':'.01'}, {'act_symbol':'A','period_end_date':'2026-01-01','observed_utc':'2026-01-11 01:00:00','commit':'b','reported':'1','estimate':'.5'}]
        events,counts=build_events(rows,{'A'},['2026-01-12'],.1,base)
        self.assertEqual(events,[]);self.assertEqual(counts['nonfinite_or_small_estimate'],1);self.assertEqual(counts['already_complete_or_later_revision'],1)

if __name__=='__main__':unittest.main()
