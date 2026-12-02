"""Stream an unfiltered daily export into a compact first-session source panel."""
import csv
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/wrds_customer_first_close_20261126'
OUT = ROOT / 'output/wrds_customer_first_close_v1'
REQUIRED = {'PERMNO', 'SecInfoStartDt', 'SecInfoEndDt', 'CUSIP', 'PERMCO',
            'ConditionalType', 'TradingStatusFlg', 'DlyCalDt', 'DlyDelFlg', 'DlyPrc', 'DlyPrcFlg',
            'DlyPrevPrc', 'DlyPrevPrcFlg', 'DlyPrevDt', 'DlyRet', 'DlyRetMissFlg', 'DlyRetDurFlg', 'vwretd'}


def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()


def bounded_lines(stream, state):
    while True:
        line = stream.readline(65537)
        if not line: return
        state['decompressed_bytes'] += len(line)
        if len(line) > 65536 or state['decompressed_bytes'] > 32 * 1024**3:
            raise ValueError('Daily export exceeds bounded source limits')
        yield line.decode('utf-8-sig' if state['decompressed_bytes'] == len(line) else 'utf-8')


def main():
    acquisition = json.loads((DATA / 'acquisition.json').read_text())
    source = DATA / 'daily_ciz.csv.gz'
    compact = OUT / 'first_session_raw.csv.gz'
    database = OUT / 'first_session.duckdb'
    manifest = OUT / 'daily_panel_freeze.json'
    if any(p.exists() for p in (compact, database, manifest)):
        raise ValueError('Preserve existing first-session artifacts')
    if source.stat().st_size > 2 * 1024**3 or sha(source) != acquisition['sha256']:
        raise ValueError('Unverified or oversized source')
    formation = json.loads((OUT / 'formation_freeze.json').read_text())
    assert sha(OUT / 'formation.duckdb') == formation['database_sha256']
    with duckdb.connect(str(OUT / 'formation.duckdb'), read_only=True) as db:
        calendar = db.execute('SELECT * FROM calendar WHERE period BETWEEN 24059 AND 24311 ORDER BY period').fetchall()
    first_dates = {r[1].isoformat() for r in calendar}
    prior_spy_days = set()
    with gzip.open(ROOT / 'data/acquired/wrds_customer_daily_recovery_20261125/daily_ciz.csv.gz',
                   'rt', newline='', encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            if r['PERMNO'] == '84398' and '2004-12-01' <= r['DlyCalDt'] <= '2025-12-31': prior_spy_days.add(r['DlyCalDt'])
    rows = kept = 0; ids = set(); spy_days = set(); spy_checks = 0
    state = {'decompressed_bytes': 0}
    csv.field_size_limit(65536)
    with gzip.open(source, 'rb') as stream, gzip.open(compact, 'wt', newline='', encoding='utf-8') as target:
        reader = csv.reader(bounded_lines(stream, state)); header = next(reader)
        assert REQUIRED <= set(header) <= REQUIRED | {'HdrCUSIP', 'Ticker'}
        index = {name: i for i, name in enumerate(header)}
        writer = csv.writer(target); writer.writerow(header)
        for r in reader:
            rows += 1
            if len(r) != len(header): raise ValueError('Contradictory daily CSV width')
            p = r[index['PERMNO']]; day = r[index['DlyCalDt']]
            if not p.isdigit() or len(day) != 10 or not '2004-12-01' <= day <= '2025-12-31':
                raise ValueError('Daily key/date outside requested range')
            ids.add(p)
            if p == '84398':
                spy_days.add(day)
                if r[index['SecInfoStartDt']] <= day <= r[index['SecInfoEndDt']]:
                    assert r[index['DlyPrcFlg']] == 'TR' and float(r[index['DlyPrc']]) > 0
                    assert r[index['TradingStatusFlg']] == 'A' and r[index['ConditionalType']] == 'RW'
                    spy_checks += 1
            if day in first_dates: writer.writerow(r); kept += 1
            if rows % 5000000 == 0:
                print(json.dumps({'daily_source_rows_streamed': rows, 'first_session_rows_retained': kept}), flush=True)
    assert rows == acquisition['rows'] and spy_days == prior_spy_days
    with duckdb.connect(str(database)) as db:
        db.execute("SET memory_limit='1GB'")
        db.execute('CREATE TABLE calendar(period BIGINT,first_session DATE,last_session DATE,sessions BIGINT)')
        db.executemany('INSERT INTO calendar VALUES (?,?,?,?)', calendar)
        db.execute("CREATE TABLE raw AS SELECT * FROM read_csv(?,header=true,all_varchar=true,strict_mode=true,compression='gzip')", [str(compact)])
        db.execute('''CREATE TABLE first_distinct AS SELECT DISTINCT try_cast(PERMNO AS BIGINT) AS permno,
          c.period,try_cast(DlyCalDt AS DATE) AS date,try_cast(PERMCO AS BIGINT) AS permco,CUSIP AS cusip,
          try_cast(DlyPrc AS DOUBLE) AS price,DlyPrcFlg AS priceflag,TradingStatusFlg AS trading_status,
          ConditionalType AS conditional_type,try_cast(DlyPrevPrc AS DOUBLE) AS previous_price,
          DlyPrevPrcFlg AS previous_priceflag,try_cast(DlyPrevDt AS DATE) AS previous_date,
          try_cast(DlyRet AS DOUBLE) AS ret,DlyRetMissFlg AS missing_flag,DlyRetDurFlg AS duration_flag,DlyDelFlg AS delisting_flag
          FROM raw r JOIN calendar c ON try_cast(r.DlyCalDt AS DATE)=c.first_session
          WHERE try_cast(SecInfoStartDt AS DATE)<=try_cast(DlyCalDt AS DATE)
          AND try_cast(SecInfoEndDt AS DATE)>=try_cast(DlyCalDt AS DATE)''')
        db.execute('CREATE TABLE first_session AS SELECT *,count(*) OVER(PARTITION BY permno,period) AS variants FROM first_distinct')
        db.execute('''CREATE TABLE market_first_session AS SELECT c.period,min(try_cast(vwretd AS DOUBLE)) AS ret,
          count(DISTINCT vwretd) AS variants FROM raw r JOIN calendar c ON try_cast(r.DlyCalDt AS DATE)=c.first_session GROUP BY 1''')
        assert db.execute('SELECT count(*) FROM market_first_session').fetchone()[0] == 253
        assert db.execute('SELECT count(*) FROM market_first_session WHERE variants<>1 OR NOT isfinite(ret)').fetchone()[0] == 0
        counts = {'distinct_first_session_records': db.execute('SELECT count(*) FROM first_distinct').fetchone()[0],
                  'ambiguous_security_session_keys': db.execute('SELECT count(*) FROM (SELECT permno,period FROM first_session WHERE variants<>1 GROUP BY 1,2)').fetchone()[0]}
        db.execute('DROP TABLE raw'); db.execute('CHECKPOINT')
    record = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'new_strategy_payoffs_scored': False,
              'implementation_sha256': sha(Path(__file__)), 'source_sha256': sha(source), 'source_csv_rows': rows,
              'compressed_source_bytes': source.stat().st_size, **state, 'source_distinct_permnos': len(ids),
              'retained_raw_first_session_rows': kept, 'retained_raw_sha256': sha(compact),
              'compact_database_sha256': sha(database), 'formation_freeze_sha256': sha(OUT / 'formation_freeze.json'),
              'first_session_months': len(first_dates), 'spy_calendar_days_match_prior_source': len(spy_days),
              'effective_spy_quotes_checked': spy_checks, **counts,
              'scope': 'Full gzip/CSV stream and row count, original source hash, all SPY dates and effective actual quotes, compact exact-date filter, historical security-info intervals and used-field ambiguity. No portfolio payoff scored.'}
    manifest.write_text(json.dumps(record, indent=2) + '\n'); print(json.dumps(record, indent=2), flush=True)


if __name__ == '__main__': main()
