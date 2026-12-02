"""Predeclared generic-IV variant of the long-volatility pilot, not a replication."""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import numpy as np
from volatility_options_pilot import simulate, stock_prices

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/options_extended_feasibility_20261119'
OUT = ROOT / 'output/extended_options_screen'
PROTOCOL = ROOT / 'docs/protocol-extended-options.md'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def size_floor(text):
    match = re.fullmatch(r'\s*(\d+)\s*x\s*(\d+)\s*', text or '')
    return min(int(x) for x in match.groups()) if match else 0


def number(value):
    return str(value) if value is not None and math.isfinite(value) and value > 0 else ''


def source_key(expiry, strike, side):
    return f'SPY|{expiry}|{strike:.3f}|{side}'


def prepare():
    import duckdb
    if (OUT / 'freeze.json').exists():
        raise ValueError('Experiment already frozen; preserve first preparation')
    OUT.mkdir(parents=True, exist_ok=True)
    f = json.loads((DATA / 'protocol_freeze.json').read_text())
    if digest(PROTOCOL) != f['sha256']:
        raise ValueError('Protocol differs')
    probe = json.loads((DATA / 'monthly_contract_continuity.json').read_text())
    spy_file = ROOT / 'data/acquired/etf_history_20261119/SPY.json'
    bil_file = ROOT / 'data/acquired/etf_history_20261119/BIL.json'
    spy = stock_prices(spy_file)
    calendar = sorted(spy)
    dates = [d for d in calendar if '2010-01-01' <= d <= '2023-12-31']
    events = [{k: v for k, v in e.items() if k in ('selection', 'entry', 'exit', 'expiry', 'strike', 'status')}
              for e in probe['controls']]
    c = duckdb.connect()
    c.execute("SET memory_limit='512MB'")
    c.execute('SET threads=2')
    c.execute('SET autoinstall_known_extensions=false')
    c.execute('SET autoload_known_extensions=false')
    quotes = {d: {} for d in dates}
    for year in range(2010, 2024):
        selected = [e for e in events if e['selection'].startswith(str(year)) and e['status'] == 'selected']
        wanted = sorted({(e['expiry'], e['strike']) for e in selected})
        c.execute('CREATE OR REPLACE TEMP TABLE wanted (expiry VARCHAR, strike DOUBLE)')
        c.executemany('INSERT INTO wanted VALUES (?, ?)', wanted)
        file = DATA / 'parquet' / f'spy_eod_{year}.parquet'
        manifest = {x['name']: x for x in json.loads((DATA / 'parquet_manifest.json').read_text())}
        if digest(file) != manifest[file.name]['sha256']:
            raise ValueError('Annual source hash differs')
        result = c.execute('''SELECT s.* FROM read_parquet(?) s JOIN wanted w
                              ON s."[EXPIRE_DATE]"=w.expiry AND s."[STRIKE]"=w.strike
                              WHERE s."[QUOTE_DATE]" IN (SELECT unnest(?))''', [str(file), [d for d in dates if d.startswith(str(year))]])
        fields = [x[0] for x in result.description]
        selection_rows = {}
        for raw in result.fetchall():
            row = dict(zip(fields, raw)); day = row['[QUOTE_DATE]']; expiry = row['[EXPIRE_DATE]']; strike = row['[STRIKE]']
            key = (day, expiry, strike)
            if key in selection_rows:
                raise ValueError('Duplicate source key')
            selection_rows[key] = row
            for side in ('C', 'P'):
                contract = source_key(expiry, strike, side)
                quotes[day][contract] = {'bid': number(row[f'[{side}_BID]']), 'ask': number(row[f'[{side}_ASK]']),
                    'bid_size': str(size_floor(row[f'[{side}_SIZE]'])), 'ask_size': str(size_floor(row[f'[{side}_SIZE]'])),
                    'delta': '' if row[f'[{side}_DELTA]'] is None else str(row[f'[{side}_DELTA]']),
                    'underlying_close': number(row['[UNDERLYING_LAST]']),
                    'source_size_pair': row[f'[{side}_SIZE]'], 'size_semantics': 'conservative min of both numbers, not asserted bid/ask order',
                    'source_unix': row['[QUOTE_UNIXTIME]']}
        for event in (e for e in events if e['selection'].startswith(str(year))):
            event['symbol'] = 'SPY'
            i = calendar.index(event['selection'])
            window = calendar[i-21:i+1]
            if len(window) != 22:
                raise ValueError('Feature history unavailable')
            event['hv21'] = statistics.stdev(math.log(spy[b]/spy[a]) for a, b in zip(window, window[1:]))*math.sqrt(252)
            if event['status'] == 'selected':
                row = selection_rows[(event['selection'], event['expiry'], event['strike'])]
                event['provider_iv'] = (row['[C_IV]']+row['[P_IV]'])/2
                event['signal'] = event['hv21'] > event['provider_iv']
                event['contracts'] = [source_key(event['expiry'], event['strike'], s) for s in ('C', 'P')]
            else:
                event['signal'] = False
                event['outage_is_conditional_no_order_assumption'] = event['status'] == 'selection_absent'
        print('prepared', year, flush=True)
    prepared = {'dates': dates, 'events': events, 'source_key_is_not_verified_osi': True,
                'iv_basis': 'generic provider mean, not ask IV', 'source_outage_no_order_is_conditional': True}
    path = OUT / 'prepared.json'
    path.write_text(json.dumps(prepared, indent=2))
    quote_file = OUT / 'quotes.json'
    quote_file.write_text(json.dumps(quotes))
    inputs = [PROTOCOL, Path(__file__), ROOT / 'src/volatility_options_pilot.py', path, quote_file,
              DATA / 'monthly_contract_continuity.json', DATA / 'parquet_manifest.json', spy_file, bil_file]
    inputs += [DATA / 'parquet' / f'spy_eod_{y}.parquet' for y in range(2010, 2024)]
    (OUT / 'freeze.json').write_text(json.dumps({'frozen_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'hashes': {str(p.relative_to(ROOT)): digest(p) for p in inputs}, 'extended_option_returns_inspected': False}, indent=2))
    print('events', len(events), 'buy_signals', sum(e['signal'] for e in events))


def inference(strategy, cash):
    if strategy.get('status') != 'complete':
        return {'available': False, 'reason': 'Account unresolved'}
    def monthly(account):
        endpoints = {}
        for row in account['daily']:
            endpoints[row['date'][:7]] = row['nav']
        values = [100_000., *endpoints.values()]
        if any(v is None for v in values):
            return None
        return np.array(values[1:])/np.array(values[:-1])-1
    a, b = monthly(strategy), monthly(cash)
    if a is None or b is None:
        return {'available': False, 'reason': 'Missing monthly endpoint NAV; no alternate window chosen'}
    excess = a-b; n = len(excess); rng = np.random.default_rng(17)
    means = []
    for _ in range(5000):
        starts = rng.integers(0, n-12+1, size=math.ceil(n/12))
        sample = np.concatenate([excess[j:j+12] for j in starts])[:n]
        means.append(float(sample.mean()*12))
    return {'available': True, 'months': n, 'annual_arithmetic_excess': float(excess.mean()*12),
            'ci95': np.quantile(means, [.025, .975]).tolist(), 'block_months': 12, 'resamples': 5000, 'seed': 17}


def evaluate():
    if (OUT / 'results.json').exists():
        raise ValueError('Existing outcome; no overwrite')
    freeze = json.loads((OUT / 'freeze.json').read_text())
    for path, expected in freeze['hashes'].items():
        if digest(ROOT / path) != expected:
            raise ValueError('Frozen input changed')
    prepared = json.loads((OUT / 'prepared.json').read_text())
    quotes = json.loads((OUT / 'quotes.json').read_text())
    bil = stock_prices(ROOT / 'data/acquired/etf_history_20261119/BIL.json')
    panels = {'full_2010_2023': ('2010', '2023'), 'early_2010_2016': ('2010', '2016'), 'recent_2017_2023': ('2017', '2023')}
    results = {}
    for name, (first, last) in panels.items():
        panel = {'dates': [d for d in prepared['dates'] if first <= d[:4] <= last],
                 'events': [e for e in prepared['events'] if first <= e['selection'][:4] <= last]}
        models = {}
        for mode in ('signal', 'always', 'cash'):
            try:
                models[mode] = {'status': 'complete', **simulate(panel, quotes, bil, mode)}
                for trade in models[mode]['completed_trades']:
                    trade['exit_capacity_not_verified_by_both_size_numbers'] = trade.pop('exit_displayed_size_shortfall')
            except ValueError as error:
                models[mode] = {'status': 'unresolved', 'reason': str(error)}
        models['signal_excess_inference'] = inference(models['signal'], models['cash'])
        results[name] = models
    early = results['early_2010_2016']['signal_excess_inference']
    recent = results['recent_2017_2023']['signal_excess_inference']
    candidate = all(x.get('available') and x['ci95'][0] > 0 for x in (early, recent))
    result = {'scope': 'conditional generic-IV SPY variant; different from ask-IV pilot', 'panels': results,
              'numerical_candidate_screen': candidate, 'trading_goal_achieved': False,
              'implementation_gates': ['source outage assumptions', 'exact deliverables', 'quote freshness/half-day labels', 'IV price basis', 'third-party conversion', 'prospective confirmation']}
    (OUT / 'results.json').write_text(json.dumps(result, indent=2))
    summary = {p: {m: ({k: v for k, v in value.items() if k not in ('daily', 'completed_trades', 'missing_or_unfilled')}
                       | {'trades': len(value.get('completed_trades', [])), 'missing_or_unfilled_count': len(value.get('missing_or_unfilled', []))})
                    for m, value in models.items()} for p, models in results.items()}
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('prepare', 'evaluate'))
    args = parser.parse_args()
    prepare() if args.phase == 'prepare' else evaluate()
