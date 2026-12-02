import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from consensus_fundamentals import latest_before,match_events,surprise,evaluate_expanding,evaluate_supplier_forecasts

class ConsensusTests(unittest.TestCase):
    def test_strict_pre_event_and_no_unverified_vintage(self):
        base={'ticker':'WMT','period_end':'2024-01-31','estimated_eps':'1.00','source_url':'x','share_basis':'adjusted'}
        rows=[dict(base,estimate_asof_date='2024-02-18',estimate_vintage_status='verified_point_in_time'),dict(base,estimate_asof_date='2024-02-20',estimate_vintage_status='verified_point_in_time'),dict(base,estimate_asof_date='2024-02-19',estimate_vintage_status='unknown')]
        self.assertEqual(latest_before(rows,'WMT','2024-01-31','2024-02-20')['estimate_asof_date'],'2024-02-18')
    def test_zero_and_negative_consensus(self):
        self.assertIsNone(surprise(1,0));self.assertAlmostEqual(surprise(-.8,-1),.2)
    def test_no_training_on_outcomes_unreported_by_decision_date(self):
        rows=[]
        for i in range(1,12):
            date=f'2024-{i:02}-01'; end=f'2024-{i:02}-20'
            rows.append({'date':date,'source_signal':i*.01,'equal_weight_target':i*.02,'suppliers':[{'reported_date':end}]})
        results=evaluate_expanding(rows,min_history=8)
        self.assertEqual(results['predictions'][0]['date'],'2024-09-01')
        self.assertEqual(results['predictions'][0]['n_train_events'],8)
        rows[7]['suppliers'][0]['reported_date']='2024-12-01'
        results=evaluate_expanding(rows,min_history=8)
        self.assertEqual(results['predictions'][0]['date'],'2024-10-01')

    def test_supplier_comparison_uses_identical_rows_and_only_past_outcomes(self):
        rows=[]
        for i in range(1,12):
            date=f'2024-{i:02}-01'; end=f'2024-{i:02}-20'
            target={'ticker':'PG','reported_date':end,'period_end':date,'surprise':i*.01,'actual_eps':1.,'consensus_eps':.9}
            rows.append({'date':date,'source_signal':i*.01,'equal_weight_target':i*.01,'suppliers':[target]})
        result=evaluate_supplier_forecasts(rows,min_history=8)
        metrics=result['metrics'];self.assertEqual(metrics['zero']['n_supplier_forecasts'],3)
        self.assertEqual(metrics['zero']['n_supplier_forecasts'],metrics['supplier_bias_plus_wmt']['n_supplier_forecasts'])
        first=result['predictions'][0]['supplier_bias_plus_wmt']
        rows[8]['suppliers'][0]['surprise']=999
        self.assertEqual(first,evaluate_supplier_forecasts(rows,min_history=8)['predictions'][0]['supplier_bias_plus_wmt'])

    def test_do_not_skip_first_supplier_release_to_find_later_estimate(self):
        events=[{'date':'2024-02-20'}]
        actual=[{'ticker':'WMT','period_end':'2024-01-31','reported_date':'2024-02-20','actual_eps':'1.1','share_basis':'a','source_url':'x'}, {'ticker':'PG','period_end':'2024-03-31','reported_date':'2024-04-10','actual_eps':'2','share_basis':'a','source_url':'y'}, {'ticker':'PG','period_end':'2024-06-30','reported_date':'2024-05-10','actual_eps':'2','share_basis':'a','source_url':'z'}]
        estimates=[{'ticker':'WMT','period_end':'2024-01-31','estimate_asof_date':'2024-02-19','estimated_eps':'1','share_basis':'a','estimate_vintage_status':'verified_point_in_time','source_url':'x'}, {'ticker':'PG','period_end':'2024-06-30','estimate_asof_date':'2024-02-19','estimated_eps':'1','share_basis':'a','estimate_vintage_status':'verified_point_in_time','source_url':'z'}]
        rows,audit=match_events(events,estimates,actual); self.assertEqual(rows,[]);self.assertEqual(audit[0]['reason'],'no_eligible_next_supplier_reports')

if __name__=='__main__':unittest.main()
