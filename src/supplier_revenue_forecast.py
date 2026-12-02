"""Frozen small revenue models with source-date filtering and fixed evaluation."""
from collections import defaultdict
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import fmean, median, pstdev

from analysis import solve

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / 'data/acquired/supplier_revenue_forecast_20261128'
OUT = ROOT / 'output/supplier_revenue_forecast_v1'
OWN = ('bias', 'own_growth', 'expected_growth', 'own_source_age')
CUSTOMER = OWN + ('wmt_us_comp_growth', 'wmt_inventory_growth_yoy', 'wmt_gross_margin_change_yoy')
FIT_CUTOFF = '2025-01-01'


def read(path):
    if path.stat().st_size > 8_000_000:
        raise ValueError('Oversized fixed JSON source')
    return json.loads(path.read_text())


def number(value):
    result = float(value)
    if not math.isfinite(result) or abs(result) > 1e15:
        raise ValueError('Invalid source number')
    return result


def positive(value):
    result = number(value)
    if result <= 0:
        raise ValueError('Nonpositive revenue denominator or target')
    return result


def identity(row):
    return row['ticker'], row.get('period_end', row.get('vendor_period', ''))[:7]


def clip(value):
    return min(.5, max(-.5, value))


def inputs_for(target, labels, early, customer):
    decision = target['decision_date']; ticker = target['ticker']
    # Filter clocks and fiscal identity before reading any revenue amount.
    known = [r for r in labels if r['ticker'] == ticker and r['label_known_by_date'] < decision
             and r['issuer_period_end'] < decision and identity(r) != identity(target)]
    history = sorted([r for r in known if identity(r) in early], key=lambda r: (r['label_known_by_date'], r['issuer_period_end']))[-8:]
    corrections = [(positive(r['original_revenue_usd']) - positive(early[identity(r)]['consensus_raw'])) /
                   positive(early[identity(r)]['consensus_raw']) for r in history]
    latest = max(known, key=lambda r: r['issuer_period_end']) if known else None
    growth = None; age = None; previous = None
    if latest:
        prior_key = ticker, str(int(latest['period_end'][:4]) - 1) + latest['period_end'][4:7]
        matches = [r for r in known if identity(r) == prior_key]
        if len(matches) > 1:
            raise ValueError('Ambiguous prior-year own report')
        if matches:
            previous = matches[0]
            growth = positive(latest['original_revenue_usd']) / positive(previous['original_revenue_usd']) - 1
        age = (dt.date.fromisoformat(decision) - dt.date.fromisoformat(latest['label_known_by_date'])).days
    benchmark = early[identity(target)]
    year_ago = benchmark['source_row'].get('year_ago')
    expected = positive(benchmark['consensus_raw']) / positive(year_ago) - 1 if year_ago not in (None, '', '0') else None
    values = dict(bias=median(corrections) if corrections else 0., own_growth=growth,
                  expected_growth=expected, own_source_age=age)
    wf = customer.get(decision, {})
    for field in CUSTOMER[len(OWN):]:
        raw = wf.get(field)
        values[field] = number(raw) if raw not in (None, '') else None
    return dict(values=values, history_keys=[identity(r) for r in history],
                history_known_by=[r['label_known_by_date'] for r in history],
                own_latest_key=identity(latest) if latest else None,
                own_latest_known_by=latest['label_known_by_date'] if latest else None,
                own_prior_key=identity(previous) if previous else None,
                historical_bias_n=len(corrections), benchmark_commit=benchmark['source_commit'],
                benchmark_snapshot=benchmark['snapshot_date'])


def design(values, spec):
    result = [1.]
    for key in spec['fields']:
        missing = values.get(key) is None
        value = spec['median'][key] if missing else number(values[key])
        result += [(value - spec['mean'][key]) / spec['scale'][key], float(missing)]
    return result


def fit(rows, fields):
    spec = dict(fields=list(fields), median={}, mean={}, scale={}, ridge_penalty=10.)
    for key in fields:
        observed = [r['features']['values'][key] for r in rows if r['features']['values'][key] is not None]
        spec['median'][key] = median(observed) if observed else 0.
        filled = [r['features']['values'][key] if r['features']['values'][key] is not None else spec['median'][key] for r in rows]
        spec['mean'][key] = fmean(filled); spec['scale'][key] = pstdev(filled) or 1.
    matrix = [design(r['features']['values'], spec) for r in rows]
    size = len(matrix[0])
    gram = [[sum(x[i] * x[j] for x in matrix) + (10. if i == j and i else 0.)
             for j in range(size)] for i in range(size)]
    rhs = [sum(x[i] * r['training_target'] for x, r in zip(matrix, rows)) for i in range(size)]
    spec['coefficients'] = solve(gram, rhs)
    return spec


def forecast(features, models):
    values = features['values']
    result = dict(consensus=0., median=clip(values['bias']))
    for name, spec in models.items():
        result[name] = clip(sum(a * b for a, b in zip(spec['coefficients'], design(values, spec))))
    return result


def equal_issuer_mae(rows, model):
    by = defaultdict(list)
    for r in rows:
        by[r['ticker']].append(abs(r['predictions'][model] - r['actual_residual']))
    return fmean(fmean(v) for v in by.values())


def comparison(rows, left, right):
    groups = {d: [r for r in rows if r['decision_date'] == d] for d in sorted({r['decision_date'] for r in rows})}
    dates = sorted(groups); rng = random.Random(17); draws = []
    for _ in range(5000):
        sample = [r for d in rng.choices(dates, k=len(dates)) for r in groups[d]]
        draws.append(equal_issuer_mae(sample, right) - equal_issuer_mae(sample, left))
    draws.sort(); better = equal_issuer_mae(rows, right) - equal_issuer_mae(rows, left)
    baseline = equal_issuer_mae(rows, right)
    by_year = {year: equal_issuer_mae([r for r in rows if r['decision_date'][:4] == year], right) -
               equal_issuer_mae([r for r in rows if r['decision_date'][:4] == year], left)
               for year in sorted({r['decision_date'][:4] for r in rows})}
    lower = draws[int(5000 * (.05 / 3))]
    return dict(n=len(rows), announcement_groups=len(dates), paired_mae_improvement=better,
                relative_improvement=better / baseline if baseline else None,
                descriptive_one_sided_983333_lower=lower, by_decision_year=by_year,
                numerical_screen=baseline > 0 and better / baseline >= .01 and lower > 0 and all(v > 0 for v in by_year.values()))


def main():
    freeze = read(CONTROL / 'pre_fit_freeze.json')
    for name, want in freeze['hashes'].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest() != want:
            raise ValueError('Frozen revenue experiment input changed')
    labels = read(ROOT / 'output/supplier_quarterly_revenue_release_bridge_v2/complete_132_revenue_label_panel.json')['labels']
    benchmarks = read(ROOT / 'output/supplier_revenue_sources_v2/benchmark_matches_exact_window.json')['rows']
    early = {identity(r): r for r in benchmarks if r['role'] == 'pre_customer' and r['state'] == 'matched_dated_exact_period_consensus'}
    late = {identity(r): r for r in benchmarks if r['role'] == 'pre_supplier' and r['state'] == 'matched_dated_exact_period_consensus'}
    with (ROOT / 'data/ecosystems/staples/fundamentals/walmart_operating_features.csv').open() as stream:
        customer = {r['decision_date']: r for r in csv.DictReader(stream)}
    training = []; planned = []; exclusions = []
    for label in labels:
        key = identity(label)
        if label['reported_date'] <= label['decision_date'] or label['label_known_by_date'] < label['reported_date']:
            raise ValueError('Invalid target/report source clock')
        if key not in early:
            exclusions.append(dict(ticker=label['ticker'], period=label['period_end'], decision_date=label['decision_date'], reason='no_fresh_pre_customer_benchmark'))
            continue
        metadata = {k: label[k] for k in ['ticker', 'period_end', 'decision_date', 'reported_date', 'label_known_by_date']}
        features = inputs_for(metadata, labels, early, customer)
        row = dict(metadata, features=features, pre_customer_consensus=early[key]['consensus_raw'])
        if label['decision_date'] < FIT_CUTOFF and label['label_known_by_date'] < FIT_CUTOFF:
            row['training_target'] = (positive(label['original_revenue_usd']) - positive(row['pre_customer_consensus'])) / positive(row['pre_customer_consensus'])
            training.append(row)
        elif label['decision_date'] >= FIT_CUTOFF:
            planned.append(row)
    if len(training) < 30 or len({r['ticker'] for r in training}) < 5 or len(planned) != 42 or len({r['ticker'] for r in planned}) != 6:
        raise ValueError('Fixed training/evaluation coverage gate failed')
    models = dict(own=fit(training, OWN), customer=fit(training, CUSTOMER))
    predictions = [dict(row, predictions=forecast(row['features'], models)) for row in planned]
    OUT.mkdir(exist_ok=False)
    (OUT / 'models_and_training.json').write_text(json.dumps(dict(models=models, training=training), indent=2) + '\n')
    (OUT / 'predictions.json').write_text(json.dumps(predictions, indent=2) + '\n')
    # Join each forecast's own target for scoring after saving predictions.
    targets = {identity(r): r for r in labels}; scored = []
    for p in predictions:
        key = identity(p); denominator = positive(p['pre_customer_consensus'])
        actual = positive(targets[key]['original_revenue_usd'])
        row = dict(p, original_revenue_usd=str(targets[key]['original_revenue_usd']),
                   actual_residual=(actual - denominator) / denominator,
                   later_consensus_available=key in late)
        if key in late:
            row['predictions'] = dict(row['predictions'], later_consensus=(positive(late[key]['consensus_raw']) - denominator) / denominator)
            row['later_consensus_raw'] = late[key]['consensus_raw']
        scored.append(row)
    matched = [r for r in scored if r['later_consensus_available']]
    if len(matched) / len(scored) < .9:
        raise ValueError('Later-consensus coverage gate failed; predictions preserved')
    comparisons = dict(vs_own=comparison(scored, 'customer', 'own'),
                       vs_median=comparison(scored, 'customer', 'median'),
                       vs_later_consensus=comparison(matched, 'customer', 'later_consensus'))
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), status='consumed_development_conditional_accounting_diagnostic',
                  training_n=len(training), evaluation_n=len(scored), later_comparison_n=len(matched),
                  full_issuer_equal_normalized_mae={m: equal_issuer_mae(scored, m) for m in ['consensus', 'median', 'own', 'customer']},
                  later_subset_issuer_equal_normalized_mae={m: equal_issuer_mae(matched, m) for m in ['consensus', 'median', 'own', 'customer', 'later_consensus']},
                  comparisons=comparisons, numerical_candidate=all(r['numerical_screen'] for r in comparisons.values()),
                  analyst_accounting_scope_approvals=0, analyst_superiority_verified=False,
                  profitable_trading_edge_verified=False, goal_achieved=False, exclusions=exclusions, scored_rows=scored,
                  limitation='Conditional vendor/issuer target diagnostic; no sealed holdout, analyst accounting certification, prospective forecast or trading test.')
    (OUT / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('scored_rows', 'exclusions')}, indent=2))


if __name__ == '__main__':
    main()
