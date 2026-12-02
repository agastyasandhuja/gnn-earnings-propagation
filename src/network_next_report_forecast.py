"""Fixed nested forecast test; no trading evaluation or parameter search."""
import datetime as dt
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/network_next_report_growth_v1'
FREEZE = ROOT / 'data/acquired/network_next_report_growth_20261126/implementation_pre_score_freeze.json'
BASE_FEATURES = ('own_growth', 'industry_growth', 'own_price', 'customer_price')
BASELINES = ('ols', 'zero', 'persistence', 'industry')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fit(rows, augmented=False, label='target_growth'):
    fields = BASE_FEATURES + (('customer_growth',) if augmented else ())
    values = np.array([[r[k] for k in fields] for r in rows], dtype=float)
    y = np.array([r[label] for r in rows], dtype=float)
    if not len(rows) or not np.isfinite(values).all() or not np.isfinite(y).all():
        raise ValueError('Empty/nonfinite training sample')
    mean, scale = values.mean(axis=0), values.std(axis=0)
    scale[scale == 0] = 1.
    sectors = sorted({r['sector'] for r in rows})[1:]
    indicators = np.array([[float(r['sector'] == s) for s in sectors] for r in rows]).reshape(len(rows), len(sectors))
    x = np.column_stack([np.ones(len(rows)), (values - mean) / scale, indicators])
    beta, _, rank, _ = np.linalg.lstsq(x, y, rcond=1e-12)
    return dict(fields=list(fields), mean=mean.tolist(), scale=scale.tolist(), sectors=sectors,
                beta=beta.tolist(), rank=int(rank), columns=x.shape[1], training_rows=len(rows), label=label)


def predict(model, rows, clip=True):
    values = np.array([[r[k] for k in model['fields']] for r in rows], dtype=float)
    indicators = np.array([[float(r['sector'] == s) for s in model['sectors']] for r in rows]).reshape(len(rows), len(model['sectors']))
    x = np.column_stack([np.ones(len(rows)), (values - model['mean']) / model['scale'], indicators])
    result = x @ np.array(model['beta'])
    if not np.isfinite(result).all():
        raise ValueError('Nonfinite predictions')
    return np.clip(result, -1, 1) if clip else result


def issuer_weights(rows):
    counts = Counter(r['cik'] for r in rows)
    return np.array([1 / (len(counts) * counts[r['cik']]) for r in rows])


def quarter(value):
    date = dt.date.fromisoformat(value)
    return date.year * 4 + (date.month - 1) // 3


def draws(quarters):
    rng = np.random.default_rng(17)
    result = np.empty((5000, quarters), dtype=np.int16)
    for index in range(5000):
        values = []
        while len(values) < quarters:
            start = int(rng.integers(0, quarters - 3))
            values.extend(range(start, start + 4))
        result[index] = values[:quarters]
    return result


def correlation(a, b):
    if np.std(a) == 0 or np.std(b) == 0:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def phase_split(rows, cutoff, last_date):
    """Targets known by cutoff only; evaluation decisions cannot precede fit."""
    training = [r for r in rows if '2010-01-01' <= r['target_available_date'] <= cutoff]
    evaluation = [r for r in rows if cutoff < r['target_available_date'] <= last_date and r['signal_date'] >= cutoff]
    excluded = sum(cutoff < r['target_available_date'] <= last_date and r['signal_date'] < cutoff for r in rows)
    return training, evaluation, excluded


def evaluate(rows, name, cutoff, last_date, first_year, last_year):
    train, sample, excluded = phase_split(rows, cutoff, last_date)
    if len(train) < 100 or not sample:
        return dict(status='insufficient_training_or_evaluation', training_rows=len(train), evaluation_rows=len(sample)), []
    baseline, augmented = fit(train), fit(train, True)
    residualizer = fit(train, label='customer_growth')
    y = np.array([r['target_growth'] for r in sample])
    predictions = dict(augmented=predict(augmented, sample), ols=predict(baseline, sample),
                       zero=np.zeros(len(sample)), persistence=np.clip([r['own_growth'] for r in sample], -1, 1),
                       industry=np.clip([r['industry_growth'] for r in sample], -1, 1))
    weights = issuer_weights(sample)
    metrics = {}
    for mode, prediction in predictions.items():
        error = y - prediction
        metrics[mode] = dict(issuer_equal_mse=float(weights @ error**2), issuer_equal_mae=float(weights @ np.abs(error)))
    calendar = list(range(first_year * 4, (last_year + 1) * 4))
    q = np.array([quarter(r['target_available_date']) - calendar[0] for r in sample])
    if q.min() < 0 or q.max() >= len(calendar):
        raise ValueError('Evaluation outside fixed calendar')
    matrix = draws(len(calendar))
    np.save(OUT / (name + '_bootstrap_draws.npy'), matrix, allow_pickle=False)
    q_weight = np.bincount(q, weights=weights, minlength=len(calendar))
    denominator = q_weight[matrix].sum(axis=1)
    if np.any(denominator <= 0):
        raise ValueError('Empty weighted bootstrap draw')
    comparisons = {}
    for mode in BASELINES:
        loss_gain = (y - predictions[mode])**2 - (y - predictions['augmented'])**2
        q_gain = np.bincount(q, weights=weights * loss_gain, minlength=len(calendar))
        simulated = q_gain[matrix].sum(axis=1) / denominator
        base_mse = metrics[mode]['issuer_equal_mse']
        comparisons[mode] = dict(issuer_equal_mse_gain=float(weights @ loss_gain),
                                 relative_mse_improvement=float(weights @ loss_gain) / base_mse if base_mse else None,
                                 lower_one_sided_98_75=float(np.sort(simulated)[62]))
    firms = len({r['cik'] for r in sample})
    populated = len(set(q.tolist()))
    breadth = len(sample) >= 5000 and firms >= 200 and populated >= 20
    passes = (breadth and comparisons['ols']['relative_mse_improvement'] is not None and
              comparisons['ols']['relative_mse_improvement'] >= .01 and
              metrics['augmented']['issuer_equal_mae'] < metrics['ols']['issuer_equal_mae'] and
              all(c['issuer_equal_mse_gain'] > 0 and c['lower_one_sided_98_75'] > 0 for c in comparisons.values()))
    customer = np.array([r['customer_growth'] for r in sample])
    residual_customer = customer - predict(residualizer, sample, clip=False)
    residual_y = y - predict(baseline, sample, clip=False)
    training_sectors = {r['sector'] for r in train}
    result = dict(status='scored', training_rows=len(train), evaluation_rows=len(sample), issuers=firms,
                  populated_calendar_quarters=populated, scheduled_calendar_quarters=len(calendar),
                  excluded_decisions_before_fit_cutoff=excluded, cutoff=cutoff, last_target_date=last_date,
                  metrics=metrics, comparisons=comparisons, breadth_pass=breadth,
                  primary_style_candidate_screen_pass=bool(passes),
                  descriptive_raw_correlation=correlation(customer, y),
                  descriptive_train_controlled_residual_correlation=correlation(residual_customer, residual_y),
                  baseline_model=baseline, augmented_model=augmented,
                  bootstrap_draws_sha256=sha(OUT / (name + '_bootstrap_draws.npy')),
                  unseen_evaluation_sector_rows=sum(r['sector'] not in training_sectors for r in sample))
    output = []
    for index, row in enumerate(sample):
        output.append(dict(event_id=row['event_id'], cik=row['cik'], signal_date=row['signal_date'],
                           target_period_end=row['target_period_end'], target_available_date=row['target_available_date'],
                           target_growth=float(y[index]), weight=float(weights[index]),
                           **{mode: float(value[index]) for mode, value in predictions.items()}))
    return result, output


def main():
    for name, value in json.loads(FREEZE.read_text())['hashes'].items():
        if sha(ROOT / name) != value:
            raise ValueError('Changed pre-score context')
    manifest = json.loads((OUT / 'dataset_manifest.json').read_text())
    if sha(OUT / 'events.jsonl.gz') != manifest['events_sha256']:
        raise ValueError('Dataset changed')
    if (OUT / 'forecast_results.json').exists():
        raise ValueError('Preserve the first fixed forecast result')
    with gzip.open(OUT / 'events.jsonl.gz', 'rt') as stream:
        rows = [r for r in map(json.loads, stream) if r['status'] == 'usable']
    natural = [(r['cik'], r['target_period_end']) for r in rows]
    if len(natural) != len(set(natural)):
        raise ValueError('Duplicate issuer/future-quarter label')
    if any(not (r['signal_date'] < r['target_period_end'] < r['target_available_date']) or
           not np.isfinite(r['target_growth']) or abs(r['target_growth']) > 1 for r in rows):
        raise ValueError('Invalid target chronology/value')
    # Bind the actual prepared sample and code before any fit or score.
    (OUT / 'evaluation_inputs_freeze.json').write_text(json.dumps(dict(
        at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), scores_calculated=False,
        hashes={str(p.relative_to(ROOT)): sha(p) for p in [Path(__file__), FREEZE, OUT / 'dataset_manifest.json', OUT / 'events.jsonl.gz']}
    ), indent=2) + '\n')
    results = {}
    for name, cutoff, end, first, last in [('stability', '2012-12-31', '2018-12-31', 2013, 2018),
                                           ('primary', '2018-12-31', '2025-12-31', 2019, 2025)]:
        results[name], predictions = evaluate(rows, name, cutoff, end, first, last)
        with gzip.open(OUT / (name + '_predictions.jsonl.gz'), 'wt') as stream:
            for row in predictions:
                stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), phases=results,
                  numpy_version=np.__version__, no_parameter_or_sector_search=True,
                  analyst_consensus_compared=False, dollar_eps_forecast_validated=False,
                  profitable_trading_edge_verified=False,
                  scope='Fixed retrospective next-reported-quarter bounded EPS-growth information test; not analyst-beating dollar EPS, a trained GNN, prospective confirmation or trading alpha.')
    (OUT / 'forecast_results.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({name: {k: v for k, v in phase.items() if k not in ('baseline_model', 'augmented_model')}
                      for name, phase in results.items()}, indent=2))


if __name__ == '__main__':
    main()
