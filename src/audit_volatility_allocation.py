"""Independent normal-equation fits and explicit-share portfolio reconstruction."""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/volatility_allocation'


def load_prices(symbol):
    obj = json.loads((ROOT / f'data/acquired/etf_history_20261119/{symbol}.json').read_text())['chart']['result'][0]
    return {dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat(): p
            for t, p in zip(obj['timestamp'], obj['indicators']['adjclose'][0]['adjclose'])}


def reconstruct(dates, orders, prices):
    shares = {'SPY': 0., 'BIL': 0.}; cash = 1.; previous = 1.; output = []
    for day in dates:
        old = {s: shares[s]*prices[s][day] for s in shares}
        nav = cash+sum(old.values()); fee = 0.
        if day in orders:
            weights = orders[day]['weights']
            if min(weights.values()) < 0 or abs(sum(weights.values())-1) > 1e-12:
                raise ValueError('Leverage, short or hidden cash target')
            lo, hi = 0., nav
            for _ in range(80):
                mid = (lo+hi)/2
                bill = .001*sum(abs(weights.get(s, 0)*mid-old[s]) for s in shares)
                if mid+bill > nav:
                    hi = mid
                else:
                    lo = mid
            after = (lo+hi)/2
            fee = .001*sum(abs(weights.get(s, 0)*after-old[s]) for s in shares)
            for s in shares:
                shares[s] = weights.get(s, 0)*after/prices[s][day]
            cash = nav-fee-sum(shares[s]*prices[s][day] for s in shares)
            if cash < -1e-12:
                raise ValueError('Borrowed cash')
        final = cash+sum(shares[s]*prices[s][day] for s in shares)
        output.append({'date': day, 'nav': final, 'return': final/previous-1, 'fee': fee})
        previous = final
    return output


def check():
    for path, wanted in json.loads((OUT / 'freeze.json').read_text())['hashes'].items():
        with (ROOT / path).open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != wanted:
                raise ValueError('Frozen source differs')
    p = json.loads((OUT / 'prepared.json').read_text())
    result = json.loads((OUT / 'results.json').read_text())
    engine_rows = json.loads((OUT / 'daily_accounts.json').read_text())
    prices = {s: load_prices(s) for s in ('SPY', 'BIL')}
    calendar = sorted(prices['SPY'])
    c = duckdb.connect(); c.execute("SET memory_limit='512MB'"); c.execute('SET threads=2')
    c.execute('SET autoinstall_known_extensions=false'); c.execute('SET autoload_known_extensions=false')
    for year in range(2010, 2024):
        events = [e for e in p['events'] if e['selection'].startswith(str(year))]
        c.execute('CREATE OR REPLACE TEMP TABLE wanted(day VARCHAR, expiry VARCHAR, strike DOUBLE)')
        c.executemany('INSERT INTO wanted VALUES (?,?,?)', [(e['selection'], e['expiry'], e['strike']) for e in events])
        values = c.execute('''SELECT s."[QUOTE_DATE]", s."[C_IV]", s."[P_IV]" FROM read_parquet(?) s JOIN wanted w
                   ON s."[QUOTE_DATE]"=w.day AND s."[EXPIRE_DATE]"=w.expiry AND s."[STRIKE]"=w.strike''',
                   [str(ROOT / f'data/acquired/options_extended_feasibility_20261119/parquet/spy_eod_{year}.parquet')]).fetchall()
        by_day = {d: (a+b)/2 for d, a, b in values}
        if len(values) != len(events):
            raise ValueError('Missing or duplicate source predictor')
        for e in events:
            if abs(by_day[e['selection']]-e['provider_iv']) > 1e-12:
                raise ValueError('IV source differs')
    features = {}; outcomes = {}
    for e in p['events']:
        i = calendar.index(e['selection'])
        future = [math.log(prices['SPY'][calendar[j]]/prices['SPY'][calendar[j-1]]) for j in range(i+1, i+22)]
        history = [math.log(prices['SPY'][calendar[j]]/prices['SPY'][calendar[j-1]]) for j in range(i-20, i+1)]
        def variance(x):
            mean = sum(x)/21
            return sum((r-mean)**2 for r in x)/20*252
        actual = variance(future); own = variance(history)
        if abs(actual-e['future_variance']) > 1e-12 or abs(own-e['hv21']**2) > 1e-12 or calendar[i+21] != e['label_end']:
            raise ValueError('Target, lagged feature or label date differs')
        if e['selection'][:4] <= '2016' and e['label_end'] > '2016-12-31':
            raise ValueError('Future target in training')
        features[e['selection']] = (math.log(e['provider_iv']**2), math.log(own))
        outcomes[e['selection']] = actual
    training = [e for e in p['events'] if e['selection'][:4] <= '2016']
    predictions = {e['selection']: {} for e in p['events']}
    coefficient_error = 0.
    for name in ('iv', 'own', 'augmented'):
        def x(day):
            iv, own = features[day]
            return [1, iv] if name == 'iv' else [1, own] if name == 'own' else [1, iv, own]
        design = np.array([x(e['selection']) for e in training]); y = np.log([outcomes[e['selection']] for e in training])
        beta = np.linalg.solve(design.T@design, design.T@y)
        smear = float(np.mean(np.exp(y-design@beta)))
        coefficient_error = max(coefficient_error, float(np.max(abs(beta-p['models'][name]['coefficients']))))
        if coefficient_error > 1e-10 or abs(smear-p['models'][name]['smearing']) > 1e-10:
            raise ValueError('Independent fitted model differs')
        for e in p['events']:
            prediction = math.exp(float(np.dot(x(e['selection']), beta)))*smear
            predictions[e['selection']][name] = prediction
            if abs(prediction-p['forecasts'][e['selection']][name]) > 1e-10:
                raise ValueError('Variance forecast differs')
    train_dates = [d for d in calendar if '2010' <= d[:4] <= '2016']
    target_risk = p['primary_training_volatility']
    for name in ('augmented', 'iv', 'own', 'static'):
        orders = {train_dates[0]: {'weights': {'BIL': 1}}}
        for e in training:
            base = 1 if name == 'static' else min(1, .1/math.sqrt(predictions[e['selection']][name]))
            w = min(1, p['scalars'][name]*base)
            orders[e['entry']] = {'weights': {'SPY': w, 'BIL': 1-w}}
        rows = reconstruct(train_dates, orders, prices)
        risk = float(np.std([r['return'] for r in rows], ddof=1)*math.sqrt(252))
        if abs(risk-target_risk) > 1e-7:
            raise ValueError('Training risk match differs')
    reports = {}
    test = [e for e in p['events'] if e['selection'][:4] >= '2017']
    for name, orders in p['test_orders'].items():
        for day, order in orders.items():
            j = calendar.index(day)
            if order['signal_date'] != calendar[j-1]:
                raise ValueError('Order uses future or same-session decision')
            if order['feature_date'] is not None:
                if order['feature_date'] != calendar[j-2]:
                    raise ValueError('Feature not two sessions old')
                base = 1 if name == 'static' else min(1, .1/math.sqrt(predictions[order['feature_date']][name]))
                expected = min(1, p['scalars'][name]*base)
                if abs(expected-order['weights']['SPY']) > 1e-10:
                    raise ValueError('Target uses different model or scalar')
        rebuilt = reconstruct(p['test_dates'], orders, prices)
        source = engine_rows[name]
        if len(rebuilt) != len(source):
            raise ValueError('Daily coverage differs')
        err = max(abs(a['nav']-b['nav']) for a, b in zip(rebuilt, source))
        fee_error = abs(sum(r['fee'] for r in rebuilt)-sum(r['cost'] for r in source))
        if err > 1e-10 or fee_error > 1e-10:
            raise ValueError('Independent share accounting differs')
        reports[name] = {'sessions': len(rebuilt), 'max_nav_error': err, 'fee_error': fee_error, 'final_nav': rebuilt[-1]['nav']}
    # Independent whole-year loss bootstrap and contiguous block-sum return inference.
    annual_loss = {}
    for name in ('iv', 'own', 'augmented'):
        annual_loss[name] = []
        for year in range(2017, 2024):
            scores = []
            for e in test:
                if e['selection'].startswith(str(year)):
                    ratio = outcomes[e['selection']]/predictions[e['selection']][name]
                    scores.append(ratio-math.log(ratio)-1)
            annual_loss[name].append(sum(scores)/len(scores))
    for name in ('iv', 'own'):
        difference = np.array(annual_loss[name])-annual_loss['augmented']
        samples = np.random.default_rng(17).integers(0, 7, (5000, 7))
        lower = float(np.quantile(difference[samples].mean(axis=1), .025))
        if abs(lower-result['forecast_comparisons'][name]['one_sided_97_5_lower']) > 1e-10:
            raise ValueError('Forecast inference differs')
    def monthly(values):
        ends = {}
        for r in values:
            ends[r['date'][:7]] = r['nav']
        nav = np.array([1., *ends.values()])
        return nav[1:]/nav[:-1]-1
    for name in ('iv', 'own', 'static'):
        differences = monthly(engine_rows['augmented'])-monthly(engine_rows[name])
        blocks = np.convolve(differences, np.ones(12), mode='valid')
        indices = np.random.default_rng(17).integers(0, len(blocks), (5000, 7))
        lower = float(np.quantile(blocks[indices].sum(axis=1)/len(differences)*12, .05/3))
        if abs(lower-result['allocation_comparisons'][name]['one_sided_lower']) > 1e-10:
            raise ValueError('Allocation inference differs')
    return {'passed': True, 'method': 'No forecast/portfolio implementation imports; original Parquet IV, manual variances, normal-equation fits, bisection share orders, independent resampling.',
            'train_n': len(training), 'test_n': len(test), 'max_coefficient_error': coefficient_error,
            'accounts': reports, 'training_risk_matching_and_time_guards_passed': True, 'trading_goal_achieved': False}


if __name__ == '__main__':
    report = check()
    (OUT / 'independent_audit.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
