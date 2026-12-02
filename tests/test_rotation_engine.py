import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from rotation_engine import rebalance,simulate,sma_slot_weights,industry_12_1_weights

class RotationTests(unittest.TestCase):
    def test_cost_is_self_financing_and_cash_trade_not_double_counted(self):
        values,turnover,cost=rebalance({'CASH':1}, {'A':1},1,.001)
        self.assertAlmostEqual(turnover,1/1.001)
        self.assertAlmostEqual(sum(values.values())+cost,1)
        self.assertAlmostEqual(values['A'],1/1.001)
    def test_next_day_close_prevents_signal_day_profit(self):
        dates=['2024-01-30','2024-01-31','2024-02-01','2024-02-02']
        prices={(d,'A'):p for d,p in zip(dates,[100,200,300,330])}
        orders={'2024-02-01':{'signal_date':'2024-01-31','weights':{'A':1}}}
        out=simulate(dates,prices,orders,cost_bps=0)
        self.assertAlmostEqual(out[-1]['nav'],1.1)
        with self.assertRaises(ValueError):simulate(dates,prices,{'2024-02-01':{'signal_date':'2024-02-01','weights':{'A':1}}})
    def test_ten_month_sma_and_twelve_minus_one_skip_recent(self):
        ends=[f'202{i//12+1}-{i%12+1:02}-28' for i in range(13)]
        prices={(d,'A'):float(i+1) for i,d in enumerate(ends)}
        prices.update({(d,'B'):float(20-i) for i,d in enumerate(ends)})
        self.assertEqual(sma_slot_weights(ends[-1],ends,prices,['A','B']),{'A':.5,'BIL':.5})
        original=industry_12_1_weights(ends[-1],ends,prices,['A','B'],count=1)
        prices[(ends[-1],'A')]=.1
        self.assertEqual(original,industry_12_1_weights(ends[-1],ends,prices,['A','B'],count=1))

    def test_missing_held_data_fails_closed(self):
        dates=['2024-01-01','2024-01-02','2024-01-03'];prices={(dates[1],'A'):100}
        with self.assertRaisesRegex(ValueError,'missing held ETF price'):
            simulate(dates,prices,{dates[1]:{'signal_date':dates[0],'weights':{'A':1}}})

if __name__=='__main__':unittest.main()
