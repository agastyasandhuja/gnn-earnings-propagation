import sys
import unittest
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from prepare_sec_earnings_graph import WEIGHTS, create_ranked_targets


class CommonCohortFormationTests(unittest.TestCase):
    def test_small_industry_excluded_and_every_book_has_same_industry_mass(self):
        with duckdb.connect(':memory:') as db:
            db.execute('''CREATE TABLE signals(holding_period BIGINT,permno BIGINT,sector INTEGER,
                customer_earnings_signal DOUBLE,own_earnings_signal DOUBLE,own_price_signal DOUBLE,
                customer_price_signal DOUBLE)''')
            rows = []
            for sector, size, offset in ((10,10,0),(20,15,100),(30,9,200)):
                for n in range(1,size+1):
                    rows.append((24228,offset+n,sector,1,-n,n,1))
            db.executemany('INSERT INTO signals VALUES (?,?,?,?,?,?,?)', rows)
            create_ranked_targets(db)
            self.assertEqual(db.execute('SELECT count(*) FROM ranked_targets').fetchone()[0], 25)
            self.assertEqual(db.execute('SELECT count(*) FROM ranked_targets WHERE sector=30').fetchone()[0], 0)
            for weight in WEIGHTS:
                sums = db.execute('SELECT sector,sum('+weight+') FROM ranked_targets GROUP BY 1 ORDER BY 1').fetchall()
                self.assertAlmostEqual(sums[0][1], .4)
                self.assertAlmostEqual(sums[1][1], .6)
            selected = db.execute('SELECT permno FROM ranked_targets WHERE customer_weight>0 ORDER BY permno').fetchall()
            self.assertEqual(selected, [(1,),(2,),(101,),(102,),(103,)])
            own = db.execute('SELECT permno FROM ranked_targets WHERE own_price_weight>0 ORDER BY permno').fetchall()
            self.assertEqual(own, [(9,),(10,),(113,),(114,),(115,)])
            bounds = db.execute('SELECT min(customer_weight),max(customer_weight) FROM ranked_targets WHERE customer_weight>0').fetchone()
            for bound in bounds:
                self.assertAlmostEqual(bound, .2)

    def test_nonmultiple_quintile_uses_floor_without_changing_industry_mass(self):
        with duckdb.connect(':memory:') as db:
            db.execute('''CREATE TABLE signals AS SELECT 24228 AS holding_period,i::BIGINT AS permno,10 AS sector,
                i::DOUBLE AS customer_earnings_signal,i::DOUBLE AS own_earnings_signal,
                i::DOUBLE AS own_price_signal,i::DOUBLE AS customer_price_signal FROM range(1,15) t(i)''')
            create_ranked_targets(db)
            self.assertEqual(db.execute('SELECT count(*) FROM ranked_targets WHERE customer_weight>0').fetchone()[0], 2)
            self.assertAlmostEqual(db.execute('SELECT sum(customer_weight) FROM ranked_targets').fetchone()[0], 1)


if __name__ == '__main__':
    unittest.main()
