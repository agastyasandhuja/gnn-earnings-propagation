import gzip
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from build_wrds_company_graph import transform, validate_source
try:
    import duckdb
except ImportError:
    duckdb=None


@unittest.skipUnless(duckdb,'Run with the project .venv for DuckDB graph tests')
class CompanyGraphTests(unittest.TestCase):
    def setUp(self):
        self.db=duckdb.connect(':memory:')
        self.db.execute('''CREATE TABLE raw_relationships(
          id VARCHAR,rel_type VARCHAR,source_company_id VARCHAR,target_company_id VARCHAR,
          start_ VARCHAR,end_ VARCHAR,revenue_percent VARCHAR,percent_estimated VARCHAR,
          source_name VARCHAR,target_name VARCHAR,source_ticker VARCHAR,target_ticker VARCHAR,
          source_cusip VARCHAR,target_cusip VARCHAR,source_isin VARCHAR,target_isin VARCHAR)''')

    def tearDown(self): self.db.close()

    def add(self,claim,relation,source,target,start='2020-01-01',end='4000-01-01'):
        self.db.execute('INSERT INTO raw_relationships VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
          [claim,relation,source,target,start,end,None,'Y','Name '+source,'Name '+target,
           'SAME','SAME',None,None,None,None])

    def test_reciprocal_and_exact_duplicates_do_not_add_supply_edges(self):
        self.add('c','CUSTOMER','1','2');self.add('c','CUSTOMER','1','2')
        self.add('s','SUPPLIER','2','1');self.add('p','PARTNER-MANUFAC','2','1')
        transform(self.db)
        self.assertEqual(self.db.execute('SELECT supplier_id,customer_id,supporting_claim_versions,supporting_source_rows FROM supply_intervals').fetchall(),[('1','2',2,3)])
        self.assertEqual(self.db.execute('SELECT count(*) FROM nodes').fetchone()[0],2)
        self.assertEqual(self.db.execute('SELECT count(*) FROM typed_relationships').fetchone()[0],3)

    def test_empty_year_and_boundary_versions_are_not_active_edges(self):
        self.add('zero','CUSTOMER','1','2','2020-12-31','2020-12-31')
        self.add('boundary','CUSTOMER','2','3','2020-12-31','4000-01-01')
        transform(self.db)
        counts=dict(self.db.execute('SELECT * FROM year_end_interior_snapshot_counts').fetchall())
        self.assertEqual(counts[2019],0);self.assertEqual(counts[2020],0);self.assertEqual(counts[2021],1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM supply_intervals').fetchone()[0],2)

    def test_invalid_intervals_and_self_links_are_retained_in_quarantine(self):
        self.add('bad','SUPPLIER','1','2','2021-01-01','2020-01-01')
        self.add('self','CUSTOMER','1','1');self.add('unknown','CUSTOMER','2','3','bad','4000-01-01')
        transform(self.db)
        self.assertEqual(self.db.execute('SELECT count(*) FROM typed_relationships').fetchone()[0],0)
        self.assertEqual(set(r[0] for r in self.db.execute('SELECT reason FROM rejected_claim_versions').fetchall()),{'reversed_interval','self_relationship','missing_or_invalid_date'})

    def test_legacy_ticker_only_schema_cannot_be_misread_as_company_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'legacy.csv.gz'
            with gzip.open(p,'wt') as stream:stream.write('source_ticker,target_ticker\nNVDA,AMD\n')
            with self.assertRaises(ValueError):validate_source(p)


if __name__=='__main__':unittest.main()
