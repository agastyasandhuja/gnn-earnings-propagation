import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from walmart_suppliers import share_asof, summarize, predictive_metrics

class WalmartTests(unittest.TestCase):
    def test_publication_and_staleness_guard(self):
        row={'supplier':'PG','customer':'WMT','period_end':'2022-06-30','available_date':'2022-08-06','revenue_share':'0.15'}
        self.assertIsNone(share_asof([row],'PG','2022-08-05'))
        self.assertEqual(share_asof([row],'PG','2022-08-06'),0.15)
        self.assertIsNone(share_asof([row],'PG','2024-03-01'))

    def test_two_sided_cost_and_negative_signal(self):
        row={'date':'2024-01-01','signal_close':'2024-01-02','exit_close':'2024-01-08','source_reaction':-.2,'source_unexpected':-.1,'controls':['C'],'hedge_return_3_6':.01,'hedge_return_2_6':.02,'suppliers':[{'ticker':'PG','return_3_6':-.03,'return_2_6':-.04,'overlapping_supplier_filing_dates':[],'revenue_share':.1}]}
        s=summarize([row],True)
        self.assertAlmostEqual(s['events'][0]['strategy_gross'],.04)
        self.assertAlmostEqual(s['strategy_gross_and_costs']['10']['mean'],.036)

    def test_expanding_forecast_excludes_current_outcome(self):
        rows=[{'date':f'2024-01-{i+1:02}','signal_close':f'2024-02-{i+1:02}','exit_close':f'2024-02-{i+1:02}','source_reaction':i*.01,'source_unexpected':i*.01,'excess_3_6':i*.001} for i in range(10)]
        pred=predictive_metrics(rows)['predictions'][0]
        rows[8]['excess_3_6']=999
        self.assertEqual(pred['source_unexpected'],predictive_metrics(rows)['predictions'][0]['source_unexpected'])

if __name__=='__main__': unittest.main()
