import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from sec_earnings_identity import continuous_identity, normalized_interval


def interval(start, end, cik='0000000123', gvkey='000123'):
    return (dt.date.fromisoformat(start).toordinal(), dt.date.fromisoformat(end).toordinal(), cik, gvkey)


class HistoricalIdentityTests(unittest.TestCase):
    def check(self, rows, cik=None):
        return continuous_identity(rows, '2023-03-02', '2023-02-28', '2023-03-31', cik)

    def test_inclusive_endpoints_and_touching_same_issuer_intervals(self):
        rows = [interval('2023-02-28', '2023-03-15'), interval('2023-03-16', '2023-03-31')]
        self.assertEqual(self.check(rows)[1], 'verified_continuous_identity')
        rows[1] = interval('2023-03-17', '2023-03-31')
        self.assertEqual(self.check(rows)[1], 'historical_identity_gap')

    def test_endpoint_identity_match_does_not_hide_interior_switch(self):
        rows = [interval('2023-02-28', '2023-03-05'),
                interval('2023-03-06', '2023-03-07', '0000000456'),
                interval('2023-03-08', '2023-03-31')]
        self.assertEqual(self.check(rows)[1], 'competing_or_changed_historical_identity')

    def test_conflicting_overlap_and_changed_legal_company_are_rejected(self):
        base = interval('2023-01-01', '2023-12-31')
        self.assertEqual(self.check([base, interval('2023-03-04', '2023-03-04', gvkey='000456')])[1],
                         'competing_or_changed_historical_identity')
        self.assertEqual(self.check([base, base])[1], 'verified_continuous_identity')

    def test_report_cannot_transfer_to_acquirer_or_predecessor(self):
        rows = [interval('2023-01-01', '2023-12-31')]
        self.assertEqual(self.check(rows, '0000000456')[1], 'reported_issuer_differs_from_security')
        self.assertEqual(self.check([])[1], 'missing_historical_identity')

    def test_current_cik_and_rejected_link_classes_cannot_fill_history(self):
        row = dict(link_type='LC', primary_flag='P', historical_cik='', current_cik='0000000123',
                   start_date='2023-01-01', end_date='2023-12-31', permno='12345', gvkey='000123')
        with self.assertRaises(ValueError):
            normalized_interval(row)
        self.assertIsNone(normalized_interval(dict(row, link_type='LS')))
        self.assertIsNone(normalized_interval(dict(row, primary_flag='J')))

    def test_future_filings_and_inverted_graph_dates_rejected(self):
        with self.assertRaises(ValueError):
            continuous_identity([], '2023-04-01', '2023-02-28', '2023-03-31')
        with self.assertRaises(ValueError):
            continuous_identity([], '2023-03-01', '2023-04-01', '2023-03-31')


if __name__ == '__main__':
    unittest.main()
