import unittest
from src.broad_forecast_provenance import choose_commit, match_period, latest_fresh_target


class ForecastTimingGuards(unittest.TestCase):
    def test_commit_at_release_midnight_is_not_pre_release(self):
        logs = [{'message':'eps_estimate 2025-02-05 update','date':date,'commit_hash':str(i)}
                for i,date in enumerate(['2025-02-06 04:59:59','2025-02-06 05:00:00'])]
        self.assertEqual(choose_commit(logs,'2025-02-06')['commit_hash'],'0')

    def test_missing_target_never_substitutes_next_quarter(self):
        rows = [{'period':'Next Quarter','period_end_date':'2025-06-30'}]
        self.assertEqual(match_period(rows,'2025-03-31'),[])
        self.assertEqual(len(match_period(rows,'2025-06-30')),1)

    def test_issuer_date_can_precede_global_update(self):
        rows = [{'date':date,'period':'Current Quarter','period_end_date':'2025-02-28'}
                for date in ['2025-03-09','2025-03-16','2025-03-23','2025-03-25']]
        self.assertEqual([r['date'] for r in latest_fresh_target(rows,'2025-02-28','2025-03-25')],['2025-03-23'])

    def test_duplicate_latest_target_is_retained_as_ambiguous(self):
        row = {'date':'2025-03-23','period':'Current Quarter','period_end_date':'2025-02-28'}
        self.assertEqual(len(latest_fresh_target([row,dict(row)],'2025-02-28','2025-03-25')),2)
