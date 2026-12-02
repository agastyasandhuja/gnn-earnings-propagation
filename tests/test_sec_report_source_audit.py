import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
from audit_sec_reported_earnings import rebuild_filings

CIK='0000000123'
ROOT='CIK'+CIK+'.json'
ARCHIVE='CIK'+CIK+'-submissions-001.json'


def block(end='2023-03-31'):
    return dict(accessionNumber=['0000000123-23-000001'],filingDate=['2023-05-01'],
                reportDate=[end],form=['10-Q'])


def sources():
    return {ROOT:dict(cik=123,filings=dict(recent=block(),files=[
        dict(name=ARCHIVE,filingFrom='2020-01-01',filingTo='2022-12-31')])),
        ARCHIVE:dict(accessionNumber=[],filingDate=[],reportDate=[],form=[])}


class IndependentMetadataAuditTests(unittest.TestCase):
    def test_all_intended_reports_include_unknown_dates_and_exact_archive_plan(self):
        metadata=sources();metadata[ROOT]['filings']['recent']=block('')
        needed=set();rows=rebuild_filings(CIK,metadata,needed)
        self.assertEqual(rows[0]['report_date'],'')
        self.assertEqual(needed,{ROOT,ARCHIVE})
        metadata[ROOT]['filings']['files'].append(dict(name='CIK'+CIK+'-submissions-002.json',
                                                    filingFrom='2000-01-01',filingTo='2008-12-31'))
        self.assertEqual(rebuild_filings(CIK,metadata,set()),rows)

    def test_conflicting_accession_and_incomplete_arrays_remain_unverified(self):
        metadata=sources();metadata[ARCHIVE]=block('2023-04-01')
        self.assertIsNone(rebuild_filings(CIK,metadata,set()))
        metadata=sources();metadata[ROOT]['filings']['recent']['reportDate']=[]
        self.assertIsNone(rebuild_filings(CIK,metadata,set()))

    def test_missing_required_source_and_cross_issuer_archive_cannot_fill_history(self):
        metadata=sources();metadata[ARCHIVE]=None
        needed=set()
        self.assertIsNone(rebuild_filings(CIK,metadata,needed))
        self.assertEqual(needed,{ROOT,ARCHIVE})
        metadata=sources();metadata[ROOT]['filings']['files'][0]['name']='CIK0000000456-submissions-001.json'
        self.assertIsNone(rebuild_filings(CIK,metadata,set()))

    def test_missing_recent_container_does_not_invent_archive_requests(self):
        metadata=sources();metadata[ROOT]['filings'].pop('recent')
        needed=set()
        self.assertIsNone(rebuild_filings(CIK,metadata,needed))
        self.assertEqual(needed,{ROOT})


if __name__=='__main__':
    unittest.main()
