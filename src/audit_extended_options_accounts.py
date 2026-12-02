"""Independent linear BIL-share cash-flow reconstruction; no engine imports."""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import re
import numpy as np
import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/extended_options_recorded_bids'
DATA = ROOT / 'data/acquired/options_extended_feasibility_20261119'


def audit():
    freeze = json.loads((OUT / 'freeze.json').read_text())
    for file, expected in freeze['hashes'].items():
        with (ROOT / file).open('rb') as source:
            if hashlib.file_digest(source, 'sha256').hexdigest() != expected:
                raise ValueError('Frozen hash differs')
    result = json.loads((OUT / 'results.json').read_text())
    prepared = json.loads((OUT / 'prepared.json').read_text())
    quoted = json.loads((OUT / 'quotes.json').read_text())
    obj = json.loads((ROOT / 'data/acquired/etf_history_20261119/BIL.json').read_text())['chart']['result'][0]
    bil = {dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat(): p
           for t, p in zip(obj['timestamp'], obj['indicators']['adjclose'][0]['adjclose'])}
    c = duckdb.connect()
    c.execute("SET memory_limit='512MB'"); c.execute('SET threads=2')
    c.execute('SET autoinstall_known_extensions=false'); c.execute('SET autoload_known_extensions=false')
    source_rows = {}
    for year in range(2010, 2024):
        pairs = sorted({(e['expiry'], e['strike']) for e in prepared['events'] if e['status'] == 'selected' and e['selection'].startswith(str(year))})
        c.execute('CREATE OR REPLACE TEMP TABLE wanted(expiry VARCHAR, strike DOUBLE)')
        c.executemany('INSERT INTO wanted VALUES (?,?)', pairs)
        cursor = c.execute('''SELECT s.* FROM read_parquet(?) s JOIN wanted w
             ON s."[EXPIRE_DATE]"=w.expiry AND s."[STRIKE]"=w.strike
             WHERE s."[QUOTE_DATE]" IN (SELECT unnest(?))''',
             [str(DATA / 'parquet' / f'spy_eod_{year}.parquet'), [d for d in quoted if d.startswith(str(year))]])
        fields = [d[0] for d in cursor.description]
        expected_keys = {}
        for raw in cursor.fetchall():
            row = dict(zip(fields, raw)); day = row['[QUOTE_DATE]']; expiry = row['[EXPIRE_DATE]']; strike = row['[STRIKE]']
            source_rows[(day, expiry, strike)] = row
            for side in ('C', 'P'):
                key = f'SPY|{expiry}|{strike:.3f}|{side}'
                target = quoted[day].get(key)
                if target is None:
                    raise ValueError('Normalized contract missing')
                for field in ('bid', 'ask'):
                    value = row[f'[{side}_{field.upper()}]']
                    normalized = str(value) if value is not None and math.isfinite(value) and value > 0 else ''
                    if target[field] != normalized:
                        raise ValueError('Normalized price differs from original Parquet')
                pair = re.fullmatch(r'\s*(\d+)\s*x\s*(\d+)\s*', row[f'[{side}_SIZE]'] or '')
                lower = min(map(int, pair.groups())) if pair else 0
                if target['ask_size'] != str(lower) or target['bid_size'] != str(lower):
                    raise ValueError('Conservative size mapping differs')
                expected_keys.setdefault(day, set()).add(key)
        for day in (d for d in quoted if d.startswith(str(year))):
            if set(quoted[day]) != expected_keys.get(day, set()):
                raise ValueError('Extra normalized contract row')
    checked = {}
    for panel, models in result['panels'].items():
        for mode in ('signal', 'always', 'cash'):
            account = models[mode]
            if account['status'] != 'complete':
                checked[panel+'/'+mode] = {'status': 'unresolved_preserved', 'reason': account['reason']}
                continue
            days = [r['date'] for r in account['daily']]
            trades = account['completed_trades']
            initial_units = 100_000/(bil[days[0]]*1.001)
            fees = 100_000-initial_units*bil[days[0]]
            cashflows = []
            for trade in trades:
                n = trade['quantity']
                entry = source_rows[(trade['entry'], trade['expiry'], trade['strike'])]
                exit_row = source_rows[(trade['exit'], trade['expiry'], trade['strike'])]
                premium = n*100*(entry['[C_ASK]']+entry['[P_ASK]'])
                gross = n*100*(exit_row['[C_BID]']+exit_row['[P_BID]'])
                if abs(premium-trade['entry_premium']) > 1e-7 or abs(gross-trade['exit_value']) > 1e-7:
                    raise ValueError('Execution prices differ from original source')
                if abs(gross-premium-4*n*.65-trade['option_pnl_after_option_fees']) > 1e-7:
                    raise ValueError('Independent option P&L differs')
                debit = premium+2*n*.65; receipt = gross-2*n*.65
                sold_units = debit/(.999*bil[trade['entry']])
                bought_units = receipt/((1.001 if receipt >= 0 else .999)*bil[trade['exit']])
                cashflows.extend([(trade['entry'], -sold_units), (trade['exit'], bought_units)])
                fees += 4*n*.65+debit*.001/.999+abs(receipt)*.001/(1.001 if receipt >= 0 else .999)
            errors = []; reconstructed = []
            for row in account['daily']:
                day = row['date']
                units = initial_units+sum(q for when, q in cashflows if when <= day)
                option_value = 0.; known = True
                for trade in trades:
                    if trade['entry'] <= day < trade['exit']:
                        for key in trade['contracts']:
                            bid = quoted[day].get(key, {}).get('bid', '')
                            if not bid:
                                known = False
                            else:
                                option_value += trade['quantity']*100*float(bid)
                nav = units*bil[day]+option_value if known else None
                reconstructed.append(nav)
                if (nav is None) != (row['nav'] is None):
                    raise ValueError('Unknown mark was silently resolved')
                if known:
                    errors.append(abs(nav-row['nav']))
                if units < -1e-8:
                    raise ValueError('Negative BIL units')
            if max(errors) > 1e-7 or abs(fees-account['fees_dollars']) > 1e-7:
                raise ValueError('Independent account or fees differ')
            # Independently verify filled quantities against pre-entry account NAV.
            for trade in trades:
                day = trade['entry']
                units = initial_units+sum(q for when, q in cashflows if when <= day)
                own_flow = next(q for when, q in cashflows if when == day and q < 0)
                units -= own_flow
                value = 0.
                for old in trades:
                    if old['entry'] < day < old['exit']:
                        value += old['quantity']*100*sum(float(quoted[day][key]['bid']) for key in old['contracts'])
                nav = units*bil[day]+value
                source = source_rows[(day, trade['expiry'], trade['strike'])]
                costs = 100*(source['[C_ASK]']+source['[P_ASK]'])+1.3
                capacity = []
                for side in ('C', 'P'):
                    capacity.extend(int(x) for x in re.fullmatch(r'\s*(\d+)\s*x\s*(\d+)\s*', source[f'[{side}_SIZE]']).groups())
                expected = min(math.floor(.025*nav/costs), *capacity)
                if expected != trade['quantity']:
                    raise ValueError('Whole-contract quantity or capacity differs')
            checked[panel+'/'+mode] = {'status': 'passed', 'days': len(days), 'trades': len(trades),
                 'max_nav_error_dollars': max(errors), 'unknown_daily_marks': sum(v is None for v in reconstructed),
                 'final_nav': reconstructed[-1], 'fees_dollars': fees}
    early = result['panels']['early_2010_2016']; series = []
    for mode in ('signal', 'cash'):
        endpoints = {}
        for row in early[mode]['daily']:
            endpoints[row['date'][:7]] = row['nav']
        v = np.array([100_000., *endpoints.values()]); series.append(v[1:]/v[:-1]-1)
    excess = series[0]-series[1]
    sums = np.convolve(excess, np.ones(12), mode='valid')
    indices = np.random.default_rng(17).integers(0, len(sums), (5000, len(excess)//12))
    means = sums[indices].sum(axis=1)/len(excess)*12
    interval = np.quantile(means, [.025, .975]).tolist()
    if np.max(np.abs(np.array(interval)-early['signal_excess_inference']['ci95'])) > 1e-12:
        raise ValueError('Independent block inference differs')
    return {'passed': True, 'method': 'No trading-engine imports; original Parquet price/size checks, analytical BIL-share cash flows, whole-contract sizing and independent block-sum inference.',
            'accounts': checked, 'early_annual_excess_ci95': interval, 'trading_goal_achieved': False}


if __name__ == '__main__':
    report = audit()
    (OUT / 'independent_account_audit.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
