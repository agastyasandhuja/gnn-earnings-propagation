"""Offline, fixed WRDS staples volatility forecast comparison; no order execution."""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from volatility_allocation import fit, predict

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/wrds_options_20261124'
OUT = ROOT / 'output/wrds_staples_volatility'
NAMES = ('iv', 'own', 'augmented')


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read_gzip(path, max_rows, max_bytes):
    # Licensed source text stays data: no shell, pickle, credentials or remote code.
    with gzip.open(path, 'rb') as f:
        raw = f.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError('Decompressed input exceeds fixed safety limit')
    lines = raw.decode('utf-8-sig').splitlines()
    reader = csv.DictReader(lines)
    if len(reader.fieldnames) != len(set(reader.fieldnames)):
        raise ValueError('Duplicate CSV header')
    rows = list(reader)
    if len(rows) > max_rows:
        raise ValueError('Input row limit exceeded')
    return rows


def positive(value):
    try:
        x = float(value)
    except (ValueError, TypeError):
        return False
    return math.isfinite(x) and x > 0


def select_pair(rows, close, date):
    pairs = defaultdict(lambda: defaultdict(list))
    excluded = Counter()
    for r in rows:
        if not (r['ss_flag'] == '0' and r['contract_size'] == '100'
                and r['exercise_style'] == 'A' and r['am_settlement'] == '0'):
            excluded['contract_convention'] += 1
            continue
        fields = ('strike_price', 'best_bid', 'best_offer', 'impl_volatility', 'cfadj')
        if not all(positive(r[k]) for k in fields) or float(r['best_bid']) > float(r['best_offer']):
            excluded['invalid_or_crossed_quote'] += 1
            continue
        dte = (dt.date.fromisoformat(r['exdate']) - dt.date.fromisoformat(date)).days
        if not 45 <= dte <= 75 or r['cp_flag'] not in ('C', 'P') or not r['optionid'].isdigit():
            raise ValueError('Unexpected option date, type or identifier')
        pairs[(r['exdate'], float(r['strike_price']) / 1000)][r['cp_flag']].append(r)
    eligible = []
    for (expiry, strike), legs in pairs.items():
        if len(legs['C']) != 1 or len(legs['P']) != 1:
            excluded['unpaired_or_ambiguous_structure'] += 1
            continue
        call, put = legs['C'][0], legs['P'][0]
        dte = (dt.date.fromisoformat(expiry) - dt.date.fromisoformat(date)).days
        eligible.append(((abs(dte-60), abs(strike-close), expiry, strike,
                          int(call['optionid']), int(put['optionid'])), call, put))
    if not eligible:
        return None, dict(excluded)
    _, call, put = min(eligible)
    return {'expiry': call['exdate'], 'strike': float(call['strike_price']) / 1000,
            'call_optionid': call['optionid'], 'put_optionid': put['optionid'],
            'call_selection_quote': call, 'put_selection_quote': put,
            'provider_iv': (float(call['impl_volatility']) + float(put['impl_volatility'])) / 2}, dict(excluded)


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / 'frozen_predictions.json'
    if target.exists():
        raise ValueError('Already frozen; preserve the first fit')
    freeze = json.loads((DATA / 'forecast_protocol_freeze.json').read_text())
    for name, expected in freeze['hashes'].items():
        if digest(ROOT / name) != expected:
            raise ValueError('Frozen source or protocol changed: ' + name)
    manifest = json.loads((DATA / 'acquisition_manifest.json').read_text())
    ids = manifest['cohort_secids']
    inverse = {v: k for k, v in ids.items()}
    dates = json.loads((DATA / 'monthly_selection_dates.json').read_text())['dates']
    stocks = {}
    for r in read_gzip(DATA / 'security_prices.csv.gz', 100000, 50000000):
        key = r['secid'], r['date']
        if r['secid'] not in inverse or key in stocks:
            raise ValueError('Unknown or duplicate underlying key')
        stocks[key] = r
    calendar = sorted(d for sid, d in stocks if sid == ids['SPY'])
    first = {}
    for d in calendar:
        if '2016-01-01' <= d <= '2025-08-29':
            first.setdefault(d[:7], d)
    if list(first.values()) != dates or len(dates) != 116:
        raise ValueError('Selection calendar differs from fixed schedule')
    chains = defaultdict(list)
    for r in read_gzip(DATA / 'monthly_selection_chains.csv.gz', 200000, 250000000):
        if r['secid'] not in inverse or r['date'] not in dates:
            raise ValueError('Unexpected monthly chain key')
        chains[(r['secid'], r['date'])].append(r)
    events, skips = [], []
    for ticker, sid in ids.items():
        for d in dates:
            key = {'ticker': ticker, 'secid': sid, 'selection': d}
            stock = stocks.get((sid, d))
            if not stock or not positive(stock['close']):
                skips.append({**key, 'reason': 'missing_positive_selection_close'})
                continue
            pair, exclusions = select_pair(chains[(sid, d)], float(stock['close']), d)
            if pair is None:
                skips.append({**key, 'reason': 'no_eligible_paired_structure', 'quote_exclusions': exclusions})
                continue
            i = calendar.index(d)
            event = {**key, **pair, 'quote_exclusions': exclusions,
                     'selection_underlying_close': float(stock['close'])}
            if i < 21 or i+21 >= len(calendar):
                skips.append({**event, 'reason': 'insufficient_calendar_window'})
                continue
            window = [stocks.get((sid, x)) for x in calendar[i-21:i+22]]
            if any(not x or not positive(x['close']) for x in window):
                skips.append({**event, 'reason': 'missing_underlying_session'})
                continue
            logs = []
            valid = True
            for x in window[1:]:
                try:
                    v = float(x['return'])
                except (ValueError, TypeError):
                    valid = False
                    break
                if not math.isfinite(v) or v <= -1:
                    valid = False
                    break
                logs.append(math.log1p(v))
            if not valid:
                skips.append({**event, 'reason': 'invalid_underlying_return'})
                continue
            own = float(np.var(logs[:21], ddof=1) * 252)
            future = float(np.var(logs[21:], ddof=1) * 252)
            if not positive(own) or not positive(future):
                skips.append({**event, 'reason': 'invalid_variance'})
                continue
            event.update(hv21=math.sqrt(own), future_variance=future,
                         history_start=calendar[i-20], history_end=d,
                         label_start=calendar[i+1], label_end=calendar[i+21])
            event['split'] = ('train' if d < '2020-01-01' and event['label_end'] <= '2019-12-31'
                              else 'test' if d >= '2020-01-01' else 'boundary_omitted')
            events.append(event)
    train = [e for e in events if e['split'] == 'train' and e['ticker'] != 'SPY']
    models = {name: fit(train, name, cutoff='2019-12-31') for name in NAMES}
    for e in events:
        e['predictions'] = {name: predict(models[name], e) for name in NAMES}
    result = {'frozen_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'protocol_freeze': freeze, 'models': models, 'events': events, 'skipped': skips,
              'implementation_hashes': {str(p.relative_to(ROOT)): digest(p) for p in
                  (Path(__file__), ROOT / 'src/volatility_allocation.py')},
              'losses_computed': False, 'trading_edge_verified': False}
    target.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'events': len(events), 'skipped': len(skips), 'train_staples': len(train),
                      'test_staples': sum(e['split'] == 'test' and e['ticker'] != 'SPY' for e in events)}))


def loss(e, name):
    ratio = e['future_variance'] / e['predictions'][name]
    return ratio - math.log(ratio) - 1


def equal_issuer_mean(events, name):
    by = defaultdict(list)
    for e in events:
        by[e['ticker']].append(loss(e, name))
    return float(np.mean([np.mean(v) for v in by.values()]))


def evaluate():
    source = OUT / 'frozen_predictions.json'
    result_path = OUT / 'results.json'
    if result_path.exists():
        raise ValueError('Evaluation already saved; preserve original results')
    data = json.loads(source.read_text())
    for name, expected in data['implementation_hashes'].items():
        if digest(ROOT / name) != expected:
            raise ValueError('Frozen implementation changed')
    events = [e for e in data['events'] if e['split'] == 'test' and e['ticker'] != 'SPY']
    control = [e for e in data['events'] if e['split'] == 'test' and e['ticker'] == 'SPY']
    years = sorted({e['selection'][:4] for e in events})
    issuers = sorted({e['ticker'] for e in events})
    scores = {name: equal_issuer_mean(events, name) for name in NAMES}
    # Bootstrap sufficient statistics reproduce issuer-equal resampling of whole years.
    sums = np.zeros((len(years), len(issuers), len(NAMES)))
    counts = np.zeros((len(years), len(issuers)))
    for e in events:
        y, t = years.index(e['selection'][:4]), issuers.index(e['ticker'])
        counts[y, t] += 1
        for n, name in enumerate(NAMES):
            sums[y, t, n] += loss(e, name)
    rng = np.random.default_rng(17)
    improvements = {name: [] for name in ('iv', 'own')}
    for _ in range(5000):
        draw = rng.integers(0, len(years), size=len(years))
        denominators = counts[draw].sum(axis=0)
        supported = denominators > 0
        means = np.mean(sums[draw].sum(axis=0)[supported] / denominators[supported, None], axis=0)
        for n, name in enumerate(('iv', 'own')):
            improvements[name].append(float(means[n] - means[2]))
    comparisons = {name: {'improvement': scores[name]-scores['augmented'],
                          'lower_97_5_one_sided': sorted(v)[125]}
                   for name, v in improvements.items()}
    gate = len(issuers) >= 15 and len(events) >= 500 and years == [str(y) for y in range(2020, 2026)]
    passed = gate and all(x['improvement'] > 0 and x['lower_97_5_one_sided'] > 0
                          for x in comparisons.values())
    result = {'scored_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'frozen_predictions_sha256': digest(source), 'test_n': len(events),
              'test_issuers': len(issuers), 'test_years': years,
              'primary_equal_issuer_qlike': scores, 'comparisons': comparisons,
              'coverage_gate_pass': gate, 'forecast_candidate_screen_pass': passed,
              'independent_audit_pass': False, 'trading_edge_verified': False,
              'spy_control_n': len(control),
              'spy_control_qlike': {name: equal_issuer_mean(control, name) for name in NAMES},
              'yearly_qlike': {y: {n: equal_issuer_mean([e for e in events if e['selection'].startswith(y)], n)
                                   for n in NAMES} for y in years},
              'skips_by_reason': dict(Counter(e['reason'] for e in data['skipped']))}
    result_path.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'evaluate'))
    args = parser.parse_args()
    (prepare if args.command == 'prepare' else evaluate)()
