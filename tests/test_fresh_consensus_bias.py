import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from fresh_consensus_bias import analyze,known_before_release

class FreshTests(unittest.TestCase):
    def row(self,i):
        return {'ticker':'A','period_end':f'202{i}-01','reported_date':f'202{i}-02-20','snapshot_date':f'202{i}-02-18','commit_at':f'202{i}-02-19T03:00:00Z','cutoff_days':'1','release_date_verified':'true','eps_basis_verified':'true','actual_eps':str(1+i/10),'consensus':'1'}
    def test_commit_at_midnight_new_york_is_strict(self):
        r=self.row(4);r['commit_at']='2024-02-20T04:59:59Z';self.assertTrue(known_before_release(r,14));r['commit_at']='2024-02-20T05:00:00Z';self.assertFalse(known_before_release(r,14))
    def test_prior_label_must_precede_commit_local_date(self):
        rows=[self.row(i) for i in range(6)]
        rows[3]['reported_date']='2024-02-18'
        rows[3]['snapshot_date']='2024-02-16'
        rows[3]['commit_at']='2024-02-17T03:00:00Z'
        predicted,_=analyze(rows,{'A'},'2024-02-20','2024-02-20')
        self.assertEqual(predicted,[])

    def test_only_reported_prior_history_and_minimum(self):
        rows=[self.row(i) for i in range(6)]
        p,_=analyze(rows,{'A'},'2024-01-01','2025-12-31')
        self.assertEqual(p[0]['n_prior_own'],4);self.assertAlmostEqual(p[0]['trailing8_median'],.15)
        self.assertAlmostEqual(p[0]['half_median'],.075)
        rows[5]['actual_eps']='999';q,_=analyze(rows,{'A'},'2024-01-01','2024-12-31');self.assertEqual(p[0]['trailing8_median'],q[0]['trailing8_median'])

if __name__=='__main__':unittest.main()
