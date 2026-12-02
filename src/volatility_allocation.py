"""Fixed log-variance forecast and unlevered allocation experiment."""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import numpy as np

if __package__:
    from .rotation_engine import simulate, performance
    from .volatility_options_pilot import stock_prices
else:
    from rotation_engine import simulate, performance
    from volatility_options_pilot import stock_prices

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/volatility_allocation'
DATA = ROOT / 'data/acquired/volatility_allocation_20261119'
PROTOCOL = ROOT / 'docs/protocol-volatility-allocation.md'
FILES = {'SPY': ROOT / 'data/acquired/etf_history_20261119/SPY.json',
         'BIL': ROOT / 'data/acquired/etf_history_20261119/BIL.json'}
NAMES = ('iv', 'own', 'augmented')


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def vector(event, name):
    iv = math.log(event['provider_iv']**2)
    own = math.log(event['hv21']**2)
    return [1., iv] if name == 'iv' else [1., own] if name == 'own' else [1., iv, own]


def fit(events, name, cutoff='2016-12-31'):
    if any(e['label_end'] > cutoff for e in events):
        raise ValueError('Training label not available by cutoff')
    x = np.array([vector(e, name) for e in events])
    y = np.log([e['future_variance'] for e in events])
    beta, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    if rank != x.shape[1]:
        raise ValueError('Rank-deficient model')
    smear = float(np.exp(y-x@beta).mean())
    return {'model': name, 'coefficients': beta.tolist(), 'smearing': smear,
            'train_n': len(events), 'label_cutoff': cutoff}


def predict(model, event):
    result = math.exp(float(np.dot(vector(event, model['model']), model['coefficients'])))*model['smearing']
    if not math.isfinite(result) or result <= 0:
        raise ValueError('Invalid predicted variance')
    return result


def build_orders(events, forecasts, name, scalar, calendar, dates):
    start = dates[0]
    orders = {start: {'signal_date': calendar[calendar.index(start)-1], 'weights': {'BIL': 1.},
                      'feature_date': None, 'reason': 'initialization'}}
    if name == 'cash':
        return orders
    if name == 'spy':
        orders[start]['weights'] = {'SPY': 1.}
        return orders
    for e in events:
        if e['entry'] not in dates:
            continue
        feature_index = calendar.index(e['selection'])
        if e['entry'] != calendar[feature_index+2]:
            raise ValueError('Execution must be two sessions after features')
        decision = calendar[feature_index+1]
        base = 1. if name == 'static' else min(1., .10/math.sqrt(forecasts[e['selection']][name]))
        weight = min(1., scalar*base)
        if not 0 <= weight <= 1:
            raise ValueError('Leverage or negative weight')
        orders[e['entry']] = {'signal_date': decision, 'feature_date': e['selection'],
                             'weights': {'SPY': weight, 'BIL': 1-weight}}
    return orders


def book(events, forecasts, name, scalar, calendar, prices, first, last):
    dates = [d for d in calendar if first <= d[:4] <= last]
    warmup = calendar[calendar.index(dates[0])-1]
    orders = build_orders(events, forecasts, name, scalar, calendar, dates)
    rows = simulate([warmup, *dates], prices, orders, cost_bps=10)[1:]
    return rows, orders


def vol(rows):
    return float(np.std([r['daily_return'] for r in rows], ddof=1)*math.sqrt(252))


def prepare():
    if (OUT / 'freeze.json').exists():
        raise ValueError('Already frozen; preserve first fit')
    OUT.mkdir(exist_ok=True, parents=True)
    original = json.loads((DATA / 'protocol_freeze.json').read_text())
    if sha(PROTOCOL) != original['sha256']:
        raise ValueError('Protocol changed')
    source = ROOT / 'output/extended_options_screen/prepared.json'
    old_freeze = json.loads((ROOT / 'output/extended_options_screen/freeze.json').read_text())
    if sha(source) != old_freeze['hashes'][str(source.relative_to(ROOT))]:
        raise ValueError('Preselected source cohort changed')
    series = {s: stock_prices(path) for s, path in FILES.items()}
    calendar = sorted(series['SPY'])
    prices = {(d, s): series[s][d] for d in calendar if '2009-12-31' <= d <= '2023-12-31' for s in FILES}
    events = []
    for raw in json.loads(source.read_text())['events']:
        if raw['status'] != 'selected':
            continue
        e = dict(raw); i = calendar.index(e['selection'])
        logs = np.array([math.log(series['SPY'][calendar[j]]/series['SPY'][calendar[j-1]]) for j in range(i+1, i+22)])
        e['future_variance'] = float(np.var(logs, ddof=1)*252)
        e['label_end'] = calendar[i+21]
        if e['future_variance'] <= 0 or not math.isfinite(e['future_variance']):
            raise ValueError('Invalid target')
        events.append(e)
    training = [e for e in events if e['selection'][:4] <= '2016']
    test = [e for e in events if e['selection'][:4] >= '2017']
    models = {name: fit(training, name) for name in NAMES}
    forecasts = {e['selection']: {name: predict(model, e) for name, model in models.items()} for e in events}
    primary_rows, _ = book(training, forecasts, 'augmented', 1., calendar, prices, '2010', '2016')
    target = vol(primary_rows)
    calibration = {}
    scalars = {'augmented': 1., 'cash': 1., 'spy': 1.}
    for name in ('iv', 'own', 'static'):
        lo, hi = 0., 1. if name == 'static' else 100.
        low = vol(book(training, forecasts, name, lo, calendar, prices, '2010', '2016')[0])
        high = vol(book(training, forecasts, name, hi, calendar, prices, '2010', '2016')[0])
        if not low <= target <= high:
            raise ValueError('Training risk cannot be matched without leverage')
        for _ in range(40):
            mid = (lo+hi)/2
            got = vol(book(training, forecasts, name, mid, calendar, prices, '2010', '2016')[0])
            if got < target:
                lo = mid
            else:
                hi = mid
        scalar = (lo+hi)/2
        realized = vol(book(training, forecasts, name, scalar, calendar, prices, '2010', '2016')[0])
        if abs(realized-target) > 1e-7:
            raise ValueError('Calibration residual too large')
        scalars[name] = scalar
        calibration[name] = {'scalar': scalar, 'training_daily_volatility': realized, 'target': target}
    # Generate test orders only; no test allocation NAV or loss is computed here.
    test_dates = [d for d in calendar if '2017' <= d[:4] <= '2023']
    test_orders = {name: build_orders(test, forecasts, name, scalar, calendar, test_dates)
                   for name, scalar in scalars.items()}
    prepared = {'events': events, 'models': models, 'forecasts': forecasts, 'scalars': scalars,
                'calibration': calibration, 'primary_training_volatility': target, 'test_orders': test_orders,
                'test_dates': test_dates, 'prior_market_outcomes_already_exposed': True}
    path = OUT / 'prepared.json'
    path.write_text(json.dumps(prepared, indent=2))
    inputs = [PROTOCOL, Path(__file__), ROOT / 'src/rotation_engine.py', ROOT / 'src/volatility_options_pilot.py',
              source, path, *FILES.values()]
    (OUT / 'freeze.json').write_text(json.dumps({'frozen_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'hashes': {str(p.relative_to(ROOT)): sha(p) for p in inputs}, 'test_losses_or_allocation_performance_inspected': False}, indent=2))
    print(json.dumps({'train_n': len(training), 'test_n': len(test), 'models': models, 'calibration': calibration}, indent=2))


def monthly(rows):
    endpoints = {}
    for row in rows:
        endpoints[row['date'][:7]] = row['nav']
    values = np.array([1., *endpoints.values()])
    return values[1:]/values[:-1]-1


def paired_blocks(a, b, lower):
    difference = a-b; n = len(difference); rng = np.random.default_rng(17)
    draws = []
    for _ in range(5000):
        starts = rng.integers(0, n-12+1, math.ceil(n/12))
        sample = np.concatenate([difference[j:j+12] for j in starts])[:n]
        draws.append(float(sample.mean()*12))
    return {'annual_arithmetic_excess': float(difference.mean()*12),
            'one_sided_lower': float(np.quantile(draws, lower)), 'lower_quantile': lower,
            'block_months': 12, 'resamples': 5000, 'seed': 17}


def evaluate():
    if (OUT / 'results.json').exists():
        raise ValueError('Already evaluated; preserve first outcome')
    for file, expected in json.loads((OUT / 'freeze.json').read_text())['hashes'].items():
        if sha(ROOT / file) != expected:
            raise ValueError('Frozen input differs')
    p = json.loads((OUT / 'prepared.json').read_text())
    test = [e for e in p['events'] if e['selection'][:4] >= '2017']
    losses = {}; forecast_summary = {}
    for name in NAMES:
        actual = np.array([e['future_variance'] for e in test])
        predicted = np.array([p['forecasts'][e['selection']][name] for e in test])
        ratio = actual/predicted
        loss = ratio-np.log(ratio)-1
        annual = [float(np.mean([loss[i] for i, e in enumerate(test) if e['selection'].startswith(str(year))])) for year in range(2017, 2024)]
        losses[name] = np.array(annual)
        forecast_summary[name] = {'equal_year_qlike': float(np.mean(annual)), 'annual_qlike': annual,
              'variance_rmse': float(np.sqrt(np.mean((actual-predicted)**2))),
              'volatility_mae': float(np.mean(abs(np.sqrt(actual)-np.sqrt(predicted))))}
    forecast_comparisons = {}
    for name in ('iv', 'own'):
        dif = losses[name]-losses['augmented']
        sample = np.random.default_rng(17).integers(0, 7, (5000, 7))
        means = dif[sample].mean(axis=1)
        forecast_comparisons[name] = {'mean_qlike_improvement': float(dif.mean()),
                                      'one_sided_97_5_lower': float(np.quantile(means, .025))}
    series = {s: stock_prices(path) for s, path in FILES.items()}
    calendar = sorted(series['SPY']); dates = p['test_dates']; warmup = calendar[calendar.index(dates[0])-1]
    prices = {(d, s): series[s][d] for d in calendar if '2009-12-31' <= d <= '2023-12-31' for s in FILES}
    rows = {name: simulate([warmup, *dates], prices, orders, cost_bps=10)[1:] for name, orders in p['test_orders'].items()}
    cash_returns = np.array([r['daily_return'] for r in rows['cash']])
    summaries = {}
    for name, values in rows.items():
        stats = performance(values)
        excess = np.array([r['daily_return'] for r in values])-cash_returns
        sd = float(np.std(excess, ddof=1))
        stats.update(cash_excess_sharpe=float(excess.mean()/sd*math.sqrt(252)) if sd > 1e-15 else None,
                     fees_per_initial_dollar=sum(r['cost'] for r in values),
                     average_equity_exposure=float(np.mean([r['risky_exposure'] for r in values])))
        summaries[name] = stats
    comparisons = {name: paired_blocks(monthly(rows['augmented']), monthly(rows[name]), .05/3) for name in ('iv', 'own', 'static')}
    forecast_pass = all(x['one_sided_97_5_lower'] > 0 for x in forecast_comparisons.values())
    candidate = all(comparisons[name]['one_sided_lower'] > 0
                    and summaries['augmented']['cagr'] > summaries[name]['cagr']
                    and summaries['augmented']['cash_excess_sharpe'] > summaries[name]['cash_excess_sharpe'] for name in comparisons)
    result = {'forecast_summary': forecast_summary, 'forecast_comparisons': forecast_comparisons,
              'forecast_primary_pass': forecast_pass, 'allocation_summary': summaries, 'allocation_comparisons': comparisons,
              'numerical_trading_candidate': candidate, 'trading_goal_achieved': False,
              'scope': 'Chronological historical test, previously exposed market history, assumed close fills and costs.'}
    (OUT / 'results.json').write_text(json.dumps(result, indent=2))
    (OUT / 'daily_accounts.json').write_text(json.dumps(rows))
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('prepare', 'evaluate'))
    args = parser.parse_args()
    prepare() if args.phase == 'prepare' else evaluate()
