import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import assemble_sec_reported_earnings as assembly
from sec_reported_earnings import TAGS


class AssemblySourceTests(unittest.TestCase):
    def test_network_failure_is_not_an_absent_or_zero_earnings_value(self):
        cik = '0000000123'
        records = {(cik, tag): {'status': 'source_error'} for tag in TAGS}
        documents, state = assembly.concept_documents(cik, records, Path('/unused'))
        self.assertIsNone(documents)
        self.assertEqual(state, 'unverified_concept_source')

    def test_explicit_missing_concepts_are_resolved_not_synthetic_zeros(self):
        cik = '0000000123'
        records = {(cik, tag): {'status': 'concept_absent', 'http_status': 404} for tag in TAGS}
        documents, state = assembly.concept_documents(cik, records, Path('/unused'))
        self.assertEqual(documents, dict.fromkeys(TAGS))
        self.assertEqual(state, 'resolved')
        records[(cik, TAGS[0])]['http_status'] = 503
        with self.assertRaises(ValueError):
            assembly.concept_documents(cik, records, Path('/unused'))

    def test_truncated_and_duplicate_terminal_journals_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'source.jsonl'
            path.write_text('{"cik":"123"}')
            with self.assertRaises(ValueError):
                assembly.journal(path, lambda r: r['cik'])
            path.write_text('{"cik":"123"}\n' * 2)
            with self.assertRaises(ValueError):
                assembly.journal(path, lambda r: r['cik'])

    def test_history_is_rebuilt_from_originals_not_trusted_extracted_output(self):
        cik = '0000000123'
        block = dict(accessionNumber=['0000000123-23-000001'], filingDate=['2023-05-01'],
                     reportDate=['2023-03-31'], form=['10-Q'])
        root = dict(cik=123, filings=dict(recent=block, files=[]))
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp); raw = directory / 'raw'; raw.mkdir()
            source = raw / f'CIK{cik}.json'; source.write_text(json.dumps(root))
            sources = {source.name: dict(status='acquired', path=str(source.relative_to(directory)),
                        sha256=hashlib.sha256(source.read_bytes()).hexdigest())}
            target = directory / f'CIK{cik}_filings.json'
            target.write_text(json.dumps(dict(cik=cik, filings=[], root_source=source.name, required_archives=[])))
            issuer = dict(status='complete', path=str(target.relative_to(directory)),
                          sha256=hashlib.sha256(target.read_bytes()).hexdigest())
            with patch.object(assembly, 'ROOT', directory), patch.object(assembly, 'HISTORY', directory):
                with self.assertRaisesRegex(ValueError, 'differs from original'):
                    assembly.reconstructed_history(cik, issuer, sources)
                self.assertIsNone(assembly.reconstructed_history(cik, {'status': 'unverified_history'}, {}))


if __name__ == '__main__':
    unittest.main()
