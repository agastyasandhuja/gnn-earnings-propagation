import unittest
from src.broad_archive_calibration import materialize,predict_panel


class DiagnosticKnowledgeGuards(unittest.TestCase):
    def row(self,quarter,filing,known,commit='2025-01-15 02:00:00'):
        return {'ticker':'ABC','period_end':quarter,'filing_date':filing,'actual_known_at':known,
                'commit_at':commit,'target':.1,'consensus':1.,'report_date_equals_filing_date':True}

    def test_future_known_actual_cannot_supply_fourth_training_error(self):
        history=[self.row(f'2024-{month:02d}-30',f'2024-{month+1:02d}-15','2024-12-01 00:00:00') for month in [1,4,7]]
        history.append(self.row('2024-10-31','2024-11-15','2025-01-16 00:00:00'))
        target=self.row('2024-12-31','2025-02-01','2025-02-02 00:00:00')
        predictions,counts=predict_panel(history+[target])
        self.assertEqual(predictions,[])
        self.assertEqual(counts['insufficient_prior_history'],1)

    def test_available_actual_alone_does_not_make_future_filing_a_past_error(self):
        history=[self.row(f'2024-{month:02d}-30',f'2024-{month+1:02d}-15','2024-12-01 00:00:00') for month in [1,4,7]]
        history.append(self.row('2024-10-31','2025-01-20','2025-01-01 00:00:00'))
        target=self.row('2024-12-31','2025-02-01','2025-02-02 00:00:00')
        predictions,_=predict_panel(history+[target])
        self.assertEqual(predictions,[])

    def test_target_whose_actual_was_already_known_is_rejected(self):
        row={'ticker':'ABC','period_end':'2024-12-31','status':'planned','query_id':'0',
             'forecast_cutoff_date':'2025-01-20','commit_at':'2025-01-19 01:00:00',
             'actual_known_at':'2025-01-18 00:00:00','actual_eps':'1.1'}
        snapshot={'act_symbol':'ABC','period_end_date':'2024-12-31','period':'Current Quarter',
                  'date':'2025-01-18','consensus':'1.0'}
        eligible,excluded=materialize([row],{'0':[snapshot]})
        self.assertEqual(eligible,[])
        self.assertEqual(excluded[0]['status'],'target_actual_already_available')
