"""Stage stock-level earnings features from complete dated SEC report artifacts."""
import argparse
import datetime as dt
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

from sec_earnings_identity import load_verified_intervals, sha
from sec_security_earnings import security_feature

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'output/sec_reported_earnings_v1'
SOURCE = ROOT / 'output/wrds_customer_momentum_identity_v2'
OUT = ROOT / 'output/sec_stock_earnings_features_v1'
FROZEN = ROOT / 'data/acquired/sec_graph_earnings_20261126'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    ready = (REPORTS / 'manifest.json').exists()
    if args.dry_run:
        print(json.dumps({'complete_report_artifact_exists': ready, 'feature_panel_built': False,
                          'payoffs_scored': False})); return
    if not ready:
        raise ValueError('Complete report assembly is required before stock features')
    if OUT.exists():
        raise ValueError('Preserve existing stock earnings panel')
    manifest = json.loads((REPORTS / 'manifest.json').read_text())
    for name, key in (('reports.jsonl.gz', 'reports_sha256'), ('issuers.jsonl', 'issuers_sha256')):
        if sha(REPORTS / name) != manifest[key]:
            raise ValueError('Report artifact hash changed')
    expected = set((ROOT / 'data/acquired/sec_earnings_industry_controls_20261126/combined_issuer_ciks.txt').read_text().splitlines())
    states = {}; reports = defaultdict(list); counts = {}
    for line in (REPORTS / 'issuers.jsonl').read_text().splitlines():
        row = json.loads(line); cik = row['cik']
        if cik in states:
            raise ValueError('Duplicate issuer state')
        states[cik] = row['source_status']; counts[cik] = row['reports']; reports[cik] = []
    if set(states) != expected or len(states) != manifest['issuer_count'] or len(states) != 4182:
        raise ValueError('Stock feature issuer coverage changed')
    with gzip.open(REPORTS / 'reports.jsonl.gz', 'rt', encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line); cik = row['cik']
            if cik not in states or states[cik] != 'resolved':
                raise ValueError('Report attached to unresolved or unplanned issuer')
            reports[cik].append(row)
    if (any(len(reports[cik]) != counts[cik] for cik in states)
            or sum(counts.values()) != manifest['report_count']):
        raise ValueError('Report count differs from completed assembly')
    old_freeze = json.loads((SOURCE / 'formation_freeze.json').read_text())
    audit = json.loads((SOURCE / 'formation_independent_audit.json').read_text())
    if (audit.get('passed') is not True or sha(SOURCE / 'formation_freeze.json') != audit['formation_freeze_sha256']
            or sha(SOURCE / 'panel.duckdb') != old_freeze['database_sha256']):
        raise ValueError('Historical stock feature source/audit changed')
    for file in ('feature_implementation_pre_payoff_freeze.json', 'identity_implementation_pre_payoff_freeze.json',
                 'security_feature_implementation_pre_payoff_freeze.json'):
        freeze = json.loads((FROZEN / file).read_text())
        for name, digest in freeze['hashes'].items():
            if sha(ROOT / name) != digest:
                raise ValueError('Frozen pre-payoff implementation/input changed: ' + name)
    intervals = load_verified_intervals()
    with duckdb.connect(str(SOURCE / 'panel.duckdb'), read_only=True) as db:
        # The prior independently audited table defines common-stock/price/size
        # eligibility. Select only dated identity/industry keys, never H returns.
        rows = db.execute('''SELECT f.permno,f.period,f.month_end,g.month_end,f.sector
            FROM features f JOIN (SELECT DISTINCT period,month_end FROM features) g ON g.period=f.period-1
            WHERE f.period BETWEEN ? AND ? ORDER BY f.period,f.permno''',
            [2009 * 12 + 11, 2025 * 12 + 10]).fetchall()
    keys = {(r[0], r[1]) for r in rows}
    if len(keys) != len(rows):
        raise ValueError('Duplicate stock/month feature key')
    OUT.mkdir()
    inputs = [Path(__file__), REPORTS / 'manifest.json', SOURCE / 'formation_freeze.json',
              SOURCE / 'formation_independent_audit.json', FROZEN / 'security_feature_implementation_pre_payoff_freeze.json']
    (OUT / 'pre_assembly_freeze.json').write_text(json.dumps({
        'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'payoffs_scored': False,
        'hashes': {str(p.relative_to(ROOT)): sha(p) for p in inputs}}, indent=2) + '\n')
    statuses = Counter(); monthly = defaultdict(Counter)
    with gzip.open(OUT / 'stock_features.jsonl.gz', 'wt', encoding='utf-8') as target:
        for permno, period, signal_date, graph_date, sector in rows:
            row = security_feature(permno, graph_date.isoformat(), signal_date.isoformat(),
                                   intervals.get(permno, []), states, reports)
            row.update(signal_period=period, holding_period=period + 1, sector=sector)
            target.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
            statuses[row['status']] += 1; monthly[period][row['status']] += 1
    result = {'stock_month_rows': len(rows), 'status_counts': dict(statuses),
              'monthly_status_counts': {str(p): dict(count) for p, count in sorted(monthly.items())},
              'features_sha256': sha(OUT / 'stock_features.jsonl.gz'), 'payoffs_scored': False,
              'scope': 'All otherwise eligible historical common-stock/month keys, dated original reported-EPS growth and continuous historical issuer identity. No graph aggregation, portfolio targets or return evaluation yet.'}
    (OUT / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'monthly_status_counts'}, indent=2))


if __name__ == '__main__':
    main()
