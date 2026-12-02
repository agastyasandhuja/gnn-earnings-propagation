import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
from audit_sec_stock_earnings import compare_stock_row, reference_identity, reference_stock
from sec_security_earnings import security_feature
from test_sec_earnings_identity import interval
from test_sec_reported_earnings import CALENDAR, CIK, TAGS, build_reports, doc, filing, pair


class IndependentStockFeatureAuditTests(unittest.TestCase):
    def test_event_sweep_detects_one_day_gap_and_interior_identity_change(self):
        rows=[interval('2023-04-30','2023-05-15'),interval('2023-05-17','2023-05-31')]
        self.assertEqual(reference_identity(rows,'2023-04-30','2023-05-31')[1],'historical_identity_gap')
        rows=[interval('2023-04-30','2023-05-31'),interval('2023-05-16','2023-05-16','0000000456')]
        self.assertEqual(reference_identity(rows,'2023-04-30','2023-05-31')[1],'competing_or_changed_historical_identity')
        rows=[interval('2023-04-30','2023-05-15'),interval('2023-05-16','2023-05-31')]
        self.assertEqual(reference_identity(rows,'2023-04-30','2023-05-31')[1],'verified_continuous_identity')

    def test_reference_agrees_with_engine_on_dated_identity_and_report_evidence(self):
        reports=build_reports(CIK,{TAGS[0]:doc(pair()),TAGS[1]:None},[filing()],CALENDAR)
        rows=[interval('2023-01-01','2023-12-31')];period=2023*12+4
        expected=reference_stock(12345,period,10,rows,{CIK:'resolved'},{CIK:reports})
        actual=security_feature(12345,'2023-04-30','2023-05-31',rows,{CIK:'resolved'},{CIK:reports})
        actual.update(signal_period=period,holding_period=period+1,sector=10)
        compare_stock_row(expected,actual)
        self.assertEqual(expected['status'],'usable')
        self.assertEqual(expected['accessions'],reports[0]['accessions'])
        for value in (float('nan'),float('inf'),True,None):
            with self.assertRaises(ValueError):compare_stock_row(expected,dict(actual,growth=value))

    def test_stale_report_and_new_unknown_period_remain_explicit(self):
        reports=build_reports(CIK,{TAGS[0]:doc(pair()),TAGS[1]:None},[filing()],CALENDAR)
        rows=[interval('2023-01-01','2023-12-31')]
        stale=reference_stock(12345,2023*12+10,10,rows,{CIK:'resolved'},{CIK:reports})
        self.assertEqual(stale['status'],'stale_report')
        unknown=dict(cik=CIK,period_end=None,filed='2023-05-04',available_date='2023-05-08',
                     accessions=['0000000123-23-000099'],status='unverified_report_period_metadata')
        blocked=reference_stock(12345,2023*12+4,10,rows,{CIK:'resolved'},{CIK:reports+[unknown]})
        self.assertEqual(blocked['status'],'newer_unverified_report_period')
        self.assertNotIn('growth',blocked)


if __name__=='__main__':unittest.main()
