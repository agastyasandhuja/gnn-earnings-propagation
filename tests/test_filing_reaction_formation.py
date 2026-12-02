import sys
from pathlib import Path
import duckdb
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from form_filing_reaction_portfolios import matched_targets,own_filing_anchors,VALID_SQL


def test_caps_leave_cash_and_comparators_share_budget():
    rows=[dict(permno=i,sector=20,customer_signal=.1 if i==1 else -.1,own_signal=float(i)) for i in range(1,6)]
    target=matched_targets(rows)
    assert sum(r['customer_weight'] for r in target)==pytest.approx(.05)
    assert sum(r['equal_weight'] for r in target)==pytest.approx(.05)
    assert sum(r['own_price_weight'] for r in target)==pytest.approx(.05)
    assert [r['permno'] for r in target if r['customer_weight']]==[1]
    assert [r['permno'] for r in target if r['own_price_weight']]==[5]


def test_ties_zero_signals_and_small_sectors():
    rows=[dict(permno=i,sector=20,customer_signal=.1,own_signal=0.) for i in range(5,0,-1)]
    rows += [dict(permno=i+10,sector=30,customer_signal=10.,own_signal=10.) for i in range(4)]
    target=matched_targets(rows)
    assert len(target)==5 and all(r['cohort_n']==5 for r in target)
    assert [r['permno'] for r in target if r['customer_weight']]==[1]
    for r in rows:r['customer_signal']=0.
    target=matched_targets(rows)
    assert all(r['customer_weight']==r['own_price_weight']==r['equal_weight']==0 for r in target)


def test_own_news_includes_phase_boundary_censored_trade_dates():
    days=['2012-12-27','2012-12-28','2012-12-31','2013-01-02','2013-01-03']
    source=[dict(cik='0000001750',filingDate='2012-12-28',acceptanceDateTime='2012-12-28T22:00:00Z')]
    assert own_filing_anchors(source,days)=={(2,'0000001750')}


def test_signal_quality_rejects_gap_and_bad_missing_flags():
    with duckdb.connect() as db:
        db.execute('''CREATE TABLE d(variants INTEGER,price DOUBLE,priceflag VARCHAR,trading_status VARCHAR,
          conditional_type VARCHAR,previous_price DOUBLE,previous_priceflag VARCHAR,previous_date DATE,
          ret DOUBLE,missing_flag VARCHAR,duration_flag VARCHAR,delisting_flag VARCHAR)''')
        db.execute("CREATE TABLE p(date DATE);INSERT INTO p VALUES ('2020-01-02')")
        db.execute("INSERT INTO d VALUES (1,10,'TR','A','RW',9,'TR','2020-01-02',.1,'NA','D1','N')")
        assert db.execute('SELECT '+VALID_SQL+' FROM d,p').fetchone()[0]
        db.execute("UPDATE d SET previous_date='2019-12-31'")
        assert not db.execute('SELECT '+VALID_SQL+' FROM d,p').fetchone()[0]
        db.execute("UPDATE d SET previous_date='2020-01-02',missing_flag=NULL")
        assert not db.execute('SELECT '+VALID_SQL+' FROM d,p').fetchone()[0]
