"""Separate SQL replay of every compact key and original daily source field."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import duckdb

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/filing_customer_reaction_v1'
CONTROL=ROOT/'data/acquired/filing_customer_reaction_20261127'
SOURCE=ROOT/'data/acquired/wrds_customer_first_close_20261126/daily_ciz.csv.gz'


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def differences(db,left,right):
    count=db.execute('SELECT count(*) FROM (('+left+' EXCEPT ALL '+right+') UNION ALL ('+right+' EXCEPT ALL '+left+'))').fetchone()[0]
    if count:raise ValueError('Independent source-key/field reconstruction differs')


def main():
    manifest=json.loads((OUT/'daily_inputs_manifest.json').read_text())
    freeze=json.loads((CONTROL/'daily_input_implementation_freeze.json').read_text())
    for name,value in freeze['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Changed frozen input')
    if sha(OUT/'daily_inputs.duckdb')!=manifest['database_sha256'] or sha(SOURCE)!=manifest['raw_source_sha256']:raise ValueError('Changed source/compact payload')
    if not json.loads((OUT/'independent_source_preparation_audit.json').read_text())['passed']:raise ValueError('Source-stage verification missing')
    temp=OUT/'daily_audit_partitioned_temp';temp.mkdir(exist_ok=False)
    work=OUT/'audit_daily_work.duckdb'
    if work.exists():raise ValueError('Preserve existing audit working database')
    with duckdb.connect(str(work)) as db:
        db.execute("SET memory_limit='1GB'").fetchall();db.execute('SET threads=1').fetchall()
        db.execute('SET preserve_insertion_order=false').fetchall()
        db.execute("SET temp_directory='"+str(temp)+"'").fetchall();db.execute("SET max_temp_directory_size='3GB'").fetchall()
        for alias,name in [('compact','daily_inputs.duckdb'),('original','source_only.duckdb')]:
            db.execute("ATTACH '"+str(OUT/name)+"' AS "+alias+' (READ_ONLY)').fetchall()
        db.execute("CREATE TEMP TABLE sessions AS SELECT * FROM read_csv(?,header=true,columns={session_index:'BIGINT',date:'DATE'})",[str(OUT/'calendar.csv')]).fetchall()
        db.execute("CREATE TEMP TABLE news AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',columns={signal_index:'BIGINT',graph_period:'BIGINT',supplier_permno:'BIGINT'})",[str(OUT/'news_supplier_pairs.jsonl.gz')]).fetchall()
        db.execute('''CREATE TEMP TABLE rebuilt_keys AS
            SELECT DISTINCT permno,date FROM (
            SELECT e.permno,c.date FROM original.eligible_stocks e JOIN
                (SELECT signal_index,graph_period FROM news GROUP BY ALL) a ON a.graph_period=e.period
                JOIN sessions c ON c.session_index IN (a.signal_index,a.signal_index-1,a.signal_index-2)
            UNION ALL
            SELECT n.supplier_permno,c.date FROM news n JOIN sessions c ON
                c.session_index>n.signal_index AND c.session_index<=n.signal_index+6
            UNION ALL SELECT 84398,date FROM sessions WHERE date>=DATE '2009-12-01' AND date<DATE '2026-01-01')''').fetchall()
        differences(db,'SELECT * FROM rebuilt_keys','SELECT * FROM compact.needed_stock_days')
        print(json.dumps(dict(stage='all_required_keys_rebuilt',count=db.execute('SELECT count(*) FROM rebuilt_keys').fetchone()[0])),flush=True)
        db.execute('''CREATE TEMP TABLE original_selected AS SELECT
            CAST(raw.PERMNO AS BIGINT) AS permno,CAST(raw.DlyCalDt AS DATE) AS date,
            try_cast(raw.PERMCO AS BIGINT) AS permco,raw.CUSIP AS cusip,try_cast(raw.DlyPrc AS DOUBLE) AS price,
            raw.DlyPrcFlg AS priceflag,raw.TradingStatusFlg AS trading_status,raw.ConditionalType AS conditional_type,
            try_cast(raw.DlyPrevPrc AS DOUBLE) AS previous_price,raw.DlyPrevPrcFlg AS previous_priceflag,
            try_cast(raw.DlyPrevDt AS DATE) AS previous_date,try_cast(raw.DlyRet AS DOUBLE) AS ret,
            raw.DlyRetMissFlg AS missing_flag,raw.DlyRetDurFlg AS duration_flag,raw.DlyDelFlg AS delisting_flag,
            try_cast(raw.vwretd AS DOUBLE) AS market_return,
            try_cast(raw.SecInfoStartDt AS DATE)<=CAST(raw.DlyCalDt AS DATE)
                AND CAST(raw.DlyCalDt AS DATE)<=try_cast(raw.SecInfoEndDt AS DATE) AS effective
            FROM rebuilt_keys k JOIN read_csv(?,all_varchar=true,header=true,strict_mode=true,compression='gzip') raw
                ON k.permno=try_cast(raw.PERMNO AS BIGINT) AND k.date=try_cast(raw.DlyCalDt AS DATE)''',[str(SOURCE)]).fetchall()
        selected_count=db.execute('SELECT count(*) FROM original_selected').fetchone()[0]
        db.execute('''CREATE TABLE expected_daily AS SELECT *,count(*) OVER(PARTITION BY permno,date) AS variants
            FROM (SELECT * EXCLUDE(market_return,effective) FROM original_selected WHERE effective GROUP BY ALL)''').fetchall()
        db.execute('''CREATE TABLE expected_market AS SELECT *,count(*) OVER(PARTITION BY date) AS variants
            FROM (SELECT date,market_return FROM original_selected WHERE permno=84398 AND effective GROUP BY ALL)''').fetchall()
        db.execute('DROP TABLE original_selected').fetchall()
        # All positive PERMNOs belong to exactly one of these disjoint partitions.
        # Materialize once, then compare each field and multiplicity exactly.
        if db.execute('SELECT count(*) FROM expected_daily WHERE permno IS NULL OR permno<=0').fetchone()[0]:raise ValueError('Invalid partition key')
        if db.execute('SELECT count(*) FROM compact.daily WHERE permno IS NULL OR permno<=0').fetchone()[0]:raise ValueError('Invalid compact partition key')
        for partition in range(64):
            predicate=' WHERE permno%64='+str(partition)
            differences(db,'SELECT * FROM expected_daily'+predicate,'SELECT * FROM compact.daily'+predicate)
            if partition%16==15:print(json.dumps(dict(stage='exact_record_partition_checks',completed=partition+1,total=64)),flush=True)
        differences(db,'SELECT * FROM expected_market','SELECT * FROM compact.market')
        counts=dict(required_stock_days=db.execute('SELECT count(*) FROM rebuilt_keys').fetchone()[0],
            source_rows_on_required_keys=selected_count,
            effective_used_field_distinct_records=db.execute('SELECT count(*) FROM expected_daily').fetchone()[0],
            ambiguous_stock_day_keys=db.execute('SELECT count(*) FROM (SELECT permno,date FROM expected_daily WHERE variants>1 GROUP BY ALL)').fetchone()[0],
            required_keys_without_effective_observation=db.execute('SELECT count(*) FROM rebuilt_keys k WHERE NOT EXISTS(SELECT 1 FROM expected_daily e WHERE e.permno=k.permno AND e.date=k.date)').fetchone()[0],
            market_days=db.execute('SELECT count(DISTINCT date) FROM expected_market').fetchone()[0],
            ambiguous_market_days=db.execute('SELECT count(DISTINCT date) FROM expected_market WHERE variants>1').fetchone()[0])
        for name,value in counts.items():
            if value!=manifest[name]:raise ValueError('Compact aggregate count differs')
    if not any(temp.iterdir()):temp.rmdir()
    work.unlink()
    paths=[Path(__file__),OUT/'daily_inputs_manifest.json',CONTROL/'daily_input_implementation_freeze.json',OUT/'independent_source_preparation_audit.json']
    audit=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,**counts,
        all_source_fields_and_missing_states_verified=True,disjoint_exact_multiset_partitions_verified=64,
        temporary_audit_work_database_removed=True,signals_or_targets_formed=False,payoffs_computed=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in paths},
        scope='Separate key predicates and original full-gzip SQL re-scan, all effective used fields, duplicate/ambiguous/missing states and market values compared by bidirectional multiset differences. Both paths use DuckDB CSV parsing; not a second independent CSV parser, price-semantic certificate, signal/rank or account audit.')
    (OUT/'independent_daily_input_audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit,indent=2))


if __name__=='__main__':main()
