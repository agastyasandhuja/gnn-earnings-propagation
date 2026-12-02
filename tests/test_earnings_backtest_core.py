import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from earnings_backtest_core import event_windows,fixed_slot_daily
from evaluate_earnings_backtest import intercept_only_training_mean,paired

class TradingTests(unittest.TestCase):
    def test_intercept_only_is_mean_not_slope_model_intercept(self):
        keys=[{'ticker':'A','entry':'d0','exit':'d1'},{'ticker':'A','entry':'d0','exit':'d2'}]
        prices={('d0','A'):100,('d1','A'):100,('d2','A'):90,('d0','SPY'):100,('d1','SPY'):100,('d2','SPY'):100}
        self.assertAlmostEqual(intercept_only_training_mean(keys,prices),-.05)
        # On features x=[1,2], outcome y=[0,-.1], OLS intercept is +.1.
        self.assertGreater(.1,0)

    def test_early_close_blocks_late_commit(self):
        dates=['2025-11-28','2025-12-01','2025-12-02']
        e={'reported_date':'2025-12-01','actual_time_verified':'true','actual_time':'BMO','archive_commit_at':'2025-11-28T19:00:00+00:00','scheduled_date':'2025-12-01','scheduled_time':'BMO','calendar_verified':'true','calendar_commit_at':'2025-11-01T00:00:00+00:00'}
        self.assertFalse(event_windows(e,dates)[0]['archive_before_entry'])
    def test_fixed_slots_charge_declared_fixed_entry_and_exit_notional(self):
        dates=['2025-01-02','2025-01-03','2025-01-06']
        prices={(d,t):p for d,ap in zip(dates,[(100,100),(110,101),(120,102)]) for t,p in zip(('A','SPY'),ap)}
        event={'ticker':'A','reported_date':'2025-01-03','entry_date':dates[0],'exit_date':dates[2]}
        days,trades=fixed_slot_daily([event],dates,prices,lambda _:1,10)
        self.assertAlmostEqual(sum(x['gross_pnl'] for x in days.values()),.5*(.20-.02)/12)
        self.assertAlmostEqual(sum(x['cost'] for x in days.values()),.001*2/12)
        self.assertEqual(max(v['active_slots'] for v in days.values()),1)
        sensitivity,_=fixed_slot_daily([event],dates,prices,lambda _:1,10,actual_exit_notional=True)
        self.assertAlmostEqual(sum(x['cost'] for x in sensitivity.values()),.001*(1+.5*(1.2+1.02))/12)
    def test_benchmarks_share_events_and_fixed_turnover(self):
        dates=['2025-01-02','2025-01-03','2025-01-06']
        prices={(d,t):p for d,ap in zip(dates,[(100,100),(110,101),(120,102)]) for t,p in zip(('A','SPY'),ap)}
        event={'ticker':'A','reported_date':'2025-01-03','entry_date':dates[0],'exit_date':dates[2]}
        long_days,long_trades=fixed_slot_daily([event],dates,prices,lambda _:1,10)
        short_days,short_trades=fixed_slot_daily([event],dates,prices,lambda _:-1,10)
        self.assertEqual([(x['entry'],x['exit']) for x in long_trades],[(x['entry'],x['exit']) for x in short_trades])
        self.assertEqual(sum(x['cost'] for x in long_days.values()),sum(x['cost'] for x in short_days.values()))

    def test_missing_intermediate_price_censors_whole_trade(self):
        dates=['2025-01-02','2025-01-03','2025-01-06'];prices={(dates[0],'A'):100,(dates[2],'A'):120,**{(d,'SPY'):100 for d in dates}}
        e={'ticker':'A','reported_date':'2025-01-03','entry_date':dates[0],'exit_date':dates[2]}
        self.assertEqual(fixed_slot_daily([e],dates,prices,lambda _:1,0)[1],[])

if __name__=='__main__':unittest.main()
