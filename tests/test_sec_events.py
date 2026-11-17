import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from fetch_sec_events import select_events

class SECProxyTests(unittest.TestCase):
    def test_fiscal_matching_first_filing_and_post_filing_exclusion(self):
        q={'form':'10-Q','reportDate':'2022-03-31','filingDate':'2022-05-10','accessionNumber':'q','items':''}
        def e(date,items='2.02'):
            return {'form':'8-K','reportDate':date,'filingDate':date,'accessionNumber':date,'items':items}
        records=[q,e('2022-04-20'),e('2022-04-25'),e('2022-05-11')]
        result=select_events(records,'X','0000000001')
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['date'],'2022-04-20')
        self.assertEqual(result[0]['matching_status'],'candidate_2.02_filing_date_not_verified_release')

if __name__=='__main__': unittest.main()
