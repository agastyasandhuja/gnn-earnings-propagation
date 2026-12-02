import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from supplier_forecast_model import prior_features,predict

class SupplierForecastTests(unittest.TestCase):
    def test_later_report_and_same_period_are_not_history(self):
        row={'ticker':'PG','period_end':'2025-03','decision_date':'2025-02-20'}
        rows=[{'ticker':'PG','period_end':'2024-03','outcome_date':'2024-04-01','target':.2}, {'ticker':'PG','period_end':'2024-12','outcome_date':'2025-02-21','target':99}]
        self.assertEqual(prior_features(row,rows),{'bias':.2,'seasonality':.2})
    def test_prediction_invariant_to_heldout_label(self):
        rows=[{'ticker':'PG','period_end':f'2023-{i:02}-01','decision_date':f'2023-{i:02}-01','outcome_date':f'2023-{i:02}-20','target':i/100} for i in range(1,11)]
        test={'ticker':'PG','period_end':'2024-01-01','decision_date':'2024-01-15','outcome_date':'2024-03-01','target':.1}
        x=predict(rows,[test])[0]; test['target']=1000; y=predict(rows,[test])[0]
        self.assertEqual(x['walmart_information'],y['walmart_information'])
        self.assertEqual(x['supplier_bias'],y['supplier_bias'])

if __name__=='__main__':unittest.main()
