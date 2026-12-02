import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from acquire_sec_graph_earnings import checked_document


class SecConceptResponseTests(unittest.TestCase):
    def test_wrong_company_or_concept_cannot_be_retained_as_a_response(self):
        raw=json.dumps({'cik':123,'taxonomy':'us-gaap','tag':'EarningsPerShareDiluted','units':{'USD/shares':[]}}).encode()
        with self.assertRaises(ValueError):checked_document(raw,'0000000456','EarningsPerShareDiluted')
        with self.assertRaises(ValueError):checked_document(raw,'0000000123','EarningsPerShareBasicAndDiluted')

    def test_units_are_recorded_without_substituting_a_missing_usd_series(self):
        raw=json.dumps({'cik':123,'taxonomy':'us-gaap','tag':'EarningsPerShareDiluted','units':{'CAD/shares':[{'val':1}]}}).encode()
        self.assertEqual(checked_document(raw,'0000000123','EarningsPerShareDiluted'),{'CAD/shares':1})


if __name__=='__main__':unittest.main()
