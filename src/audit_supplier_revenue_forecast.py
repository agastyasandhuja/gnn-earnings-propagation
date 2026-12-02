"""Independent SQL features and NumPy least-squares replay; no model imports."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import random
import sqlite3
from statistics import median

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/supplier_revenue_forecast_v1'


def load(name):
    return json.loads((ROOT / name).read_text())


def main():
    freeze = load('data/acquired/supplier_revenue_forecast_20261128/pre_fit_freeze.json')
    for name, want in freeze['hashes'].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == want
    labels = load('output/supplier_quarterly_revenue_release_bridge_v2/complete_132_revenue_label_panel.json')['labels']
    quotes = load('output/supplier_revenue_sources_v2/benchmark_matches_exact_window.json')['rows']
    early = {(q['ticker'], q['vendor_period']): q for q in quotes if q['role'] == 'pre_customer' and q['state'] == 'matched_dated_exact_period_consensus'}
    late = {(q['ticker'], q['vendor_period']): q for q in quotes if q['role'] == 'pre_supplier' and q['state'] == 'matched_dated_exact_period_consensus'}
    with (ROOT / 'data/ecosystems/staples/fundamentals/walmart_operating_features.csv').open() as stream:
        customer = {r['decision_date']: r for r in csv.DictReader(stream)}
    db = sqlite3.connect(':memory:')
    db.executescript('CREATE TABLE labels(ticker TEXT,period TEXT,known TEXT,ended TEXT,revenue REAL);CREATE TABLE early(ticker TEXT,period TEXT,consensus REAL);')
    db.executemany('INSERT INTO labels VALUES(?,?,?,?,?)', [(r['ticker'], r['period_end'][:7], r['label_known_by_date'], r['issuer_period_end'], float(r['original_revenue_usd'])) for r in labels])
    db.executemany('INSERT INTO early VALUES(?,?,?)', [(t, p, float(q['consensus_raw'])) for (t, p), q in early.items()])
    saved = load('output/supplier_revenue_forecast_v1/models_and_training.json')
    predictions = load('output/supplier_revenue_forecast_v1/predictions.json')
    result = load('output/supplier_revenue_forecast_v1/results.json')
    intended_training = {(r['ticker'], r['period_end'][:7]) for r in labels if r['decision_date'] < '2025-01-01' and r['label_known_by_date'] < '2025-01-01' and (r['ticker'], r['period_end'][:7]) in early}
    assert intended_training == {(r['ticker'], r['period_end'][:7]) for r in saved['training']}
    assert len(saved['training']) == 81 and len(predictions) == 42
    fields = ('bias', 'own_growth', 'expected_growth', 'own_source_age', 'wmt_us_comp_growth', 'wmt_inventory_growth_yoy', 'wmt_gross_margin_change_yoy')
    feature_values = []; feature_comparisons = 0
    for row in saved['training'] + predictions:
        ticker = row['ticker']; period = row['period_end'][:7]; decision = row['decision_date']
        history = db.execute('SELECT l.revenue,e.consensus FROM labels l JOIN early e ON e.ticker=l.ticker AND e.period=l.period WHERE l.ticker=? AND l.known<? AND l.ended<? AND l.period<>? ORDER BY l.known DESC,l.ended DESC LIMIT 8', (ticker, decision, decision, period)).fetchall()
        bias = median([(a - b) / b for a, b in history]) if history else 0.
        latest = db.execute('SELECT period,known,revenue FROM labels WHERE ticker=? AND known<? AND ended<? AND period<>? ORDER BY ended DESC LIMIT 1', (ticker, decision, decision, period)).fetchone()
        growth = None; age = None
        if latest:
            prior_period = str(int(latest[0][:4]) - 1) + latest[0][4:7]
            prior = db.execute('SELECT revenue FROM labels WHERE ticker=? AND period=? AND known<? AND ended<?', (ticker, prior_period, decision, decision)).fetchall()
            assert len(prior) <= 1
            growth = latest[2] / prior[0][0] - 1 if prior else None
            age = (dt.date.fromisoformat(decision) - dt.date.fromisoformat(latest[1])).days
        quote = early[ticker, period]; year_ago = quote['source_row'].get('year_ago')
        expected = float(quote['consensus_raw']) / float(year_ago) - 1 if year_ago not in (None, '', '0') else None
        values = [bias, growth, expected, age]
        for field in fields[4:]:
            raw = customer[decision].get(field)
            values.append(float(raw) if raw not in (None, '') else None)
        for field, value in zip(fields, values):
            source = row['features']['values'][field]
            assert (source is None and value is None) or (source is not None and value is not None and abs(source - value) < 1e-13)
            feature_comparisons += 1
        assert all(day < decision for day in row['features']['history_known_by'])
        feature_values.append(values)
    feature_values = np.array([[np.nan if v is None else v for v in r] for r in feature_values], dtype=np.float64)
    train_n = len(saved['training']); targets = {(r['ticker'], r['period_end'][:7]): r for r in labels}
    y = np.array([(float(targets[r['ticker'], r['period_end'][:7]]['original_revenue_usd']) - float(early[r['ticker'], r['period_end'][:7]]['consensus_raw'])) / float(early[r['ticker'], r['period_end'][:7]]['consensus_raw']) for r in saved['training']])
    replay = {}; coefficient_checks = 0; max_prediction_difference = 0.
    for name, width in [('own', 4), ('customer', 7)]:
        raw = feature_values[:, :width]; training = raw[:train_n]; missing = np.isnan(raw)
        medians = np.array([np.nanmedian(training[:, i]) if not np.all(np.isnan(training[:, i])) else 0. for i in range(width)])
        filled = np.where(missing, medians, raw); mean = np.mean(filled[:train_n], axis=0); scale = np.std(filled[:train_n], axis=0); scale[scale == 0] = 1
        normalized = (filled - mean) / scale
        matrix = np.column_stack([np.ones(len(raw))] + [v for i in range(width) for v in [normalized[:, i], missing[:, i].astype(float)]])
        penalty = np.diag([0.] + [np.sqrt(10.)] * (matrix.shape[1] - 1))
        coefficient = np.linalg.lstsq(np.vstack([matrix[:train_n], penalty]), np.concatenate([y, np.zeros(matrix.shape[1])]), rcond=None)[0]
        assert np.max(np.abs(coefficient - np.array(saved['models'][name]['coefficients']))) < 1e-12
        coefficient_checks += len(coefficient)
        replay[name] = np.clip(matrix[train_n:] @ coefficient, -.5, .5)
    scored = []
    for i, p in enumerate(predictions):
        key = p['ticker'], p['period_end'][:7]; base = float(early[key]['consensus_raw'])
        truth = (float(targets[key]['original_revenue_usd']) - base) / base
        estimates = dict(consensus=0., median=float(np.clip(feature_values[train_n + i, 0], -.5, .5)), own=float(replay['own'][i]), customer=float(replay['customer'][i]))
        for name, estimate in estimates.items():
            delta = abs(estimate - p['predictions'][name]); max_prediction_difference = max(max_prediction_difference, delta); assert delta < 1e-12
        if key in late:
            estimates['later_consensus'] = (float(late[key]['consensus_raw']) - base) / base
        scored.append(dict(ticker=key[0], date=p['decision_date'], truth=truth, estimates=estimates))

    def loss(rows, model):
        return float(np.mean([np.mean([abs(r['estimates'][model] - r['truth']) for r in rows if r['ticker'] == ticker]) for ticker in sorted({r['ticker'] for r in rows})]))

    for name, want in result['full_issuer_equal_normalized_mae'].items():
        assert abs(loss(scored, name) - want) < 1e-12
    matched = [r for r in scored if 'later_consensus' in r['estimates']]
    assert len(matched) == 40
    for name, want in result['later_subset_issuer_equal_normalized_mae'].items():
        assert abs(loss(matched, name) - want) < 1e-12
    for key, baseline, rows in [('vs_own', 'own', scored), ('vs_median', 'median', scored), ('vs_later_consensus', 'later_consensus', matched)]:
        comparison = result['comparisons'][key]
        improve = loss(rows, baseline) - loss(rows, 'customer')
        assert abs(improve - comparison['paired_mae_improvement']) < 1e-12
        dates = sorted({r['date'] for r in rows}); rng = random.Random(17); draws = []
        for _ in range(5000):
            sample = [r for day in rng.choices(dates, k=len(dates)) for r in rows if r['date'] == day]
            draws.append(loss(sample, baseline) - loss(sample, 'customer'))
        lower = sorted(draws)[83]
        assert abs(lower - comparison['descriptive_one_sided_983333_lower']) < 1e-12
        assert improve < 0 and comparison['numerical_screen'] is False
    assert result['numerical_candidate'] is False and result['goal_achieved'] is False
    receipt = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), passed=True,
                   no_production_model_imports=True, independent_SQL_feature_checks=feature_comparisons,
                   independent_augmented_least_squares_coefficients=coefficient_checks,
                   predictions_replayed=42 * 4, max_prediction_difference=max_prediction_difference,
                   full_and_matched_losses_replayed=True, all_three_fixed_bootstraps_replayed=True,
                   unchanged_negative_candidate_decision=True, analyst_accounting_scope_approved=False,
                   profitable_edge_verified=False)
    (OUT / 'independent_audit.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
