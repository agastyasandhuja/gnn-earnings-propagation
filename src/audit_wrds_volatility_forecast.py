"""Independently reconstruct frozen WRDS selections, labels, fits and scores."""
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/wrds_options_20261124'
OUT = ROOT / 'output/wrds_staples_volatility'


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def close(a, b):
    if not math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-10):
        raise AssertionError((a, b))


def rows(path):
    with gzip.open(path, 'rt', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def valid_number(text):
    try:
        value = float(text)
        return value > 0 and math.isfinite(value)
    except (ValueError, TypeError):
        return False


def main():
    frozen = json.loads((OUT / 'frozen_predictions.json').read_text())
    result = json.loads((OUT / 'results.json').read_text())
    for path, expected in frozen['protocol_freeze']['hashes'].items():
        assert sha(ROOT / path) == expected, path
    for path, expected in frozen['implementation_hashes'].items():
        assert sha(ROOT / path) == expected, path
    assert result['frozen_predictions_sha256'] == sha(OUT / 'frozen_predictions.json')
    manifest = json.loads((DATA / 'acquisition_manifest.json').read_text())
    ids = manifest['cohort_secids']
    stock = {(r['secid'], r['date']): r for r in rows(DATA / 'security_prices.csv.gz')}
    assert len(stock) == 50812
    calendar = sorted(d for sid, d in stock if sid == ids['SPY'])
    selections = json.loads((DATA / 'monthly_selection_dates.json').read_text())['dates']
    grouped = defaultdict(list)
    for r in rows(DATA / 'monthly_selection_chains.csv.gz'):
        grouped[(r['secid'], r['date'])].append(r)
    saved = {(e['secid'], e['selection']): e for e in frozen['events']}
    skipped = {(e['secid'], e['selection']): e for e in frozen['skipped']}
    assert not set(saved) & set(skipped)
    assert len(saved) + len(skipped) == len(ids) * len(selections) == 2204
    rebuilt = []
    skip_counts = Counter()
    for ticker, sid in ids.items():
        for date in selections:
            key = sid, date
            current = stock.get(key)
            reason = None
            if not current or not valid_number(current['close']):
                reason = 'missing_positive_selection_close'
            else:
                candidate = defaultdict(lambda: {'C': [], 'P': []})
                for r in grouped[key]:
                    if (r['ss_flag'], r['contract_size'], r['exercise_style'], r['am_settlement']) != ('0', '100', 'A', '0'):
                        continue
                    if not all(valid_number(r[v]) for v in ('strike_price', 'best_bid', 'best_offer', 'impl_volatility', 'cfadj')):
                        continue
                    if float(r['best_bid']) > float(r['best_offer']):
                        continue
                    if r['cp_flag'] not in ('C', 'P'):
                        raise AssertionError('Unknown leg')
                    candidate[(r['exdate'], float(r['strike_price']) / 1000)][r['cp_flag']].append(r)
                structures = []
                for (expiry, strike), legs in candidate.items():
                    if any(len(legs[v]) != 1 for v in ('C', 'P')):
                        continue
                    c, p = legs['C'][0], legs['P'][0]
                    maturity = (dt.date.fromisoformat(expiry)-dt.date.fromisoformat(date)).days
                    assert 45 <= maturity <= 75
                    rank = (abs(maturity-60), abs(strike-float(current['close'])), expiry, strike,
                            int(c['optionid']), int(p['optionid']))
                    structures.append((rank, c, p))
                if not structures:
                    reason = 'no_eligible_paired_structure'
            if reason is None:
                rank, c, p = sorted(structures, key=lambda s: s[0])[0]
                index = calendar.index(date)
                if index < 21 or index+21 >= len(calendar):
                    reason = 'insufficient_calendar_window'
                else:
                    all_days = calendar[index-21:index+22]
                    if any((sid, d) not in stock or not valid_number(stock[(sid, d)]['close']) for d in all_days):
                        reason = 'missing_underlying_session'
            if reason is not None:
                assert skipped[key]['reason'] == reason, key
                skip_counts[reason] += 1
                continue
            history_days = calendar[index-20:index+1]
            future_days = calendar[index+1:index+22]
            history = [math.log1p(float(stock[(sid, d)]['return'])) for d in history_days]
            future = [math.log1p(float(stock[(sid, d)]['return'])) for d in future_days]
            ownvar = statistics.variance(history)*252
            actual = statistics.variance(future)*252
            iv = statistics.mean([float(c['impl_volatility']), float(p['impl_volatility'])])
            e = saved[key]
            assert e['call_optionid'] == c['optionid'] and e['put_optionid'] == p['optionid']
            assert e['call_selection_quote'] == c and e['put_selection_quote'] == p
            assert (e['history_start'], e['history_end'], e['label_start'], e['label_end']) == (history_days[0], date, future_days[0], future_days[-1])
            close(e['future_variance'], actual); close(e['hv21']**2, ownvar); close(e['provider_iv'], iv)
            split = 'test' if date >= '2020-01-01' else 'train' if future_days[-1] <= '2019-12-31' else 'boundary_omitted'
            assert e['split'] == split and e['ticker'] == ticker
            rebuilt.append({**e, 'future_variance': actual, 'hv21': math.sqrt(ownvar), 'provider_iv': iv})
    assert len(rebuilt) == len(saved)
    train = [e for e in rebuilt if e['split'] == 'train' and e['ticker'] != 'SPY']
    test = [e for e in rebuilt if e['split'] == 'test' and e['ticker'] != 'SPY']
    names = ['iv', 'own', 'augmented']
    for name in names:
        def x(e):
            a, b = math.log(e['provider_iv']**2), math.log(e['hv21']**2)
            return [1, a] if name == 'iv' else [1, b] if name == 'own' else [1, a, b]
        X = np.array([x(e) for e in train]); y = np.log([e['future_variance'] for e in train])
        # Normal equations are separate from the scorer's least-squares/SVD implementation.
        beta = np.linalg.solve(X.T @ X, X.T @ y)
        smear = statistics.mean(math.exp(v) for v in y-X@beta)
        for a, b in zip(beta, frozen['models'][name]['coefficients']): close(float(a), b)
        close(smear, frozen['models'][name]['smearing'])
        for e in rebuilt:
            close(math.exp(float(np.dot(x(e), beta)))*smear, e['predictions'][name])
    losses = {}
    for e in rebuilt:
        losses[(e['secid'], e['selection'])] = {}
        for name in names:
            actual, pred = e['future_variance'], e['predictions'][name]
            losses[(e['secid'], e['selection'])][name] = actual/pred-math.log(actual/pred)-1
    def means(events):
        by = defaultdict(lambda: defaultdict(list))
        for e in events:
            for name in names: by[e['ticker']][name].append(losses[(e['secid'], e['selection'])][name])
        return {n: statistics.mean(statistics.mean(v[n]) for v in by.values()) for n in names}
    primary = means(test)
    for name in names: close(primary[name], result['primary_equal_issuer_qlike'][name])
    control = [e for e in rebuilt if e['split'] == 'test' and e['ticker'] == 'SPY']
    for name, value in means(control).items(): close(value, result['spy_control_qlike'][name])
    years = sorted({e['selection'][:4] for e in test})
    for year in years:
        for name, value in means([e for e in test if e['selection'].startswith(year)]).items():
            close(value, result['yearly_qlike'][year][name])
    year_stats = defaultdict(lambda: defaultdict(lambda: [0., 0., 0., 0]))
    for e in test:
        v = year_stats[e['selection'][:4]][e['ticker']]
        for i, name in enumerate(names): v[i] += losses[(e['secid'], e['selection'])][name]
        v[3] += 1
    rng = np.random.default_rng(17); samples = {'iv': [], 'own': []}
    for _ in range(5000):
        draw = [years[i] for i in rng.integers(0, len(years), size=len(years))]
        values = defaultdict(lambda: [0., 0., 0., 0])
        for year in draw:
            for ticker, block in year_stats[year].items():
                for i in range(4): values[ticker][i] += block[i]
        estimates = [statistics.mean(v[i]/v[3] for v in values.values()) for i in range(3)]
        samples['iv'].append(estimates[0]-estimates[2]); samples['own'].append(estimates[1]-estimates[2])
    for name in samples:
        close(sorted(samples[name])[125], result['comparisons'][name]['lower_97_5_one_sided'])
        close(primary[name]-primary['augmented'], result['comparisons'][name]['improvement'])
    gate = len({e['ticker'] for e in test}) >= 15 and len(test) >= 500 and years == [str(y) for y in range(2020, 2026)]
    passed = gate and all(primary[n] > primary['augmented'] and sorted(samples[n])[125] > 0 for n in samples)
    assert result['coverage_gate_pass'] == gate and result['forecast_candidate_screen_pass'] == passed
    assert result['test_n'] == len(test) and result['test_issuers'] == len({e['ticker'] for e in test})
    assert result['skips_by_reason'] == dict(skip_counts)
    audit = {'audited_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'passed': True,
             'rebuilt_events': len(rebuilt), 'rebuilt_skips': len(skipped), 'train_staples': len(train),
             'test_staples': len(test), 'test_issuers': result['test_issuers'],
             'forecast_candidate_screen_reproduced': passed, 'trading_edge_verified': False,
             'results_sha256': sha(OUT / 'results.json'),
             'method': 'Raw independent leg selection; stdlib sample variances; normal-equation regression; issuer/year bootstrap reconstruction. No scorer or selector imports.'}
    (OUT / 'independent_audit.json').write_text(json.dumps(audit, indent=2)+'\n')
    print(json.dumps(audit, indent=2))


if __name__ == '__main__':
    main()
