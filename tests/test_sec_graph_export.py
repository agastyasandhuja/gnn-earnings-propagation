"""Regression for actual DuckDB2 cursor/export interaction, not trading logic."""
import sys
import tempfile
import unittest
from pathlib import Path
import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from prepare_sec_earnings_graph_v2 import export_targets


class GraphExportTests(unittest.TestCase):
    def test_pending_scalar_is_drained_and_exact_sorted_targets_are_exported(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / 'targets.parquet'
            with duckdb.connect() as db:
                db.execute('CREATE TABLE formation_targets(holding_period INTEGER,permno INTEGER,customer_weight DOUBLE)').fetchall()
                db.executemany('INSERT INTO formation_targets VALUES(?,?,?)', [(24121, 3, .5), (24120, 2, 1.), (24121, 1, .5)])
                expected = db.execute('SELECT * FROM formation_targets ORDER BY holding_period,permno').fetchall()
                # This real production-shaped fetchone leaves an active result
                # in DuckDB2 and previously blocked relation.write_parquet.
                self.assertEqual(db.execute('SELECT count(*) FROM formation_targets').fetchone()[0], 3)
                export_targets(db, target)
                self.assertEqual(db.execute('SELECT * FROM read_parquet(?) ORDER BY holding_period,permno', [str(target)]).fetchall(), expected)
                self.assertEqual(db.execute('SELECT * FROM formation_targets ORDER BY holding_period,permno').fetchall(), expected)


if __name__ == '__main__':
    unittest.main()
