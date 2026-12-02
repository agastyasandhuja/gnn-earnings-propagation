"""Independently check local forecast provenance records; no model scoring."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'data/acquired/broad_forecast_provenance_20261119'
SOURCE = ROOT / 'data/acquired/broad_earnings_20261119'


def read(path):
    return json.loads(path.read_text())


def audit():
    coverage = read(DEST / 'fresh_snapshot_coverage.json')['rows']
    qa = read(SOURCE / 'issuer_qa_ledger.json')['rows']
    assert [(r['ticker'],r['period_end']) for r in coverage] == [(r['ticker'],r['period_end']) for r in qa]
    logs = read(SOURCE / 'commit_log_merged.json')['rows']
    cache = {}
    for file in (DEST / 'responses').glob('*.json'):
        if '.failed.' in file.name:
            continue
        record = read(file)
        assert hashlib.sha256(record['sql_query'].encode()).hexdigest() == file.stem
        assert record['response']['query_execution_status'] == 'Success'
        assert record['response']['sql_query'] == record['sql_query']
        cache[record['sql_query']] = record['response']['rows']
    differences = []
    for event in coverage:
        assert event['forecast_status'] == 'matched', event
        release = dt.date.fromisoformat(event['release_date'])
        cutoff = dt.datetime.combine(release, dt.time.min, ZoneInfo('America/New_York'))
        eligible = []
        for row in logs:
            m = re.fullmatch(r'eps_estimate (\d{4}-\d{2}-\d{2}) update', row['message'])
            if not m:
                continue
            stamp = dt.datetime.fromisoformat(row['date'])
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=dt.timezone.utc)
            if stamp < cutoff and 1 <= (release-dt.date.fromisoformat(m[1])).days <= 14:
                eligible.append(row)
        chosen = max(eligible,key=lambda r:(r['date'],r['commit_hash']))
        assert chosen['commit_hash'] == event['forecast_commit']
        assert chosen['date'] == event['commit_at']
        query = event['source_query']
        assert f"AS OF '{chosen['commit_hash']}'" in query
        assert f"act_symbol='{event['ticker']}'" in query
        assert f"date>='{release-dt.timedelta(days=14)}'" in query
        assert f"date<'{release}'" in query
        rows = cache[query+' LIMIT 200 OFFSET 0']
        assert len(rows) < 200 and rows == event['quarter_rows']
        candidates = [r for r in rows if r['act_symbol']==event['ticker']
                      and r['period_end_date']==event['period_end']
                      and r['period'] in ('Current Quarter','Next Quarter')
                      and 1 <= (release-dt.date.fromisoformat(r['date'])).days <= 14]
        latest = max(r['date'] for r in candidates)
        selected = [r for r in candidates if r['date']==latest]
        assert len(selected)==1 and selected == event['exact_matches']
        assert event['snapshot_date']==latest
        assert event['snapshot_age_days']==(release-dt.date.fromisoformat(latest)).days
        primary = SOURCE / 'issuer_qa_sources' / f"{event['ticker']}_{event['period_end']}.json"
        assert hashlib.sha256(primary.read_bytes()).hexdigest()==event['cache_sha256']
        parts = [r for r in read(primary)['releases'] if r['source_url']==event.get('release_source_url',event['source_url'])]
        assert len(parts)==1 and event['dateline_evidence'] in parts[0]['text']
        assert event['earliest_public_release_exhaustively_verified'] is False
        difference = float(selected[0]['consensus'])-float(event['vendor_history_estimate'])
        assert abs(difference-event['snapshot_minus_history_estimate']) < 1e-12
        if abs(difference)>1e-12:
            differences.append({'ticker':event['ticker'],'period_end':event['period_end'],'difference':difference})
    baseline = read(DEST / 'baseline_forward_estimates.json')
    universe = {r['act_symbol'] for r in read(SOURCE / 'universe.json')['rows']}
    forward = []
    for chunk in baseline['chunks']:
        assert chunk['status']=='complete'
        clauses = ','.join("'"+s+"'" for s in chunk['symbols'])
        query = f"SELECT * FROM eps_estimate AS OF '{baseline['baseline_commit']}' WHERE date='{baseline['snapshot_date']}' AND act_symbol IN ({clauses}) AND period IN ('Current Quarter','Next Quarter') ORDER BY act_symbol,period LIMIT 200 OFFSET 0"
        assert cache[query] == chunk['rows'] and len(chunk['rows'])<200
        forward.extend(chunk['rows'])
    assert len(forward)==200 and {r['act_symbol'] for r in forward}==universe
    assert len({(r['act_symbol'],r['period']) for r in forward})==200
    assert all(r['consensus'] is not None and r['date']==baseline['snapshot_date'] for r in forward)
    result = {'status':'passed','fixed_records':len(coverage),'companies':len({r['ticker'] for r in coverage}),
              'matched':len(coverage),'baseline_records':len(forward),'baseline_companies':len(universe),
              'vintage_differences':differences,'snapshot_age_range':[min(r['snapshot_age_days'] for r in coverage),max(r['snapshot_age_days'] for r in coverage)],
              'limitations':['Archive commit metadata does not prove public push time.',
                            'Datelines do not exhaustively rule out preliminary releases.',
                            'No forecast accuracy or trading outcome evaluated.'],
              'sha256':{name:hashlib.sha256((DEST/name).read_bytes()).hexdigest() for name in
                        ['fresh_snapshot_coverage.json','baseline_forward_estimates.json','dated_release_ledger.json','protocol_freeze.json']}}
    (DEST / 'independent_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    audit()
