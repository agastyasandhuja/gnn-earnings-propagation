"""Actual production SQL expressions must be permutation/thread invariant."""
import itertools
import math
import sys
import unittest
from pathlib import Path
import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from prepare_sec_earnings_graph_v3 import INDUSTRY_MEAN_SQL, CUSTOMER_EPS_MEAN_SQL, CUSTOMER_PRICE_MEAN_SQL


class OrderedGraphAverageTests(unittest.TestCase):
    def test_same_multiset_means_have_identical_doubles_across_orders_and_threads(self):
        values = [1., 1e-16, -1., .3]
        reference = None
        with duckdb.connect() as db:
            db.execute('CREATE TABLE inputs(growth DOUBLE,status VARCHAR,ret DOUBLE,industry_ret DOUBLE)').fetchall()
            for threads in (1, 4):
                db.execute('SET threads=' + str(threads)).fetchall()
                for order in itertools.permutations(values):
                    db.execute('DELETE FROM inputs').fetchall()
                    db.executemany('INSERT INTO inputs VALUES(?,?,?,?)', [(v, 'usable', v, .01) for v in order])
                    query = f'''SELECT {INDUSTRY_MEAN_SQL},{CUSTOMER_EPS_MEAN_SQL},{CUSTOMER_PRICE_MEAN_SQL}
                        FROM (SELECT rowid,ret,industry_ret FROM inputs) c CROSS JOIN (SELECT .17::DOUBLE AS industry_growth) i
                        JOIN inputs ce ON ce.rowid=c.rowid'''
                    actual = db.execute(query).fetchall()[0]
                    if reference is None:
                        reference = actual
                    self.assertEqual(tuple(v.hex() for v in actual), tuple(v.hex() for v in reference))
                    expected = (math.fsum(values)/4, math.fsum(v-.17 for v in values)/4, math.fsum(v-.01 for v in values)/4)
                    for observed, correct in zip(actual, expected):
                        self.assertAlmostEqual(observed, correct, delta=1e-15)


if __name__ == '__main__':
    unittest.main()
