"""Freeze causal, delayed customer-momentum targets without scoring their payoffs."""
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/wrds_customer_momentum_identity_v2'
DATA=ROOT/'data/acquired/wrds_customer_momentum_20261125'


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def prepare():
    import duckdb
    frozen=OUT/'formation_freeze.json'
    if frozen.exists():raise ValueError('Preserve first target freeze')
    protocol=json.loads((OUT/'protocol_freeze.json').read_text())
    for name,h in protocol['hashes'].items():
        if sha(ROOT/name)!=h:raise ValueError('Changed protocol input: '+name)
    acq=json.loads((DATA/'acquisition.json').read_text())
    price_source=ROOT/Path(acq['project_path']).relative_to(ROOT)
    if sha(price_source)!=acq['sha256']:raise ValueError('CRSP source hash mismatch')
    dbpath=OUT/'panel.duckdb';db=duckdb.connect(str(dbpath))
    try:
        db.execute("SET memory_limit='768MB'");db.execute('SET threads=2')
        db.execute('SET temp_directory=?',[str(OUT/'temporary')])
        db.execute("SET max_temp_directory_size='5GB'")
        tables={r[0] for r in db.execute('SHOW TABLES').fetchall()}
        if 'formation_targets' in tables:raise ValueError('Preserve existing formation table')
        if 'crsp_raw' not in tables:
            db.execute("CREATE TABLE crsp_raw AS SELECT * FROM read_csv(?,header=true,all_varchar=true,strict_mode=true,compression='gzip')",[str(price_source)])
        if 'company_history_raw' not in tables:
            db.execute("CREATE TABLE company_history_raw AS SELECT * FROM read_csv(?,header=true,all_varchar=true,strict_mode=true,compression='gzip')",[str(ROOT/'data/acquired/wrds_graph_20261125/company_history.csv.gz')])
        assert db.execute('SELECT count(*) FROM crsp_raw').fetchone()[0]==2133140
        assert db.execute('SELECT count(*) FROM company_history_raw').fetchone()[0]==4351347
        assert db.execute('SELECT count(*) FROM company_history_raw WHERE id<>company_id').fetchone()[0]==0
        db.execute('''CREATE TABLE monthly_returns_distinct AS SELECT DISTINCT
          try_cast(PERMNO AS BIGINT) AS permno,
          year(try_cast(MthCalDt AS DATE))*12+month(try_cast(MthCalDt AS DATE))-1 AS period,
          try_cast(MthRet AS DOUBLE) AS ret,MthRetFlg AS retflag,MthDelFlg AS delflag
          FROM crsp_raw''')
        db.execute('''CREATE TABLE monthly_returns AS SELECT *,count(*) OVER(PARTITION BY permno,period) AS variants
          FROM monthly_returns_distinct''')
        db.execute('''CREATE TABLE monthly_quotes_distinct AS SELECT DISTINCT
          try_cast(PERMNO AS BIGINT) AS permno,
          year(try_cast(MthCalDt AS DATE))*12+month(try_cast(MthCalDt AS DATE))-1 AS period,
          try_cast(MthPrc AS DOUBLE) AS price,MthPrcFlg AS priceflag,
          try_cast(MthPrcDt AS DATE) AS price_date,
          TradingStatusFlg AS trading_status,ConditionalType AS conditional_type
          FROM crsp_raw''')
        db.execute('''CREATE TABLE monthly_quotes AS SELECT *,count(*) OVER(PARTITION BY permno,period) AS variants
          FROM monthly_quotes_distinct''')
        db.execute('''CREATE TABLE market_returns AS SELECT
          year(try_cast(MthCalDt AS DATE))*12+month(try_cast(MthCalDt AS DATE))-1 AS period,
          min(try_cast(vwretd AS DOUBLE)) AS ret,count(DISTINCT vwretd) AS variants
          FROM crsp_raw GROUP BY 1''')
        assert db.execute('SELECT count(*) FROM market_returns WHERE variants<>1 OR NOT isfinite(ret)').fetchone()[0]==0
        db.execute('''CREATE TABLE calendar AS SELECT DISTINCT
          year(try_cast(MthCalDt AS DATE))*12+month(try_cast(MthCalDt AS DATE))-1 AS period,
          last_day(try_cast(MthCalDt AS DATE)) AS month_end,try_cast(MthPrcDt AS DATE) AS last_session
          FROM crsp_raw WHERE PERMNO='84398' ''')
        assert db.execute('SELECT count(*) FROM calendar').fetchone()[0]==276
        assert db.execute('SELECT count(DISTINCT period) FROM calendar').fetchone()[0]==276
        db.execute('''CREATE TABLE feature_distinct AS SELECT DISTINCT
          try_cast(PERMNO AS BIGINT) AS permno,try_cast(PERMCO AS BIGINT) AS permco,
          year(try_cast(MthCalDt AS DATE))*12+month(try_cast(MthCalDt AS DATE))-1 AS period,
          last_day(try_cast(MthCalDt AS DATE)) AS month_end,
          CASE WHEN regexp_full_match(trim(CUSIP),'[A-Za-z0-9]{8,9}') THEN upper(substr(trim(CUSIP),1,8)) ELSE NULL END AS cusip8,
          PrimaryExch AS exchange,ConditionalType AS conditional_type,TradingStatusFlg AS trading_status,
          USIncFlg AS us_inc,IssuerType AS issuer_type,SecurityType AS security_type,
          SecuritySubType AS subtype,ShareType AS share_type,try_cast(SICCD AS INTEGER) AS sic,
          MthCompFlg AS complete,try_cast(MthPrc AS DOUBLE) AS price,MthPrcFlg AS priceflag,
          try_cast(MthPrcDt AS DATE) AS price_date,try_cast(MthCap AS DOUBLE) AS cap,
          try_cast(MthRet AS DOUBLE) AS ret,MthRetFlg AS retflag,try_cast(MthVol AS DOUBLE) AS volume
          FROM crsp_raw
          WHERE try_cast(SecInfoStartDt AS DATE)<=try_cast(MthPrcDt AS DATE)
            AND try_cast(SecInfoEndDt AS DATE)>=try_cast(MthPrcDt AS DATE)''')
        db.execute('''CREATE TABLE feature_unique AS SELECT * EXCLUDE(variants) FROM
          (SELECT *,count(*) OVER(PARTITION BY permno,period) AS variants FROM feature_distinct)
          WHERE variants=1''')
        db.execute('''CREATE TABLE base_features AS SELECT f.*,cast(floor(sic/100) AS INTEGER) AS sector
          FROM feature_unique f JOIN calendar c USING(period)
          WHERE security_type='EQTY' AND subtype='COM' AND share_type='NS' AND issuer_type IN ('CORP','ACOR')
            AND us_inc='Y' AND exchange IN ('N','A','Q') AND conditional_type='RW' AND trading_status='A'
            AND complete='G' AND retflag='CR' AND isfinite(ret) AND ret>=-1
            AND priceflag='TR' AND isfinite(price) AND price>=5 AND isfinite(cap) AND cap>0
            AND isfinite(volume) AND volume>0 AND sic BETWEEN 100 AND 9999 AND f.price_date=c.last_session''')
        db.execute('''CREATE TABLE size_breakpoints AS SELECT period,quantile_cont(cap,.2) AS nyse_20
          FROM base_features WHERE exchange='N' GROUP BY period''')
        db.execute('''CREATE TABLE features AS SELECT f.*,avg(ret) OVER(PARTITION BY f.period,sector) AS industry_ret
          FROM base_features f JOIN size_breakpoints b USING(period) WHERE cap>=nyse_20''')
        print(json.dumps({'phase':'features_prepared','rows':db.execute('SELECT count(*) FROM features').fetchone()[0]}),flush=True)
        db.execute('''CREATE TABLE company_history_uncoalesced AS SELECT DISTINCT id AS company_id,
          try_cast(start_ AS DATE) AS start_date,try_cast(end_ AS DATE) AS end_date,
          upper(substr(trim(cusip),1,8)) AS cusip8
          FROM company_history_raw WHERE regexp_full_match(trim(cusip),'[A-Za-z0-9]{8,9}')
            AND try_cast(start_ AS DATE)<try_cast(end_ AS DATE)''')
        db.execute('''CREATE TABLE company_history AS WITH prior AS (
          SELECT *,max(end_date) OVER(PARTITION BY company_id,cusip8 ORDER BY start_date,end_date
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS previous_max_end
          FROM company_history_uncoalesced
        ), numbered AS (
          SELECT *,sum(CASE WHEN previous_max_end IS NULL OR start_date>previous_max_end THEN 1 ELSE 0 END)
            OVER(PARTITION BY company_id,cusip8 ORDER BY start_date,end_date) AS segment
          FROM prior
        ) SELECT company_id,cusip8,min(start_date) AS start_date,max(end_date) AS end_date
          FROM numbered GROUP BY company_id,cusip8,segment''')
        db.execute('''CREATE TABLE historical_cusip_matches AS SELECT DISTINCT f.period,f.month_end,f.permno,f.cap,f.cusip8,h.company_id
          FROM features f JOIN company_history h ON f.cusip8=h.cusip8
            AND h.start_date<f.month_end AND h.end_date>f.month_end''')
        db.execute('''CREATE TABLE ambiguous_company_cusips AS SELECT period,cusip8,count(DISTINCT company_id) AS companies
          FROM historical_cusip_matches GROUP BY period,cusip8 HAVING companies>1''')
        db.execute('''CREATE TABLE company_security_mapping AS SELECT * EXCLUDE(rank) FROM
          (SELECT m.*,row_number() OVER(PARTITION BY m.period,m.company_id ORDER BY m.cap DESC,m.permno) AS rank
           FROM historical_cusip_matches m ANTI JOIN ambiguous_company_cusips a USING(period,cusip8)) WHERE rank=1''')
        # Fixed local path is quoted as an SQL literal, never interpolated as executable vendor text.
        graph=str(ROOT/'output/wrds_full_company_graph/company_graph.duckdb').replace("'","''")
        db.execute("ATTACH '"+graph+"' AS graph (READ_ONLY)")
        db.execute('''CREATE TABLE active_supplier_links AS SELECT DISTINCT m.period AS graph_period,
          m.month_end AS graph_date,m.company_id AS supplier_id,m.permno AS supplier_permno,e.customer_id
          FROM company_security_mapping m JOIN graph.supply_intervals e ON m.company_id=e.supplier_id
             AND e.start_date<m.month_end AND e.end_date>m.month_end
          WHERE m.period+3 BETWEEN 2005*12 AND 2025*12+11''')
        print(json.dumps({'phase':'graph_links_resolved','rows':db.execute('SELECT count(*) FROM active_supplier_links').fetchone()[0]}),flush=True)
        db.execute('''CREATE TABLE signals AS SELECT a.graph_period+3 AS holding_period,
          a.graph_date,s.month_end AS signal_date,a.supplier_id,a.supplier_permno AS permno,
          s.sector,s.ret AS own_signal,avg(c.ret-c.industry_ret) AS customer_signal,
          count(*) AS known_customer_links,count(cm.permno) AS mapped_customers,count(c.ret) AS usable_customers
          FROM active_supplier_links a JOIN features s ON s.period=a.graph_period+1 AND s.permno=a.supplier_permno
          LEFT JOIN company_security_mapping cm ON cm.period=a.graph_period AND cm.company_id=a.customer_id
          LEFT JOIN features c ON c.period=a.graph_period+1 AND c.permno=cm.permno AND c.permno<>s.permno
          GROUP BY ALL HAVING count(c.ret)>0''')
        assert db.execute('''SELECT count(*) FROM (SELECT holding_period,permno,count(*) n FROM signals GROUP BY 1,2 HAVING n>1)''').fetchone()[0]==0
        db.execute('''CREATE TABLE cohort AS SELECT * FROM
          (SELECT *,count(*) OVER(PARTITION BY holding_period,sector) AS industry_n FROM signals)
          WHERE industry_n>=10''')
        db.execute('''CREATE TABLE formation_targets AS WITH ranked AS (
          SELECT *,count(*) OVER(PARTITION BY holding_period) AS cohort_n,
            row_number() OVER(PARTITION BY holding_period,sector ORDER BY customer_signal DESC,permno) AS customer_rank,
            row_number() OVER(PARTITION BY holding_period,sector ORDER BY own_signal DESC,permno) AS own_rank
          FROM cohort)
          SELECT r.*,h.month_end AS holding_month,e.last_session AS planned_trade_date,
            1.0/cohort_n AS equal_weight,
            CASE WHEN customer_rank<=floor(industry_n/5) THEN 1.0*industry_n/cohort_n/floor(industry_n/5) ELSE 0 END AS customer_weight,
            CASE WHEN own_rank<=floor(industry_n/5) THEN 1.0*industry_n/cohort_n/floor(industry_n/5) ELSE 0 END AS own_weight
          FROM ranked r JOIN calendar h ON h.period=r.holding_period
                        JOIN calendar e ON e.period=r.holding_period-1''')
        check=db.execute('''SELECT max(abs(total-1)),max(abs(own-1)),max(abs(ew-1)) FROM
          (SELECT holding_period,sum(customer_weight) total,sum(own_weight) own,sum(equal_weight) ew
           FROM formation_targets GROUP BY 1)''').fetchone()
        assert all(v is not None and v<1e-10 for v in check)
        assert db.execute('''SELECT count(*) FROM formation_targets
          WHERE NOT (graph_date<signal_date AND signal_date<planned_trade_date AND planned_trade_date<holding_month)''').fetchone()[0]==0
        db.execute('DETACH graph');db.execute('CHECKPOINT')
        target_path=OUT/'formation_targets.parquet'
        if target_path.exists():raise ValueError('Preserve existing target artifact')
        db.table('formation_targets').order('holding_period,permno').write_parquet(str(target_path),compression='zstd')
        counts={name:db.execute('SELECT count(*) FROM '+name).fetchone()[0] for name in (
          'crsp_raw','company_history_raw','monthly_returns_distinct','feature_distinct','feature_unique',
          'features','company_history','ambiguous_company_cusips','company_security_mapping',
          'active_supplier_links','signals','cohort','formation_targets')}
        coverage=db.execute('''SELECT holding_period,count(*) cohort,count(*) FILTER(WHERE customer_weight>0) selected,
          count(DISTINCT sector) industries,max(customer_weight) max_weight,
          sum(known_customer_links) known_links,sum(usable_customers) usable_links
          FROM formation_targets GROUP BY 1 ORDER BY 1''').fetchall()
    finally:db.close()
    record={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'protocol_freeze_sha256':sha(OUT/'protocol_freeze.json'),
            'code_sha256':sha(Path(__file__)),'database_sha256':sha(dbpath),
            'target_sha256':sha(target_path),'crsp_source_sha256':sha(price_source),
            'counts':counts,'monthly_coverage':[dict(zip(('holding_period','cohort','selected','industries','max_weight','known_links','usable_links'),r)) for r in coverage],
            'payoffs_scored':False,'working_trading_edge_verified':False,
            'source_deviation':'The 46-field request also emitted mandatory HdrCUSIP, giving 47 CSV columns. It is retained but not used for historical mapping.',
            'duplicate_handling':'Historical security information is matched to the recorded price date before feature deduplication. Outcomes and execution quotes are deduplicated independently on their actually used fields; contradictions remain explicit.',
            'pre_payoff_erratum':'Calendar month-end labels and same-company/same-CUSIP interval continuity corrected; original v1 database, code and targets preserved.'}
    frozen.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'counts':counts,'months':len(coverage),'coverage_first':coverage[:1],'coverage_last':coverage[-1:],'payoffs_scored':False},indent=2))


if __name__=='__main__':prepare()
