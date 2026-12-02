import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
from merge_sec_submissions_recovery import SourceIntegrityError, filing_snapshot, overlay_by_cik
import audit_sec_reported_earnings_v3 as reference
from audit_sec_resolved_metadata import expected_selection
from recover_sec_submissions_sources import select_issuers

CIK='0000000123';NAME='CIK'+CIK+'.json'


def fixtures():
    empty=dict(accessionNumber=[],filingDate=[],reportDate=[],form=[])
    recent=dict(accessionNumber=['0000000123-23-000001'],filingDate=['2023-05-01'],reportDate=['2023-03-31'],form=['10-Q'])
    archives=[dict(name=f'CIK{CIK}-submissions-{n:03}.json',filingFrom='2009-01-01',filingTo='2025-12-31') for n in range(1,26)]
    metadata={NAME:dict(cik=123,filings=dict(recent=recent,files=archives))}
    metadata.update({a['name']:empty for a in archives})
    sources={name:dict(status='acquired') for name in metadata}
    return metadata,sources,archives


class CanonicalMetadataMergeTests(unittest.TestCase):
    def test_independent_recovery_selection_matches_source_capacity_policy(self):
        metadata,_,_=fixtures();sources={NAME:dict(status='acquired')}
        issuers={CIK:dict(status='unverified_history',reason='Excessive or duplicate overlapping archive list')}
        load=lambda *_:metadata[NAME]
        self.assertEqual(expected_selection(sources,issuers,load),{CIK})
        self.assertEqual(set(select_issuers(sources,issuers,load)),{CIK})
        sources[NAME]=dict(status='source_error',error_type='URLError',http_status=429)
        self.assertEqual(expected_selection(sources,issuers,load),set())
        self.assertEqual(select_issuers(sources,issuers,load),[])

    def test_recovery_overlay_keeps_unselected_issuers_and_original_records_unchanged(self):
        other='CIK0000000456.json'
        original={NAME:dict(status='source_error'),other:dict(status='acquired')}
        recovered={NAME:dict(status='acquired')}
        merged=overlay_by_cik(original,recovered,{CIK},True)
        self.assertEqual(set(merged),{NAME,other})
        self.assertEqual(merged[NAME][0],'recovery')
        self.assertEqual(merged[other][0],'original')
        self.assertEqual(original[NAME]['status'],'source_error')
        with self.assertRaises(SourceIntegrityError):overlay_by_cik(original,{other:{}},{CIK},True)

    def test_expanded_archive_history_matches_independent_reconstruction_without_old_fallback(self):
        metadata,sources,archives=fixtures();needed=set()
        merged=filing_snapshot(CIK,sources,metadata.get,needed)
        expected=reference.rebuild_filings(CIK,metadata,set())
        self.assertEqual(merged,expected)
        self.assertEqual(len(merged),1)
        self.assertEqual(needed,set(metadata))
        missing=archives[0]['name'];sources.pop(missing);metadata.pop(missing)
        self.assertIsNone(filing_snapshot(CIK,sources,metadata.get,set()))
        self.assertIsNone(reference.rebuild_filings(CIK,metadata,set()))

    def test_integrity_failure_cannot_be_reclassified_as_missing_history(self):
        metadata,sources,archives=fixtures()
        def load(name):
            if name==archives[0]['name']:raise SourceIntegrityError('changed bytes')
            return metadata[name]
        with self.assertRaises(SourceIntegrityError):filing_snapshot(CIK,sources,load,set())

    def test_independent_raw_reader_loads_large_root_only_on_access(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);history=root / 'metadata';raw=history / 'raw';raw.mkdir(parents=True)
            path=raw / NAME
            path.write_text(json.dumps(dict(cik=123,filings=dict(recent={},files=[]),padding='x'*(4*1024**2))))
            record=dict(status='acquired',path=str(path.relative_to(root)),bytes=path.stat().st_size,
                        sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            with patch.object(reference,'ROOT',root),patch.object(reference,'HISTORY',history),patch.object(reference,'payload',wraps=reference.payload) as reader:
                lazy=reference.MetadataSources({NAME:record})
                self.assertEqual(reader.call_count,0)
                self.assertEqual(lazy.get(NAME)['cik'],123)
                self.assertEqual(reader.call_count,1)
                self.assertGreater(path.stat().st_size,4*1024**2)


if __name__=='__main__':unittest.main()
