"""Fresh-consensus coverage/timing audit only, without forecast-loss scoring."""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

if __package__:
    from .acquire_broad_earnings import Archive, literal
else:
    from acquire_broad_earnings import Archive, literal

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/acquired/broad_earnings_20261119'
DEST = ROOT / 'data/acquired/broad_forecast_provenance_20261119'
MONTHS = {name: i for i, name in enumerate(('jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec'), 1)}
DATE_RE = re.compile(r'\b(January|February|March|April|May|June|July|August|September|October|November|December|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Jun\.?|Jul\.?|Aug\.?|Sep\.?|Sept\.?|Oct\.?|Nov\.?|Dec\.?)\s+(\d{1,2}),?\s+(20\d{2})', re.I)


def dated_candidates(text, filing):
    end = dt.date.fromisoformat(filing); start = end-dt.timedelta(days=7)
    candidates = {}
    for match in DATE_RE.finditer(text[:4500]):
        day = dt.date(int(match[3]), MONTHS[match[1][:3].lower()], int(match[2]))
        if start <= day <= end:
            candidates.setdefault(day.isoformat(), text[max(0, match.start()-45):match.end()+30])
    return candidates


def release_ledger():
    raw = json.loads((SOURCE / 'issuer_qa_ledger.json').read_text())['rows']
    curation_file = DEST / 'release_date_curations.json'
    curated = {(r['ticker'],r['period_end']):r for r in json.loads(curation_file.read_text())['rows']} if curation_file.exists() else {}
    rows = []
    for record in raw:
        ticker, period = record['ticker'], record['period_end']
        literal(ticker, '[A-Z]{1,5}'); literal(period, r'\d{4}-\d{2}-\d{2}')
        file = SOURCE / 'issuer_qa_sources' / f'{ticker}_{period}.json'
        event = {'ticker': ticker, 'period_end': period, 'source_url': record['source_url'],
                 'filing_date': record['sec_filing_date'], 'vendor_history_estimate': record.get('vendor_estimate'),
                 'eps_basis_status': record['basis_status'], 'earliest_public_release_exhaustively_verified': False}
        if not file.exists():
            event['status'] = 'exact_source_cache_missing'
        else:
            parts = [r for r in json.loads(file.read_text()).get('releases', []) if r['source_url'] == record['source_url']]
            event['cache_sha256'] = hashlib.sha256(file.read_bytes()).hexdigest()
            if len(parts) != 1:
                event['status'] = 'exact_exhibit_not_uniquely_cached'
            else:
                dates = dated_candidates(parts[0].get('text', ''), event['filing_date'])
                event['date_candidates'] = dates
                if len(dates) == 1:
                    event.update(status='unique_dated_exhibit', release_date=next(iter(dates)),
                                 dateline_evidence=next(iter(dates.values())))
                else:
                    event['status'] = 'ambiguous_or_missing_dateline'
            if (ticker,period) in curated:
                correction = curated[(ticker,period)]
                parts = [r for r in json.loads(file.read_text()).get('releases', []) if r['source_url'] == correction['release_source_url']]
                if len(parts) != 1 or correction['dateline_evidence'] not in parts[0]['text'] or correction['release_date'] not in dated_candidates(parts[0]['text'], event['filing_date']):
                    raise ValueError('Date curation lacks matching primary evidence')
                event['automatic_status'] = event['status']
                event.update(status='curated_dated_exhibit', release_date=correction['release_date'],
                             release_source_url=correction['release_source_url'], dateline_evidence=correction['dateline_evidence'],
                             curation_reason=correction['reason'])
        rows.append(event)
    result = {'purpose': 'fixed release-date feasibility; not proof that no earlier preliminary result existed',
              'fixed_records': len(rows), 'distinct_companies': len({r['ticker'] for r in rows}), 'rows': rows}
    (DEST / 'dated_release_ledger.json').write_text(json.dumps(result, indent=2))
    print(json.dumps({'records': len(rows), 'dated': sum(r['status'] in ('unique_dated_exhibit','curated_dated_exhibit') for r in rows),
                      'unresolved': [{k: r[k] for k in ('ticker','period_end','status')} | {'candidates':r.get('date_candidates',{})}
                                     for r in rows if r['status'] not in ('unique_dated_exhibit','curated_dated_exhibit')]}, indent=2))


def choose_commit(logs, release):
    day = dt.date.fromisoformat(release)
    cutoff = dt.datetime.combine(day, dt.time.min, ZoneInfo('America/New_York'))
    choices = []
    for row in logs:
        match = re.fullmatch(r'eps_estimate (\d{4}-\d{2}-\d{2}) update', row['message'])
        if not match:
            continue
        stamp = dt.datetime.fromisoformat(row['date'])
        stamp = stamp.replace(tzinfo=dt.timezone.utc) if stamp.tzinfo is None else stamp.astimezone(dt.timezone.utc)
        snapshot = dt.date.fromisoformat(match[1])
        if stamp < cutoff and 0 < (day-snapshot).days <= 14:
            choices.append({**row, 'snapshot_date': snapshot.isoformat()})
    return max(choices, key=lambda r: (r['date'], r['commit_hash'])) if choices else None


def match_period(rows, period):
    return [r for r in rows if r['period'] in ('Current Quarter', 'Next Quarter') and r['period_end_date'] == period]


def latest_fresh_target(rows, period, release):
    day = dt.date.fromisoformat(release)
    matched = [r for r in match_period(rows, period)
               if 0 < (day-dt.date.fromisoformat(r['date'])).days <= 14]
    if not matched:
        return []
    latest = max(r['date'] for r in matched)
    return [r for r in matched if r['date'] == latest]


def acquire():
    releases = json.loads((DEST / 'dated_release_ledger.json').read_text())['rows']
    logs = json.loads((SOURCE / 'commit_log_merged.json').read_text())['rows']
    def request(record):
        event = dict(record)
        if record['status'] not in ('unique_dated_exhibit','curated_dated_exhibit'):
            return {**event, 'forecast_status': 'release_date_unresolved'}
        chosen = choose_commit(logs, record['release_date'])
        if chosen is None:
            return {**event, 'forecast_status': 'no_fresh_commit'}
        commit = literal(chosen['commit_hash'], '[0-9a-v]{32}')
        release = dt.date.fromisoformat(record['release_date'])
        start = literal((release-dt.timedelta(days=14)).isoformat(), r'\d{4}-\d{2}-\d{2}')
        end = literal(record['release_date'], r'\d{4}-\d{2}-\d{2}')
        ticker = literal(record['ticker'], '[A-Z]{1,5}')
        sql = f"SELECT * FROM eps_estimate AS OF {commit} WHERE date>={start} AND date<{end} AND act_symbol={ticker} AND period IN ('Current Quarter','Next Quarter') ORDER BY date DESC,period"
        try:
            found = Archive(DEST / 'responses').pages(sql)
            matched = latest_fresh_target(found, record['period_end'], record['release_date'])
            observation = matched[0]['date'] if matched else None
            event.update(forecast_commit=chosen['commit_hash'], commit_at=chosen['date'], commit_snapshot_date=chosen['snapshot_date'],
                         snapshot_date=observation,
                         snapshot_age_days=(release-dt.date.fromisoformat(observation)).days if observation else None,
                         source_query=sql,
                         quarter_rows=found, exact_matches=matched,
                         forecast_status='matched' if len(matched) == 1 else 'ambiguous' if matched else 'target_period_absent')
            if len(matched) == 1 and matched[0]['consensus'] is not None and event['vendor_history_estimate'] is not None:
                event['snapshot_minus_history_estimate'] = float(matched[0]['consensus'])-float(event['vendor_history_estimate'])
        except Exception as error:
            event.update(forecast_status='query_error', error=f'{type(error).__name__}: {error}')
        return event
    output = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for event in pool.map(request, releases):
            output.append(event)
            print(event['ticker'], event['period_end'], event['forecast_status'], flush=True)
    (DEST / 'fresh_snapshot_coverage.json').write_text(json.dumps({'purpose':'coverage/vintage comparison only; no accuracy scores', 'rows':output},indent=2))
    plan = json.loads((SOURCE / 'acquisition_plan.json').read_text())
    universe = [r['act_symbol'] for r in json.loads((SOURCE / 'universe.json').read_text())['rows']]
    chunks = [universe[i:i+10] for i in range(0,len(universe),10)]
    def baseline(chunk):
        clause = ','.join(literal(s, '[A-Z]{1,5}') for s in chunk)
        commit = literal(plan['baseline_commit'], '[0-9a-v]{32}')
        date = literal(plan['baseline_snapshot_date'], r'\d{4}-\d{2}-\d{2}')
        sql = f"SELECT * FROM eps_estimate AS OF {commit} WHERE date={date} AND act_symbol IN ({clause}) AND period IN ('Current Quarter','Next Quarter') ORDER BY act_symbol,period"
        try:
            return {'symbols':chunk, 'status':'complete', 'rows':Archive(DEST / 'responses').pages(sql)}
        except Exception as error:
            return {'symbols':chunk, 'status':'query_error', 'error':f'{type(error).__name__}: {error}'}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        baselines = list(pool.map(baseline, chunks))
    (DEST / 'baseline_forward_estimates.json').write_text(json.dumps({'baseline_commit':plan['baseline_commit'],
        'snapshot_date':plan['baseline_snapshot_date'],'chunks':baselines},indent=2))
    print('fresh_matched',sum(r['forecast_status']=='matched' for r in output), 'baseline_rows',
          sum(len(r.get('rows',[])) for r in baselines),'baseline_query_errors',sum(r['status']=='query_error' for r in baselines))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('dates','acquire'))
    args = parser.parse_args()
    release_ledger() if args.phase == 'dates' else acquire()
