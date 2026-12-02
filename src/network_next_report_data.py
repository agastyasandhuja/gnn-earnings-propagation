"""Prepare a fixed next-quarter information test from already audited sources.

Reads historical input returns only as pre-issue covariates. No trading payoff
or forecasting score is calculated, and no network requests are made.
"""
import datetime as dt
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import duckdb
from audit_sec_income_screened_features_v2 import independently_accept

ROOT = Path(__file__).resolve().parents[1]
GRAPH = ROOT / 'output/sec_earnings_graph_income_screen_v3'
STOCK = ROOT / 'output/sec_stock_earnings_income_screen_v1'
REPORTS = ROOT / 'output/sec_reported_earnings_v1'
INCOME = ROOT / 'data/acquired/sec_income_sign_controls_20261126'
OUT = ROOT / 'output/network_next_report_growth_v1'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def report_key(row):
    return row['cik'], row['period_end'], row['filed'], tuple(row['accessions'])


def iso_date(value):
    try:
        return dt.date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def next_target(current, candidates, unknown_periods, accepted, signal_date):
    """Choose the next intended period before testing its usability."""
    end = iso_date(current['period_end'])
    if end is None:
        return 'unknown_current_period', None
    dated = [(iso_date(r['period_end']), r) for r in candidates]
    dated = sorted(((d, r) for d, r in dated if d is not None and d > end), key=lambda item: item[0])
    if not dated:
        return 'no_later_intended_report', None
    future_end, future = dated[0]
    if sum(d == future_end for d, _ in dated) != 1:
        return 'competing_next_intended_period', future
    if any(current['filed'] < r['filed'] <= future['filed'] for r in unknown_periods):
        return 'unknown_intervening_report_period', future
    if not 0 < (future_end - end).days <= 120:
        return 'no_adjacent_10q_target', future
    if report_key(future) not in accepted:
        return 'next_intended_report_unsupported', future
    if iso_date(future.get('current_start')) != end + dt.timedelta(days=1):
        return 'noncontiguous_next_quarter', future
    issue = iso_date(signal_date)
    available = iso_date(future.get('available_date'))
    if available is None or issue >= available:
        return 'target_already_available_or_unknown_date', future
    if issue >= future_end:
        return 'target_quarter_already_ended', future
    return 'usable', future


def choose_snapshots(signals, features, accepted):
    first = {}
    for signal in sorted(signals, key=lambda r: (str(r['signal_date']), r['permno'])):
        evidence = features[signal['permno'], signal['holding_period']]
        key = evidence['cik'], evidence['report_period_end'], evidence['filed'], tuple(evidence['accessions'])
        if key not in accepted or abs(evidence['growth'] - signal['own_earnings_signal']) > 1e-12:
            raise ValueError('Current source evidence mismatch')
        if key not in first:
            first[key] = signal, evidence
    return first


def verify_audit(path):
    audit = json.loads(path.read_text())
    if audit.get('passed') is not True:
        raise ValueError('Required audit not passed: ' + str(path))
    for name, value in audit.get('hashes', {}).items():
        if sha(ROOT / name) != value:
            raise ValueError('Changed audited input: ' + name)
    return audit


def accepted_reports():
    """Reapply the identical verified raw-source screen to future labels."""
    control = {r['cik']: r for r in map(json.loads, (INCOME / 'acquisition_journal.jsonl').read_text().splitlines())}
    eps = {}
    for name in ('sec_graph_earnings_20261126', 'sec_earnings_industry_controls_20261126'):
        for line in (ROOT / 'data/acquired' / name / 'acquisition_journal.jsonl').read_text().splitlines():
            row = json.loads(line)
            eps[row['cik'], row['tag']] = row
    cache = {}

    def document(cik, tag, record):
        key = cik, tag
        if key not in cache:
            if record['status'] == 'concept_absent' and record.get('http_status') == 404:
                cache[key] = {'units': {}}
            elif record['status'] == 'acquired':
                path = ROOT / record['path']
                if path.stat().st_size > 2 * 1024**2 or sha(path) != record['sha256']:
                    raise ValueError('Changed raw concept')
                doc = json.loads(path.read_text())
                if int(doc['cik']) != int(cik) or doc['tag'] != tag or doc['taxonomy'] != 'us-gaap':
                    raise ValueError('Concept identity mismatch')
                cache[key] = doc
            else:
                cache[key] = None
        return cache[key]

    manifest = json.loads((REPORTS / 'manifest.json').read_text())
    if sha(REPORTS / 'reports.jsonl.gz') != manifest['reports_sha256']:
        raise ValueError('Report panel changed')
    by_cik, unknown, all_reports, accepted = defaultdict(list), defaultdict(list), {}, set()
    total = 0
    with gzip.open(REPORTS / 'reports.jsonl.gz', 'rt') as stream:
        for line in stream:
            row = json.loads(line)
            total += 1
            key = report_key(row)
            if key in all_reports:
                raise ValueError('Duplicate original report identity')
            all_reports[key] = row
            (by_cik if iso_date(row['period_end']) else unknown)[row['cik']].append(row)
            if row['status'] != 'usable':
                continue
            cik = row['cik']
            income = document(cik, 'NetIncomeLoss', control[cik])
            other = 'EarningsPerShareBasicAndDiluted' if row['concept'] == 'EarningsPerShareDiluted' else 'EarningsPerShareDiluted'
            alternate = document(cik, other, eps[cik, other])
            if alternate is None:
                raise ValueError('Unresolved alternate source behind usable report')
            if independently_accept(row, income, alternate):
                accepted.add(key)
    expected = json.loads((STOCK / 'manifest.json').read_text())['report_screen_counts']['accepted']
    if total != manifest['report_count'] or len(accepted) != expected:
        raise ValueError('Source screen/report coverage changed')
    return by_cik, unknown, all_reports, accepted


def main():
    freeze_path = ROOT / 'data/acquired/network_next_report_growth_20261126/implementation_pre_score_freeze.json'
    for name, value in json.loads(freeze_path.read_text())['hashes'].items():
        if sha(ROOT / name) != value:
            raise ValueError('Changed pre-score implementation/input')
    verify_audit(STOCK / 'independent_stock_feature_audit.json')
    verify_audit(GRAPH / 'independent_formation_audit.json')
    verify_audit(GRAPH / 'deterministic_replay_audit.json')
    manifest = json.loads((STOCK / 'manifest.json').read_text())
    if sha(STOCK / 'stock_features.jsonl.gz') != manifest['features_sha256']:
        raise ValueError('Screened features changed')
    with duckdb.connect(str(GRAPH / 'formation.duckdb'), read_only=True) as db:
        cursor = db.execute('''SELECT s.*,i.industry_growth FROM signals s
            JOIN industry_earnings i ON i.signal_period=s.holding_period-1 AND i.sector=s.sector
            ORDER BY s.signal_date,s.permno''')
        names = [r[0] for r in cursor.description]
        signals = [dict(zip(names, values)) for values in cursor.fetchall()]
    keys = {(r['permno'], r['holding_period']) for r in signals}
    features = {}
    with gzip.open(STOCK / 'stock_features.jsonl.gz', 'rt') as stream:
        for line in stream:
            row = json.loads(line)
            key = row['permno'], row['holding_period']
            if key in keys:
                if row['status'] != 'usable' or key in features:
                    raise ValueError('Unusable/duplicate supplier feature')
                features[key] = row
    if set(features) != keys:
        raise ValueError('Missing dated supplier evidence')
    by_cik, unknown, reports, accepted = accepted_reports()
    first = choose_snapshots(signals, features, accepted)
    OUT.mkdir(exist_ok=False)
    counts = Counter()
    with gzip.open(OUT / 'events.jsonl.gz', 'wt') as target:
        for key, (signal, evidence) in first.items():
            issue = signal['signal_date'].isoformat()
            current = reports[key]
            status, future = next_target(current, by_cik[key[0]], unknown[key[0]], accepted, issue)
            row = dict(event_id=hashlib.sha256(json.dumps(key).encode()).hexdigest(), cik=key[0],
                       current_period_end=key[1], current_filed=key[2], current_accessions=list(key[3]),
                       signal_date=issue, permno=signal['permno'], sector=signal['sector'], status=status,
                       own_growth=signal['own_earnings_signal'], industry_growth=signal['industry_growth'],
                       own_price=signal['own_price_signal'], customer_price=signal['customer_price_signal'],
                       customer_growth=signal['customer_earnings_signal'])
            if future:
                row.update(target_period_end=future['period_end'], target_filed=future['filed'],
                           target_available_date=future.get('available_date'), target_accessions=future['accessions'])
            if status == 'usable':
                row['target_growth'] = future['growth']
            counts[status] += 1
            target.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
    files = [Path(__file__), freeze_path, STOCK / 'manifest.json', STOCK / 'independent_stock_feature_audit.json',
             GRAPH / 'formation_freeze.json', GRAPH / 'independent_formation_audit.json', GRAPH / 'deterministic_replay_audit.json', REPORTS / 'manifest.json']
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), signal_snapshots=len(signals),
                  unique_current_issuer_reports=len(first), accepted_report_source_count=len(accepted),
                  states=dict(counts), events_sha256=sha(OUT / 'events.jsonl.gz'), scores_calculated=False,
                  hashes={str(p.relative_to(ROOT)): sha(p) for p in files},
                  scope='One earliest as-of snapshot per issuer/current report; immediate next intended original 10-Q, source screen, forward-quarter issue chronology and explicit missing coverage. No forecast fit, accuracy score or trading evaluation.')
    (OUT / 'dataset_manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
