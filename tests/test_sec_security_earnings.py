import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from sec_security_earnings import security_feature
from test_sec_earnings_identity import interval
from test_sec_reported_earnings import CALENDAR, CIK, TAGS, build_reports, doc, filing, pair


class StockEarningsFeatureTests(unittest.TestCase):
    def setUp(self):
        self.reports = build_reports(CIK, {TAGS[0]: doc(pair()), TAGS[1]: None}, [filing()], CALENDAR)
        self.intervals = [interval('2023-01-01', '2023-12-31')]

    def feature(self, signal='2023-05-03', graph='2023-04-30', rows=None, states=None, reports=None):
        return security_feature(12345, graph, signal, self.intervals if rows is None else rows,
                                {CIK: 'resolved'} if states is None else states,
                                {CIK: self.reports} if reports is None else reports)

    def test_feature_obeys_availability_and_preserves_report_evidence(self):
        self.assertEqual(self.feature(signal='2023-05-02')['status'], 'no_available_report')
        row = self.feature()
        self.assertEqual(row['status'], 'usable')
        self.assertAlmostEqual(row['growth'], 1 / 3)
        self.assertEqual(row['filed'], '2023-05-01')
        self.assertEqual(row['cik'], CIK)

    def test_stable_graph_identity_does_not_inherit_predecessor_report(self):
        rows = [interval('2023-05-02', '2023-12-31')]
        self.assertEqual(self.feature(graph='2023-05-02', rows=rows)['status'], 'historical_identity_gap')
        rows = [interval('2023-01-01', '2023-05-01', '0000000456'), *rows]
        self.assertEqual(self.feature(graph='2023-05-02', rows=rows)['status'],
                         'competing_or_changed_historical_identity')

    def test_failed_source_and_unqueried_issuer_are_not_empty_resolved_series(self):
        row = self.feature(states={CIK: 'unverified_concept_source'})
        self.assertEqual(row['status'], 'unverified_concept_source')
        self.assertNotIn('growth', row)
        self.assertEqual(self.feature(states={})['status'], 'unqueried_historical_issuer')
        with self.assertRaises(ValueError):
            self.feature(reports={})

    def test_wrong_issuer_index_rejected_and_stale_report_never_filled(self):
        wrong = [dict(self.reports[0], cik='0000000456')]
        with self.assertRaises(ValueError):
            self.feature(reports={CIK: wrong})
        self.assertEqual(self.feature(signal='2023-11-01', graph='2023-10-31')['status'], 'stale_report')


if __name__ == '__main__':
    unittest.main()
