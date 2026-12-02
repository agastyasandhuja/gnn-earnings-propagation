import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
from sec_earnings_reference import compare_report_rows, reference_reports
from test_sec_reported_earnings import A, B, CALENDAR, CIK, TAGS, build_reports, doc, fact, filing, pair


class IndependentReportReconstructionTests(unittest.TestCase):
    def check(self,documents,filings):
        expected=reference_reports(CIK,documents,filings,CALENDAR)
        actual=build_reports(CIK,documents,filings,CALENDAR)
        compare_report_rows(expected,actual)
        return expected,actual

    def test_independent_sql_pairs_and_availability_agree_on_source_evidence(self):
        expected,actual=self.check({TAGS[0]:doc(pair()),TAGS[1]:None},[filing()])
        self.assertTrue(expected[0]['usable'])
        self.assertAlmostEqual(expected[0]['growth'],1/3)
        self.assertEqual(expected[0]['available_date'],'2023-05-03')
        corrupted=[dict(actual[0],current_eps='999')]
        with self.assertRaisesRegex(ValueError,'original EPS value'):
            compare_report_rows(expected,corrupted)

    def test_cross_filing_pair_conflict_and_zero_denominator_remain_unsupported(self):
        cases=[
            {TAGS[0]:doc([fact(2),fact(1,'2022-01-01','2022-03-31',B,'2023-08-01')]),TAGS[1]:None},
            {TAGS[0]:doc(pair()+[fact(3)]),TAGS[1]:doc(pair(),TAGS[1])},
            {TAGS[0]:doc(pair(0,0)),TAGS[1]:doc(pair(),TAGS[1])},
        ]
        for documents in cases:
            with self.subTest(documents=documents):
                expected,_=self.check(documents,[filing()])
                self.assertFalse(expected[0]['usable'])

    def test_later_repair_and_new_missing_intended_report_cannot_erase_originals(self):
        documents={TAGS[0]:doc(pair()+[dict(row,accn=B,filed='2023-08-01') for row in pair(4,1)]),TAGS[1]:None}
        expected,_=self.check(documents,[filing(),filing(B,'2023-08-01','2023-03-31'),
                                        filing('0000000123-23-000003','2023-08-01','2023-06-30')])
        self.assertEqual(len(expected),2)
        self.assertEqual(expected[0]['accessions'],[A])
        self.assertAlmostEqual(expected[0]['growth'],1/3)
        self.assertFalse(expected[1]['usable'])


if __name__=='__main__':
    unittest.main()
