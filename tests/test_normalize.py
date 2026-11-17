import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from normalize_raw import normalize_revere, normalize_crsp, normalize_fundq

class NormalizationTests(unittest.TestCase):
    def test_alias_direction_and_provenance(self):
        base={'start_':'2020-01-01','end_':'','source_name':'NVIDIA Corp.',
              'source_ticker':'NVDA','target_name':'Taiwan Semiconductor Manufacturing Co., Ltd.',
              'target_ticker':'2330','revenue_percent':''}
        a={**base,'rel_type':'SUPPLIER'}
        b={**base,'rel_type':'CUSTOMER'}
        rows,counts=normalize_revere([a,b],{'NVDA','TSM'})
        self.assertEqual([(x['supplier'],x['customer']) for x in rows],[('TSM','NVDA'),('NVDA','TSM')])
        self.assertEqual(rows[0]['raw_target_ticker'],'2330')
        self.assertEqual(rows[0]['available_date'],'')
        self.assertEqual(counts['in_universe_directed_rows'],2)

    def test_rdq_deduplicates_without_inventing_timing(self):
        mapping=[{'gvkey':'000123','ticker':'A'}]
        rows,counts=normalize_fundq([{'gvkey':'123','rdq':'2024-01-02'}, {'gvkey':'123','rdq':'2024-01-02'}],mapping)
        self.assertEqual(rows,[{'ticker':'A','date':'2024-01-02','time':'RDQ'}])
        self.assertEqual(counts['duplicate_ticker_date'],1)

    def test_missing_market_session_is_rejected(self):
        mapping=[{'permno':'123','ticker':'A','namedt':'','nameenddt':''}]
        with self.assertRaisesRegex(ValueError,'SPY return missing'):
            normalize_crsp([{'date':'2025-01-02','permno':'123','ret':'0.1'}],mapping)

    def test_permno_mapping_and_compounding(self):
        mappings=[{'permno':'123','ticker':'A','namedt':'2000-01-01','nameenddt':'2024-12-31'}]
        rows,counts=normalize_crsp([{'date':'2025-01-02','permno':'123','ret':'0.1'},
             {'date':'2025-01-03','permno':'123','ret':'0.2'},
             {'date':'2025-01-02','permno':'84398','ret':'0'},
             {'date':'2025-01-03','permno':'84398','ret':'0'}],mappings)
        self.assertAlmostEqual(next(r['adj_close'] for r in rows if r['ticker']=='A' and r['date']=='2025-01-03'),1.32)
        self.assertEqual(counts['mapped_returns'],4)

if __name__ == '__main__': unittest.main()
