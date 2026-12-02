import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
from recover_sec_submissions_sources import retryable, select_issuers
from sec_filing_history_large import historical_archives

CIK='0000000123'


def root(size):
    return dict(cik=123,filings=dict(files=[dict(name=f'CIK{CIK}-submissions-{n:03}.json',
                filingFrom='2009-01-01',filingTo='2025-12-31') for n in range(1,size+1)]))


class MetadataSourceRecoveryTests(unittest.TestCase):
    def test_only_transport_size_and_server_errors_are_retryable(self):
        self.assertTrue(retryable(dict(status='source_error',error_type='ValueError',detail='Metadata exceeds response bound')))
        self.assertTrue(retryable(dict(status='source_error',error_type='URLError')))
        self.assertTrue(retryable(dict(status='source_error',http_status=503)))
        for record in (dict(status='source_absent',http_status=404),dict(status='source_error',http_status=403),
                       dict(status='source_error',http_status=429),dict(status='source_error',error_type='ValueError',detail='Unexpected metadata media type')):
            self.assertFalse(retryable(record))

    def test_source_selection_uses_unverified_failure_records_not_issuer_values(self):
        sources={f'CIK{CIK}.json':dict(status='source_error',error_type='TimeoutError')}
        issuers={CIK:dict(status='unverified_history',reason='missing_or_failed_root_history')}
        self.assertEqual(select_issuers(sources,issuers,lambda *_:None),[CIK])
        issuers[CIK]['status']='complete'
        self.assertEqual(select_issuers(sources,issuers,lambda *_:None),[])
        sources[f'CIK{CIK}.json']=dict(status='source_error',http_status=429)
        issuers[CIK]['status']='unverified_history'
        self.assertEqual(select_issuers(sources,issuers,lambda *_:None),[])

    def test_larger_catalog_remains_bounded_unique_and_same_issuer(self):
        self.assertEqual(len(historical_archives(CIK,root(25))),25)
        with self.assertRaises(ValueError):historical_archives(CIK,root(201))
        document=root(25);document['filings']['files'][1]=document['filings']['files'][0]
        with self.assertRaises(ValueError):historical_archives(CIK,document)
        document=root(25);document['filings']['files'][0]['name']='CIK0000000456-submissions-001.json'
        with self.assertRaises(ValueError):historical_archives(CIK,document)

    def test_catalog_capacity_selection_rejects_duplicate_catalogs(self):
        sources={f'CIK{CIK}.json':dict(status='acquired')}
        issuers={CIK:dict(status='unverified_history',reason='Excessive or duplicate overlapping archive list')}
        self.assertEqual(select_issuers(sources,issuers,lambda *_:root(25)),[CIK])
        document=root(25);document['filings']['files'][1]=document['filings']['files'][0]
        self.assertEqual(select_issuers(sources,issuers,lambda *_:document),[])


if __name__=='__main__':unittest.main()
