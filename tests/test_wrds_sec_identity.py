import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from wrds_sec_identity_preflight import normalize, endpoint


def record(**changes):
    row=dict(gvkey='000001',lpermno='10000',lpermco='100',liid='01',linktype='LC',linkprim='P',
             hcik='123',cik='456',linkdt='2010-01-01',linkenddt='E',hchgdt='2010-01-01',
             hchgenddt='2011-12-31',hconm='HISTORICAL ISSUER',hcostat='I',hfyrc='12')
    row.update(changes);return row


class HistoricalSecIdentityTests(unittest.TestCase):
    def test_current_cik_never_fills_missing_historical_cik(self):
        value,reason=normalize(record(hcik=''))
        self.assertIsNone(value);self.assertEqual(reason,'missing_or_invalid_historical_cik')

    def test_disjoint_header_and_security_periods_are_not_joined(self):
        value,reason=normalize(record(linkenddt='2010-06-30',hchgdt='2011-01-01'))
        self.assertIsNone(value);self.assertEqual(reason,'nonoverlapping_link_and_company_history')

    def test_inclusive_one_day_intersection_and_historical_identity(self):
        value,reason=normalize(record(linkenddt='2010-06-30',hchgdt='2010-06-30'))
        self.assertIsNone(reason);self.assertEqual(value[6],'0000000123')
        self.assertEqual(value[7],'0000000456');self.assertEqual(value[8:10],('2010-06-30','2010-06-30'))

    def test_known_open_marker_does_not_make_blank_an_open_date(self):
        self.assertEqual(endpoint('E',False),'9999-12-31')
        self.assertIsNone(endpoint('',False))
        self.assertIsNone(endpoint('E',True))


if __name__=='__main__':unittest.main()
