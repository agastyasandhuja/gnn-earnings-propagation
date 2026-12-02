import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from broad_corporate_actions import settle_position,SettlementError

class SettlementTests(unittest.TestCase):
    def test_cash_is_locked_without_invented_receipt_date(self):
        action={'baseline_ticker':'A','entitlement_verified':True,'consideration_verified':True,'source_urls':['issuer'],'effective_date':'2025-01-03','kind':'cash_merger','cash_per_original_share':'71'}
        r=settle_position(ticker='A',stock_value=100,last_original_raw_close=50,day='2025-01-03',action=action)
        self.assertEqual(r['cash_receivable'],142);self.assertEqual(r['cash_receipt_date'],'');self.assertIsNone(r['stock_delivery'])
    def test_unverified_delivery_never_liquidates_successor(self):
        action={'baseline_ticker':'A','entitlement_verified':True,'consideration_verified':True,'source_urls':['issuer'],'effective_date':'2025-01-03','kind':'stock_cash_merger','cash_per_original_share':'0','stock_deliveries':[{'ticker':'B','shares_per_original_share':'.625','same_issuer':False}],'delivery_verified':False}
        with self.assertRaisesRegex(SettlementError,'delivery or liquidation'):
            settle_position(ticker='A',stock_value=100,last_original_raw_close=50,day='2025-01-03',action=action,successor_raw_close=40,scheduled_exit='2025-03-01')
        action.update(delivery_verified=True,stock_delivery_date='2025-01-03',liquidation_date='2025-01-03',liquidation_verified=True,liquidation_date_kind='earliest_verified_tradable')
        r=settle_position(ticker='A',stock_value=100,last_original_raw_close=50,day='2025-01-03',action=action,successor_raw_close=40,scheduled_exit='2025-03-01')
        self.assertEqual(r['stock_delivery']['units'],1.25);self.assertEqual(r['stock_delivery']['value'],50)
    def test_unknown_recovery_does_not_become_zero(self):
        action={'baseline_ticker':'A','entitlement_verified':True,'consideration_verified':False,'source_urls':['issuer'],'effective_date':'2025-01-03','kind':'cancellation_recovery','cash_per_original_share':None}
        with self.assertRaises(SettlementError):settle_position(ticker='A',stock_value=100,last_original_raw_close=50,day='2025-01-03',action=action)

if __name__=='__main__':unittest.main()

class SlotSettlementTests(unittest.TestCase):
    def setup_case(self):
        import datetime as dt
        dates=[(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat() for i in range(65)]
        universe={'A'}|{f'F{i}' for i in range(99)}
        prices={(d,'BIL'):100.0 for d in dates}
        prices.update({(dates[i],'A'):100.0 for i in range(3)})
        event={'ticker':'A','entry_date':dates[1],'period_end':'2024-12','buy':True}
        action={'baseline_ticker':'A','entitlement_verified':True,'consideration_verified':True,'source_urls':['issuer'],
           'effective_date':dates[3],'last_trading_date':dates[2],'kind':'cash_merger','cash_per_original_share':'120'}
        return dates,universe,prices,event,action
    def test_cash_payoff_remains_locked_across_expiry(self):
        from broad_earnings_engine_actions import simulate
        dates,u,prices,e,a=self.setup_case()
        daily,trades,opened=simulate(dates,prices,u,[e],mode='signal',exposure=.2,cost_bps=0,identity_ends={'A':dates[3]},actions={'A':a},raw_prices={(dates[2],'A'):100})
        self.assertAlmostEqual(daily[3]['nav'],1.002)
        self.assertAlmostEqual(daily[-1]['locked_receivables'],.012)
        self.assertTrue(any(t['reason']=='scheduled_exit_with_locked_receivable' for t in trades))
        self.assertEqual(opened[0]['ticker'],'A')
    def test_verified_successor_is_held_until_original_expiry(self):
        from broad_earnings_engine_actions import simulate
        dates,u,prices,e,a=self.setup_case()
        for i,d in enumerate(dates[3:]):prices[(d,'B')]=40.0+i
        a.update(kind='stock_cash_merger',cash_per_original_share='0',
          stock_deliveries=[{'ticker':'B','shares_per_original_share':'.625','same_issuer':False}],
          delivery_verified=True,stock_delivery_date=dates[3],liquidation_date=dates[3],
          liquidation_verified=True,liquidation_date_kind='earliest_verified_tradable')
        daily,trades,opened=simulate(dates,prices,u,[e],mode='signal',exposure=.2,cost_bps=0,
          identity_ends={'A':dates[3]},actions={'A':a},raw_prices={(dates[2],'A'):100,(dates[3],'B'):40})
        self.assertTrue(any(x['reason']=='mandatory_settlement' and x['successor']=='B' for x in trades))
        self.assertEqual(trades[-1]['date'],dates[61]);self.assertEqual(trades[-1]['reason'],'expiry')
        self.assertEqual(opened,[]);self.assertGreater(daily[-1]['nav'],daily[3]['nav'])

    def test_cash_only_enters_bil_after_verified_receipt(self):
        from broad_earnings_engine_actions import simulate
        dates,u,prices,e,a=self.setup_case();a.update(cash_receipt_date=dates[5],receipt_verified=True)
        daily,_,_=simulate(dates,prices,u,[e],mode='signal',exposure=.2,cost_bps=0,identity_ends={'A':dates[3]},actions={'A':a},raw_prices={(dates[2],'A'):100})
        self.assertAlmostEqual(daily[4]['locked_receivables'],.012)
        self.assertEqual(daily[5]['locked_receivables'],0)

class NoActionConsistencyTests(unittest.TestCase):
    def test_action_engine_preserves_existing_rule_without_actions(self):
        import datetime as dt
        from broad_earnings_engine import simulate as plain
        from broad_earnings_engine_actions import simulate as with_actions
        dates=[(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat() for i in range(6)]
        universe={'A'}|{f'F{i}' for i in range(99)}
        prices={(d,'BIL'):100+i*.1 for i,d in enumerate(dates)}
        prices.update({(d,'A'):100+i*2 for i,d in enumerate(dates)})
        events=[{'ticker':'A','entry_date':dates[1],'period_end':'2024-12','buy':True}]
        for mode in ('signal','exposure'):
            a,_,_=plain(dates,prices,universe,events,mode=mode,exposure=.2,cost_bps=25)
            b,_,_=with_actions(dates,prices,universe,events,mode=mode,exposure=.2,cost_bps=25)
            for x,y in zip(a,b):self.assertAlmostEqual(x['nav'],y['nav'],places=14)
