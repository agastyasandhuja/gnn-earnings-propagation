import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from run_supplier_holdout import train_before_decision,make_pairs

class HoldoutTests(unittest.TestCase):
    def test_january_target_requires_november_decision_purge(self):
        rows=[{'decision_date':'2025-08-01','outcome_date':'2025-10-01'},
              {'decision_date':'2025-11-20','outcome_date':'2025-12-15'}]
        self.assertEqual(train_before_decision(rows,'2025-11-20'),[rows[0]])
        self.assertEqual(train_before_decision(rows,'2026-02-19'),rows)
    def test_first_next_report_chosen_before_basis_exclusion(self):
        source=[{'reported_date':'2026-02-19','period_end':'2026-01','actual_eps':'1'}]
        targets=[{'ticker':'PG','period_end':'2026-03','reported_date':'2026-04-01','issuer_actual_eps':'1','release_date_verified':'true','eps_basis_verified':'false'},
                 {'ticker':'PG','period_end':'2026-06','reported_date':'2026-05-01','issuer_actual_eps':'2','release_date_verified':'true','eps_basis_verified':'true'}]
        result=make_pairs(source,targets)
        self.assertEqual(result[0]['suppliers'][0]['period_end'],'2026-03')

if __name__=='__main__':unittest.main()
