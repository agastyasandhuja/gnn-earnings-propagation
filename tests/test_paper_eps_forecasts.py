import datetime as dt
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from paper_eps_forecasts import build_forecasts,build_scores,append_unique,anchor_ledger,verify_ledger,verify_forecast_math

class PaperForecastTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime.fromisoformat('2026-11-19T23:00:00+00:00')
        self.c={'ticker':'SJM','period_end':'2026-10','scheduled_date':'2026-11-24','snapshot_date':'2026-11-15','commit_at':'2026-11-16T03:02:00+00:00','schedule_known_at':'2026-11-19T22:00:00+00:00','consensus':'2.50','source_url':'https://example.com/f','schedule_source_url':'https://example.com/s','commit_hash':'abc','share_basis':'provider native'}
        self.history=[{'ticker':'SJM','period_end':f'202{i}-10','reported_date':f'202{i}-11-01','snapshot_date':f'202{i}-10-25','commit_at':f'202{i}-10-26T04:00:00Z','cutoff_days':'1','status':'matched','release_date_verified':'true','eps_basis_verified':'true','actual_eps':str(1+i/10),'consensus':'1','actual_source_url':'https://example.com/a'} for i in range(2,6)]
    def test_no_future_labels_and_history_before_commit(self):
        future={**self.history[0],'reported_date':'2026-11-22','actual_eps':'not-a-number'}
        records,_=build_forecasts([self.c],self.history+[future],self.now,{'history':'h','candidates':'c'})
        self.assertEqual(len(records),1);self.assertEqual(records[0]['prior_count'],4);self.assertAlmostEqual(records[0]['forecast_eps'],3.375)
        self.assertEqual(records[0]['issued_at'],'2026-11-19T23:00:00+00:00')
    def test_postdated_source_and_stale_snapshot_are_rejected(self):
        future={**self.c,'commit_at':'2026-11-20T00:00:00Z'}
        records,skips=build_forecasts([future],self.history,self.now,{'history':'h','candidates':'c'})
        self.assertFalse(records);self.assertEqual(skips[0]['reason'],'input_not_yet_public')
        stale={**self.c,'scheduled_date':'2026-12-10'}
        self.assertEqual(build_forecasts([stale],self.history,self.now,{'history':'h','candidates':'c'})[1][0]['reason'],'snapshot_outside_14_day_window')

    def test_append_is_idempotent_and_conflicts_fail(self):
        records,_=build_forecasts([self.c],self.history,self.now,{'history':'h','candidates':'c'})
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'ledger.jsonl';self.assertEqual(len(append_unique(p,records,'forecast_id',('forecast_eps',))),1)
            self.assertEqual(append_unique(p,records,'forecast_id',('forecast_eps',)),[])
            with self.assertRaises(ValueError):append_unique(p,[{**records[0],'forecast_eps':99}],'forecast_id',('forecast_eps',))
    def test_existing_period_reissue_and_ledger_tampering_are_rejected(self):
        records,_=build_forecasts([self.c],self.history,self.now,{'history':'h','candidates':'c'})
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'ledger.jsonl';append_unique(p,records,'forecast_id',('forecast_eps',),unique_natural=True);anchor_ledger(p)
            verify_ledger(p);verify_forecast_math(records)
            with self.assertRaises(ValueError):
                append_unique(p,[{**records[0],'forecast_id':'different'}],'forecast_id',('forecast_eps',),unique_natural=True)
            p.write_text(p.read_text().replace('3.375','9.375'))
            with self.assertRaises(ValueError):verify_ledger(p)

    def test_score_cannot_use_unverified_or_preforecast_actual(self):
        forecasts,_=build_forecasts([self.c],self.history,self.now,{'history':'h','candidates':'c'})
        a={'ticker':'SJM','period_end':'2026-10','reported_date':'2026-11-24','release_date_verified':'true','eps_basis_verified':'true','source_url':'https://example.com/earnings','actual_eps':'3'}
        self.assertEqual(build_scores(forecasts,[a],self.now)[0],[])
        later=dt.datetime.fromisoformat('2026-11-25T12:00:00+00:00')
        scores,_=build_scores(forecasts,[a],later);self.assertEqual(len(scores),1)
        a['eps_basis_verified']='false';self.assertEqual(build_scores(forecasts,[a],later)[0],[])
        a['eps_basis_verified']='true';a['release_at']='2026-11-24T07:00:00'
        self.assertEqual(build_scores(forecasts,[a],later)[0],[])
        a['release_at']='2026-11-24T07:00:00-05:00';self.assertEqual(len(build_scores(forecasts,[a],later)[0]),1)

if __name__=='__main__':unittest.main()
