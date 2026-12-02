import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
import assemble_sec_reported_earnings_v2 as assembly

CIK='0000000123'


class SourceSchemaQuarantineTests(unittest.TestCase):
    def run_source(self,units,wrong_cik=False):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);directory=root / 'sources';(directory / 'concepts').mkdir(parents=True)
            document=dict(cik=456 if wrong_cik else 123,tag=assembly.TAGS[0],taxonomy='us-gaap',units=units)
            path=directory / 'concepts' / f'CIK{CIK}_{assembly.TAGS[0]}.json'
            path.write_text(json.dumps(document));before=path.read_bytes()
            records={(CIK,assembly.TAGS[0]):dict(status='acquired',path=str(path.relative_to(root)),
                        sha256=hashlib.sha256(before).hexdigest()),
                     (CIK,assembly.TAGS[1]):dict(status='concept_absent',http_status=404)}
            with patch.object(assembly,'ROOT',root):
                result=assembly.concept_documents(CIK,records,directory)
            self.assertEqual(path.read_bytes(),before)
            return result

    def test_empty_object_is_unverified_not_an_empty_eps_list_or_zero(self):
        documents,status=self.run_source({'USD/shares':{}})
        self.assertIsNone(documents)
        self.assertEqual(status,'unverified_concept_schema')
        documents,status=self.run_source({'USD/shares':[]})
        self.assertEqual(status,'resolved')
        self.assertEqual(documents[assembly.TAGS[0]]['units']['USD/shares'],[])

    def test_non_list_other_unit_is_retained_as_source_schema_exception(self):
        documents,status=self.run_source({'USD/shares':[],'pure':{}})
        self.assertIsNone(documents)
        self.assertEqual(status,'unverified_concept_schema')

    def test_wrong_issuer_is_fatal_before_schema_quarantine(self):
        with self.assertRaisesRegex(ValueError,'identity mismatch'):
            self.run_source({'USD/shares':{}},wrong_cik=True)


if __name__=='__main__':unittest.main()
