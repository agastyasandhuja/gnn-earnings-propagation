import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from sec_filing_history import filing_rows, historical_archives, merge_filing_rows


class FilingHistoryTests(unittest.TestCase):
    def test_malformed_archive_container_is_explicitly_rejected(self):
        with self.assertRaises(ValueError):
            historical_archives('0000000123', {'cik': 123, 'filings': {'files': {'bad': 'shape'}}})

    def test_archive_cannot_switch_issuer_or_escape_source_path(self):
        doc = {'cik': 123, 'filings': {'files': [{'name': '../other.json', 'filingFrom': '2010-01-01', 'filingTo': '2011-01-01'}]}}
        with self.assertRaises(ValueError): historical_archives('0000000123', doc)

    def test_only_explicit_archives_overlapping_research_dates_are_requested(self):
        files = [{'name': 'CIK0000000123-submissions-001.json', 'filingFrom': '2008-01-01', 'filingTo': '2010-01-01'},
                 {'name': 'CIK0000000123-submissions-002.json', 'filingFrom': '1999-01-01', 'filingTo': '2000-01-01'}]
        out = historical_archives('0000000123', {'cik': 123, 'filings': {'files': files}})
        self.assertEqual([r['name'] for r in out], ['CIK0000000123-submissions-001.json'])

    def test_unknown_report_date_is_retained_for_stale_feature_masking(self):
        block = {'form': ['10-Q'], 'filingDate': ['2020-05-01'], 'reportDate': [''], 'accessionNumber': ['0000000123-20-000001']}
        self.assertEqual(filing_rows(block)[0]['report_date'], '')

    def test_inconsistent_arrays_or_same_accession_metadata_are_rejected(self):
        bad = {'form': ['10-Q'], 'filingDate': [], 'reportDate': ['2020-03-31'], 'accessionNumber': ['0000000123-20-000001']}
        with self.assertRaises(ValueError): filing_rows(bad)
        first = {'form': ['10-Q'], 'filingDate': ['2020-05-01'], 'reportDate': ['2020-03-31'], 'accessionNumber': ['0000000123-20-000001']}
        second = dict(first, filingDate=['2020-05-02'])
        with self.assertRaises(ValueError): merge_filing_rows([first, second])
