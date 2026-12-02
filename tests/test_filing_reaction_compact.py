import sys
from pathlib import Path
import duckdb
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from compact_filing_reaction_daily import DISTINCT_SQL


def test_effective_history_duplicates_and_used_field_conflicts_survive():
    with duckdb.connect() as db:
        db.execute('''CREATE TABLE selected_rows(permno BIGINT,date DATE,info_start DATE,info_end DATE,
            permco BIGINT,cusip VARCHAR,price DOUBLE,priceflag VARCHAR,trading_status VARCHAR,conditional_type VARCHAR,
            previous_price DOUBLE,previous_priceflag VARCHAR,previous_date DATE,ret DOUBLE,missing_flag VARCHAR,
            duration_flag VARCHAR,delisting_flag VARCHAR)''')
        base=[10001,'2020-01-03','2019-01-01','2021-01-01',10,'12345678',10.,'TR','A','RW',9.,'TR','2020-01-02',.1,'NA','D1','N']
        rows=[base,base[:],base[:],base[:]]
        rows[2][2]='2021-01-01';rows[2][13]=.5
        rows[3][13]=None
        db.executemany('INSERT INTO selected_rows VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',rows)
        values=db.execute(DISTINCT_SQL).fetchall()
        assert len(values)==2
        assert {r[11] for r in values}=={.1,None}
