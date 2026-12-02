"""Extract only predetermined signal/control/possible-holding source keys.

Do not use future quality or values to change the fixed news/supplier population.
"""
import datetime as dt
import hashlib
import json
from pathlib import Path
import duckdb

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/filing_customer_reaction_v1'
CONTROL=ROOT/'data/acquired/filing_customer_reaction_20261127'
DATA=ROOT/'data/acquired/wrds_customer_first_close_20261126'

DISTINCT_SQL='''SELECT DISTINCT permno,date,permco,cusip,price,priceflag,trading_status,conditional_type,
    previous_price,previous_priceflag,previous_date,ret,missing_flag,duration_flag,delisting_flag
    FROM selected_rows WHERE info_start<=date AND date<=info_end'''


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    freeze=json.loads((CONTROL/'daily_input_implementation_freeze.json').read_text())
    for name,value in freeze['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Frozen extraction dependency changed')
    source_manifest=json.loads((OUT/'source_preparation_manifest.json').read_text())
    if not json.loads((OUT/'independent_source_preparation_audit.json').read_text())['passed']:raise ValueError('Source stage audit required')
    for name,value in source_manifest['payload_sha256'].items():
        if sha(OUT/name)!=value:raise ValueError('Changed source-stage payload')
    acquisition=json.loads((DATA/'acquisition.json').read_text());source=DATA/'daily_ciz.csv.gz'
    if source.stat().st_size>2*1024**3 or sha(source)!=acquisition['sha256']:raise ValueError('Unverified daily source')
    database=OUT/'daily_inputs.duckdb'
    if database.exists() or (OUT/'daily_inputs_manifest.json').exists():raise ValueError('Preserve first compact extraction')
    temp=OUT/'daily_extract_temp';temp.mkdir(exist_ok=False)
    with duckdb.connect(str(database)) as db:
        db.execute("SET memory_limit='1GB'").fetchall();db.execute('SET threads=2').fetchall()
        db.execute("SET temp_directory='"+str(temp).replace("'","''")+"'").fetchall()
        db.execute("SET max_temp_directory_size='3GB'").fetchall()
        db.execute("ATTACH '"+str(OUT/'source_only.duckdb').replace("'","''")+"' AS sources (READ_ONLY)").fetchall()
        db.execute("CREATE TEMP TABLE calendar AS SELECT * FROM read_csv(?,header=true,columns={session_index:'BIGINT',date:'DATE'})",[str(OUT/'calendar.csv')]).fetchall()
        db.execute("CREATE TEMP TABLE pairs AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',columns={signal_index:'BIGINT',graph_period:'BIGINT',supplier_permno:'BIGINT'})",[str(OUT/'news_supplier_pairs.jsonl.gz')]).fetchall()
        db.execute('CREATE TEMP TABLE anchors AS SELECT DISTINCT signal_index,graph_period FROM pairs').fetchall()
        db.execute('''CREATE TABLE needed_stock_days AS
            SELECT s.permno,c.date FROM anchors a JOIN sources.eligible_stocks s ON s.period=a.graph_period
                JOIN calendar c ON c.session_index BETWEEN a.signal_index-2 AND a.signal_index
            UNION
            SELECT p.supplier_permno,c.date FROM pairs p JOIN calendar c
                ON c.session_index BETWEEN p.signal_index+1 AND p.signal_index+6
            UNION
            SELECT 84398,c.date FROM calendar c WHERE c.date BETWEEN DATE '2009-12-01' AND DATE '2025-12-31' ''').fetchall()
        needed=db.execute('SELECT count(*) FROM needed_stock_days').fetchone()[0]
        print(json.dumps(dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),stage='fixed_keys_built',required_stock_days=needed,
            rule='All eligible G stocks for three past signal/control days; every possible source-stage supplier for planned entry plus five holding days; SPY for the fixed market/calendar control. No future-value filter.')),flush=True)
        db.execute('''CREATE TEMP TABLE selected_rows AS SELECT n.permno,n.date,
            try_cast(r.SecInfoStartDt AS DATE) AS info_start,try_cast(r.SecInfoEndDt AS DATE) AS info_end,
            try_cast(r.PERMCO AS BIGINT) AS permco,r.CUSIP AS cusip,
            try_cast(r.DlyPrc AS DOUBLE) AS price,r.DlyPrcFlg AS priceflag,
            r.TradingStatusFlg AS trading_status,r.ConditionalType AS conditional_type,
            try_cast(r.DlyPrevPrc AS DOUBLE) AS previous_price,r.DlyPrevPrcFlg AS previous_priceflag,
            try_cast(r.DlyPrevDt AS DATE) AS previous_date,try_cast(r.DlyRet AS DOUBLE) AS ret,
            r.DlyRetMissFlg AS missing_flag,r.DlyRetDurFlg AS duration_flag,r.DlyDelFlg AS delisting_flag,
            try_cast(r.vwretd AS DOUBLE) AS market_return
            FROM read_csv(?,header=true,all_varchar=true,strict_mode=true,compression='gzip') r
            JOIN needed_stock_days n ON try_cast(r.PERMNO AS BIGINT)=n.permno AND try_cast(r.DlyCalDt AS DATE)=n.date''',[str(source)]).fetchall()
        selected=db.execute('SELECT count(*) FROM selected_rows').fetchone()[0]
        print(json.dumps(dict(stage='raw_fixed_keys_extracted',source_rows_on_required_keys=selected)),flush=True)
        db.execute('CREATE TEMP TABLE daily_distinct AS '+DISTINCT_SQL).fetchall()
        db.execute('''CREATE TABLE daily AS SELECT *,count(*) OVER(PARTITION BY permno,date) AS variants
            FROM daily_distinct''').fetchall()
        db.execute('''CREATE TABLE market AS SELECT *,count(*) OVER(PARTITION BY date) AS variants
            FROM (SELECT DISTINCT date,market_return FROM selected_rows
                  WHERE permno=84398 AND info_start<=date AND date<=info_end)''').fetchall()
        counts=dict(required_stock_days=needed,source_rows_on_required_keys=selected,
            effective_used_field_distinct_records=db.execute('SELECT count(*) FROM daily').fetchone()[0],
            ambiguous_stock_day_keys=db.execute('SELECT count(*) FROM (SELECT permno,date FROM daily WHERE variants>1 GROUP BY 1,2)').fetchone()[0],
            required_keys_without_effective_observation=db.execute('''SELECT count(*) FROM needed_stock_days n
                WHERE NOT EXISTS(SELECT 1 FROM daily d WHERE d.permno=n.permno AND d.date=n.date)''').fetchone()[0],
            market_days=db.execute('SELECT count(DISTINCT date) FROM market').fetchone()[0],
            ambiguous_market_days=db.execute('SELECT count(DISTINCT date) FROM market WHERE variants>1').fetchone()[0])
        if counts['ambiguous_market_days']:raise ValueError('Ambiguous calendar-market source')
        db.execute('DETACH sources').fetchall()
        for name in ('daily_distinct','selected_rows','anchors','pairs','calendar'):db.execute('DROP TABLE '+name).fetchall()
        db.execute('CHECKPOINT').fetchall()
    if not any(temp.iterdir()):temp.rmdir()
    paths=[Path(__file__),CONTROL/'daily_input_implementation_freeze.json',OUT/'source_preparation_manifest.json',OUT/'independent_source_preparation_audit.json',DATA/'acquisition.json']
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),stage='compact_daily_inputs',**counts,
        database_sha256=sha(database),database_bytes=database.stat().st_size,raw_source_sha256=acquisition['sha256'],
        original_raw_source_rows_previously_verified=acquisition['verified_source_rows'],
        selection_uses_only_frozen_source_keys=True,future_quality_not_used_for_formation=True,
        signals_or_portfolio_targets_formed=False,payoffs_or_predictions_computed=False,
        independent_compact_audit_passed=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in paths},
        scope='Compact source input only. Current and future source observations are retained for predetermined windows, with missing/contradictory states intact. No signal, selection, portfolio payoff or fresh holdout claim. Original full daily gzip remains immutable; no unnecessary full daily database retained.')
    (OUT/'daily_inputs_manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
