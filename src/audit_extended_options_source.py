"""Metadata/quality audit only. No option holding-period returns are calculated."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import zoneinfo
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/options_extended_feasibility_20261119'


def audit():
    manifest = json.loads((DATA / 'parquet_manifest.json').read_text())
    raw_spy = json.loads((ROOT / 'data/acquired/etf_history_20261119/SPY.json').read_text())['chart']['result'][0]
    calendar = {dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat() for t in raw_spy['timestamp']}
    c = duckdb.connect()
    c.execute("SET memory_limit='512MB'")
    c.execute('SET threads=2')
    c.execute('SET autoinstall_known_extensions=false')
    c.execute('SET autoload_known_extensions=false')
    ny = zoneinfo.ZoneInfo('America/New_York')
    years = []
    schema = None
    for record in manifest:
        file = DATA / 'parquet' / record['name']
        with file.open('rb') as source:
            if hashlib.file_digest(source, 'sha256').hexdigest() != record['sha256']:
                raise ValueError('Parquet checksum mismatch')
        fields = c.execute('DESCRIBE SELECT * FROM read_parquet(?)', [str(file)]).fetchall()
        if schema is not None and fields != schema:
            raise ValueError('Annual schemas differ')
        schema = fields
        summary = c.execute('''SELECT count(*) AS rows,
            min("[QUOTE_DATE]") AS first_day, max("[QUOTE_DATE]") AS last_day,
            count(DISTINCT "[QUOTE_DATE]") AS days,
            count(*) FILTER (WHERE NOT isfinite("[STRIKE]") OR "[STRIKE]" <= 0 OR "[STRIKE]" IS NULL) AS bad_strikes,
            count(*) FILTER (WHERE "[C_BID]" > "[C_ASK]" OR "[P_BID]" > "[P_ASK]") AS crossed_rows,
            count(*) FILTER (WHERE "[C_IV]" IS NULL OR "[P_IV]" IS NULL OR "[C_IV]" <= 0 OR "[P_IV]" <= 0) AS no_positive_iv_pair,
            count(*) FILTER (WHERE NOT regexp_full_match(coalesce("[C_SIZE]", ''), '\\s*[0-9]+\\s*x\\s*[0-9]+\\s*')
                              OR NOT regexp_full_match(coalesce("[P_SIZE]", ''), '\\s*[0-9]+\\s*x\\s*[0-9]+\\s*')) AS invalid_size_pair
            FROM read_parquet(?)''', [str(file)]).fetchone()
        keys = ['rows', 'first_day', 'last_day', 'days', 'bad_strikes', 'crossed_rows', 'no_positive_iv_pair', 'invalid_size_pair']
        report = dict(zip(keys, summary))
        dates = [r[0] for r in c.execute('SELECT DISTINCT "[QUOTE_DATE]" FROM read_parquet(?) ORDER BY 1', [str(file)]).fetchall()]
        year = int(record['name'][8:12])
        expected = sorted(d for d in calendar if d.startswith(str(year)))
        report.update(file=record['name'], missing_sessions=sorted(set(expected)-set(dates)),
                      noncalendar_dates=sorted(set(dates)-calendar))
        duplicate = c.execute('''SELECT count(*) FROM (
            SELECT "[QUOTE_UNIXTIME]", "[EXPIRE_DATE]", "[STRIKE]", count(*) AS n
            FROM read_parquet(?) GROUP BY 1,2,3 HAVING count(*) > 1)''', [str(file)]).fetchone()[0]
        report['duplicate_snapshot_expiry_strike_groups'] = duplicate
        time_rows = c.execute('''SELECT DISTINCT "[QUOTE_DATE]", "[QUOTE_UNIXTIME]", "[QUOTE_READTIME]", "[QUOTE_TIME_HOURS]"
                                FROM read_parquet(?) ORDER BY 1,2''', [str(file)]).fetchall()
        errors = []
        hours = {}
        for day, stamp, readtime, decimal_hours in time_rows:
            actual = dt.datetime.fromtimestamp(stamp, ny)
            hour = actual.hour+actual.minute/60+actual.second/3600
            hours[actual.strftime('%H:%M:%S')] = hours.get(actual.strftime('%H:%M:%S'), 0)+1
            if actual.date().isoformat() != day or abs(hour-decimal_hours) > .0001 or actual.strftime('%Y-%m-%d %H:%M') != readtime[:16]:
                errors.append({'date': day, 'unix': stamp, 'readtime': readtime, 'hours': decimal_hours,
                               'decoded_new_york': actual.isoformat()})
        report.update(distinct_time_records=len(time_rows), decoded_snapshot_clock_counts=hours,
                      timestamp_disagreements=errors)
        years.append(report)
        print(json.dumps(report), flush=True)
    return {'purpose': 'source metadata/quality QA, not strategy returns', 'reader_version': duckdb.__version__,
            'annual_files': len(years), 'total_rows': sum(y['rows'] for y in years), 'schema_columns': len(schema),
            'years': years, 'quote_basis': 'Provider generic C_IV/P_IV; no ask-side IV supplied or pricing-basis guarantee.',
            'contract_key_limit': 'No OSI/root/deliverable field; expiry/strike/type joins require standard-contract review.',
            'strategy_returns_inspected': False}


if __name__ == '__main__':
    result = audit()
    (DATA / 'independent_metadata_audit.json').write_text(json.dumps(result, indent=2))
