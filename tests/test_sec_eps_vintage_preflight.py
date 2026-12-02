import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from sec_eps_vintage_preflight import inspect_facts


def document(rows):
    return {'taxonomy': 'us-gaap', 'tag': 'EarningsPerShareDiluted', 'units': {'USD/shares': rows}}


def fact(value, filed='2023-05-01', accession='original', start='2023-01-01', end='2023-03-31'):
    return {'start': start, 'end': end, 'filed': filed, 'accn': accession, 'val': value, 'form': '10-Q'}


class SecVintageSourceTests(unittest.TestCase):
    def test_later_split_or_restatement_cannot_replace_earliest_value(self):
        result = inspect_facts(document([fact(.5, '2024-05-01', 'later'), fact(1.)]))
        self.assertEqual(result['earliest_period_rows'][0]['first_eps'], 1.)
        self.assertEqual(result['earliest_period_rows'][0]['first_accessions'], ['original'])
        self.assertEqual(result['periods_with_later_different_values'], 1)

    def test_conflicting_earliest_values_are_quarantined(self):
        result = inspect_facts(document([fact(1.), fact(2., accession='conflict')]))
        self.assertEqual(result['unambiguous_earliest_periods'], 0)
        self.assertEqual(len(result['ambiguous_earliest_periods']), 1)

    def test_annual_eps_is_not_converted_to_a_fourth_quarter(self):
        annual = fact(4., start='2022-01-01', end='2022-12-31')
        result = inspect_facts(document([annual, fact(1.)]))
        self.assertEqual(result['distinct_direct_quarter_periods'], 1)

    def test_late_comparative_keeps_its_real_filing_date(self):
        result = inspect_facts(document([fact(1., '2024-05-01', 'late_comparative')]))
        row = result['earliest_period_rows'][0]
        self.assertEqual(row['first_filed'], '2024-05-01')
        self.assertGreater(row['days_after_period_end'], 120)


if __name__ == '__main__': unittest.main()
