"""Audit unchanged historical formations plus independently assembled final month."""
import datetime as dt
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / 'output/wrds_customer_momentum_identity_v2'
OUT = ROOT / 'output/wrds_customer_first_close_v1'


def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    path = OUT / 'formation_independent_audit.json'
    if path.exists(): raise ValueError('Preserve original formation audit')
    freeze_path = OUT / 'formation_freeze.json'
    frozen = json.loads(freeze_path.read_text())
    assert sha(OUT / 'formation.duckdb') == frozen['database_sha256']
    assert sha(OUT / 'formation_targets.parquet') == frozen['targets_sha256']
    prior = json.loads((OLD / 'formation_independent_audit.json').read_text())
    assert prior['passed'] and prior['formation_freeze_sha256'] == sha(OLD / 'formation_freeze.json')
    with duckdb.connect(str(OLD / 'panel.duckdb'), read_only=True) as db:
        cols = [x[0] for x in db.execute('DESCRIBE formation_targets').fetchall()]
        previous = [dict(zip(cols, r)) for r in db.execute('SELECT * FROM formation_targets').fetchall()]
        features = {p: (sector, ret, industry) for p, sector, ret, industry in db.execute('SELECT permno,sector,ret,industry_ret FROM features WHERE period=24310').fetchall()}
        mapping = {cid: p for cid, p in db.execute('SELECT company_id,permno FROM company_security_mapping WHERE period=24309').fetchall()}
        month_ends = dict(db.execute('SELECT period,month_end FROM calendar').fetchall())
    with duckdb.connect(str(OUT / 'formation.duckdb'), read_only=True) as db:
        actual = {(r[0], r[4]): dict(zip(cols, r)) for r in db.execute('SELECT * FROM formation_targets').fetchall()}
        calendar = {h: (first, last, n) for h, first, last, n in db.execute('SELECT * FROM calendar').fetchall()}
    checked = 0
    for r in previous:
        h = r['holding_period'] - 1
        if not 24060 <= h <= 24311: continue
        expected = dict(r, holding_period=h, holding_month=month_ends[h], planned_trade_date=calendar[h][0])
        assert actual[h, r['permno']] == expected
        assert expected['signal_date'] < expected['planned_trade_date']
        checked += 1
    links = defaultdict(set)
    with duckdb.connect(str(ROOT / 'output/wrds_full_company_graph/company_graph.duckdb'), read_only=True) as db:
        # Traverse the separately audited graph directly; never read new last_links/signals.
        for supplier, customer in db.execute("SELECT DISTINCT supplier_id,customer_id FROM supply_intervals WHERE start_date<DATE '2025-10-31' AND end_date>DATE '2025-10-31'").fetchall():
            if supplier in mapping: links[supplier].add(customer)
    candidates = {}; maximum_score_error = 0.
    for supplier, customers in links.items():
        p = mapping[supplier]
        if p not in features: continue
        sector, own, _ = features[p]
        mapped = [mapping[c] for c in customers if c in mapping]
        usable = [features[c][1] - features[c][2] for c in mapped if c != p and c in features]
        if not usable: continue
        assert p not in candidates
        candidates[p] = {'supplier_id': supplier, 'sector': sector, 'own_signal': own,
                         'customer_signal': math.fsum(usable) / len(usable),
                         'known_customer_links': len(customers), 'mapped_customers': len(mapped), 'usable_customers': len(usable)}
    sectors = defaultdict(list)
    for p, r in candidates.items(): sectors[r['sector']].append(p)
    sectors = {s: ps for s, ps in sectors.items() if len(ps) >= 10}
    cohort = {p for ps in sectors.values() for p in ps}
    last = {p: r for (h, p), r in actual.items() if h == 24311}
    assert cohort == set(last) and len(last) == 738
    for p, r in last.items():
        expected = candidates[p]
        for key in ('supplier_id', 'sector', 'own_signal', 'known_customer_links', 'mapped_customers', 'usable_customers'): assert r[key] == expected[key]
        error = abs(r['customer_signal'] - expected['customer_signal'])
        assert error < 1e-14; maximum_score_error = max(maximum_score_error, error)
        assert r['graph_date'] == dt.date(2025, 10, 31) and r['signal_date'] == dt.date(2025, 11, 30)
        assert r['planned_trade_date'] == calendar[24311][0] and r['holding_month'] == dt.date(2025, 12, 31)
    # Numeric signals were independently checked; use their retained float values
    # for exact sorting to avoid changing the declared calculation's rounding ties.
    for sector, ps in sectors.items():
        n = len(ps); k = n // 5
        customer_order = sorted(ps, key=lambda p: (-last[p]['customer_signal'], p))
        own_order = sorted(ps, key=lambda p: (-features[p][1], p))
        cr = {p: i + 1 for i, p in enumerate(customer_order)}; ownr = {p: i + 1 for i, p in enumerate(own_order)}
        for p in ps:
            r = last[p]
            assert (r['industry_n'], r['cohort_n'], r['customer_rank'], r['own_rank']) == (n, len(cohort), cr[p], ownr[p])
            for key, val in [('equal_weight', 1 / len(cohort)), ('customer_weight', n / len(cohort) / k if cr[p] <= k else 0), ('own_weight', n / len(cohort) / k if ownr[p] <= k else 0)]:
                assert abs(r[key] - val) < 1e-14
    report = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'passed': True,
              'formation_freeze_sha256': sha(freeze_path), 'unchanged_prior_audit_sha256': sha(OLD / 'formation_independent_audit.json'),
              'overlapping_target_rows_verified_exactly': checked, 'new_last_month_rows_verified': len(last),
              'all_target_rows': len(actual), 'maximum_new_signal_error': maximum_score_error,
              'payoffs_scored': False,
              'scope': 'Exact unchanged-score/rank/weight comparison with the previously independently reconstructed 251 overlapping formations; direct audited-graph traversal, Python customer aggregation, eligibility, ranks and weights for the final new month. Dates checked against the retained SPY session calendar. Existing historical feature/map sources inherit their prior full raw-source audit. This is not a payoff or vendor-availability audit.'}
    assert checked + len(last) == len(actual) == frozen['target_rows']
    path.write_text(json.dumps(report, indent=2) + '\n'); print(json.dumps(report, indent=2))


if __name__ == '__main__': main()
