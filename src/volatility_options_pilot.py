"""Frozen, long-only options pilot. Historical standing-quote fills are conditional."""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
from pathlib import Path
import re
import statistics
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/options_sample_2022H2'
OUT = ROOT / 'output/volatility_options_pilot'
PROTOCOL = ROOT / 'docs/protocol-volatility-options-pilot.md'
SYMBOLS = ('KO', 'SPY')  # Deterministic simultaneous-entry processing order.
COST = .001
FEE = .65
START = 100_000.
PRICE_FILES = {'KO': ROOT / 'data/acquired/trading_prices_20261119/KO.json',
               'SPY': ROOT / 'data/acquired/etf_history_20261119/SPY.json',
               'BIL': ROOT / 'data/acquired/etf_history_20261119/BIL.json'}


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def stock_prices(path):
    r = json.loads(path.read_text())['chart']['result'][0]
    values = r['indicators']['adjclose'][0]['adjclose']
    result = {}
    for stamp, value in zip(r['timestamp'], values):
        day = dt.datetime.fromtimestamp(stamp, dt.timezone.utc).date().isoformat()
        if day in result or value is None or not math.isfinite(value) or value <= 0:
            raise ValueError('Invalid/duplicate adjusted stock price')
        result[day] = value
    if len(values) != len(r['timestamp']):
        raise ValueError('Stock array length differs')
    return result


def positive(value):
    try:
        x = float(value)
        return math.isfinite(x) and x > 0
    except (ValueError, TypeError):
        return False


def valid_quote(row):
    return bool(row and positive(row['bid']) and positive(row['ask']) and float(row['bid']) <= float(row['ask']))


def read_day(z, day, symbols=SYMBOLS, contracts=None):
    name = f'day_by_date/{day}_options.csv'
    if z.getinfo(name).file_size > 15_000_000:
        raise ValueError('Daily member exceeds cap')
    raw = z.read(name)
    result = {}
    for row in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        if row['underlying'] not in symbols or (contracts is not None and row['contract'] not in contracts):
            continue
        if row['quote_date'] != day or row['contract'] in result:
            raise ValueError('Duplicate contract or wrong quote date')
        result[row['contract']] = row
    return result


def choose(rows, symbol, day):
    pairs = {}
    for row in rows.values():
        if row['underlying'] != symbol or row['style'] != 'A' or row['settlement_time'] != 'PM':
            continue
        dte = (dt.date.fromisoformat(row['expiration'])-dt.date.fromisoformat(day)).days
        if not 45 <= dte <= 75 or not valid_quote(row) or not positive(row['iv_ask']):
            continue
        if not positive(row['bid_size']) or not positive(row['ask_size']):
            continue
        match = re.fullmatch(r'(KO|SPY)(\d{6})([CP])(\d{8})', row['contract'])
        if not match or match[1] != symbol:
            continue
        if (dt.datetime.strptime(match[2], '%y%m%d').date().isoformat() != row['expiration']
                or int(match[4])/1000 != float(row['strike'])
                or {'C': 'call', 'P': 'put'}[match[3]] != row['type']):
            raise ValueError('Contract ID and source fields disagree')
        if not positive(row['underlying_close']):
            continue
        pairs.setdefault((row['expiration'], float(row['strike'])), {})[row['type']] = row
    candidates = [(key, legs) for key, legs in pairs.items() if set(legs) == {'call', 'put'}]
    if not candidates:
        return None
    return min(candidates, key=lambda kv: (
        abs((dt.date.fromisoformat(kv[0][0])-dt.date.fromisoformat(day)).days-60),
        abs(kv[0][1]-float(kv[1]['call']['underlying_close'])), kv[0][0], kv[0][1]))


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT / 'freeze.json').exists():
        raise ValueError('Prepared experiment already frozen; no overwrite')
    original_freeze = json.loads((DATA / 'pilot_protocol_freeze.json').read_text())
    if sha(PROTOCOL) != original_freeze['sha256']:
        raise ValueError('Protocol changed')
    archive = DATA / 'options_sample_2022H2.zip'
    if sha(archive) != '8517b069f4d41e44f950dc79a3cdab694359b0fae91664190011e39dd8e48b76':
        raise ValueError('Archive changed')
    prices = {k: stock_prices(p) for k, p in PRICE_FILES.items()}
    all_sessions = sorted(prices['SPY'])
    dates = [d for d in all_sessions if '2022-07-01' <= d <= '2022-12-30']
    selections = [next(d for d in dates if d.startswith(f'2022-{m:02d}')) for m in range(7, 12)]
    events = []
    with zipfile.ZipFile(archive) as z:
        for day in selections:
            rows = read_day(z, day)
            for symbol in SYMBOLS:
                event = {'symbol': symbol, 'selection': day, 'entry': dates[dates.index(day)+2],
                         'exit': dates[dates.index(day)+23]}
                window = all_sessions[all_sessions.index(day)-21:all_sessions.index(day)+1]
                if len(window) != 22 or any(d not in prices[symbol] for d in window):
                    raise ValueError('Missing feature history')
                logs = [math.log(prices[symbol][b]/prices[symbol][a]) for a, b in zip(window, window[1:])]
                event['hv21'] = statistics.stdev(logs)*math.sqrt(252)
                chosen = choose(rows, symbol, day)
                if chosen is None:
                    event.update(status='no_eligible_pair', signal=False)
                else:
                    key, legs = chosen
                    iv = statistics.mean(float(legs[t]['iv_ask']) for t in ('call', 'put'))
                    if event['exit'] >= key[0]:
                        raise ValueError('Exit reaches expiration')
                    event.update(status='selected', expiry=key[0], strike=key[1], iv_ask=iv,
                                 signal=event['hv21'] > iv,
                                 contracts=[legs[t]['contract'] for t in ('call', 'put')])
                events.append(event)
    prepared = {'dates': dates, 'events': events, 'parameters': {'fee': FEE, 'bil_cost': COST,
                'initial_equity': START, 'entry_order': list(SYMBOLS), 'multiplier': 100, 'premium_budget': .025},
                'implementation_gate': 'Conditional standard-100 assumption; no contract-level OCC deliverable archive or synchronized fill proof.'}
    path = OUT / 'prepared.json'
    path.write_text(json.dumps(prepared, indent=2))
    inputs = [PROTOCOL, Path(__file__), path, archive, *PRICE_FILES.values()]
    freeze = {'frozen_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'hashes': {str(p.relative_to(ROOT)): sha(p) for p in inputs},
              'option_performance_inspected': False,
              'note': 'Only selection-date quotes/features inspected; not a sealed historical holdout.'}
    (OUT / 'freeze.json').write_text(json.dumps(freeze, indent=2))
    print(json.dumps(prepared, indent=2))


def quantity(nav, asks, sizes):
    per = 100*sum(asks)+2*FEE
    return max(0, min(math.floor(.025*nav/per), *(int(x) for x in sizes)))


def simulate(prepared, quotes, bil, mode):
    dates = prepared['dates']
    units = START/((1+COST)*bil[dates[0]])
    held, trades, daily, misses = {}, [], [], []
    fees = START-units*bil[dates[0]]
    premium = 0.
    for day in dates:
        price = bil[day]
        today = quotes[day]
        for key, position in list(held.items()):
            event = position['event']; n = position['quantity']
            if day != event['exit']:
                continue
            legs = [today.get(c) for c in event['contracts']]
            if not all(valid_quote(r) for r in legs):
                raise ValueError('Unresolved held-contract exit ' + str(event))
            gross = 100*n*sum(float(r['bid']) for r in legs)
            opt_fee = 2*n*FEE
            proceeds = gross-opt_fee
            if proceeds >= 0:
                units += proceeds/((1+COST)*price)
                bil_fee = proceeds*COST/(1+COST)
            else:
                units += proceeds/((1-COST)*price)
                bil_fee = -proceeds*COST/(1-COST)
            fees += opt_fee+bil_fee
            trades.append({**event, 'quantity': n, 'entry_premium': position['premium'],
                           'exit_value': gross, 'option_fees': position['option_fees']+opt_fee,
                           'option_pnl_after_option_fees': gross-position['premium']-position['option_fees']-opt_fee,
                           'entry_bil_fee': position['bil_fee'], 'exit_bil_fee': bil_fee,
                           'exit_displayed_size_shortfall': any(not positive(r['bid_size']) or n > int(r['bid_size']) for r in legs)})
            del held[key]

        def mark():
            total = 0.
            for p in held.values():
                legs = [today.get(c) for c in p['event']['contracts']]
                if not all(r and positive(r['bid']) for r in legs):
                    return None
                total += p['quantity']*100*sum(float(r['bid']) for r in legs)
            return total

        entries = [e for e in prepared['events'] if e['entry'] == day and e['status'] == 'selected'
                   and (mode == 'always' or mode == 'signal' and e['signal'])]
        for event in entries:
            value = mark()
            if value is None:
                raise ValueError('Cannot size trade with unknown current NAV')
            legs = [today.get(c) for c in event['contracts']]
            if not all(valid_quote(r) and positive(r['ask_size']) for r in legs):
                misses.append({**event, 'reason': 'entry_quote_or_size_missing'})
                continue
            asks = [float(r['ask']) for r in legs]
            n = quantity(units*price+value, asks, [r['ask_size'] for r in legs])
            if n == 0:
                misses.append({**event, 'reason': 'whole_straddle_exceeds_budget_or_size'})
                continue
            cost = n*(100*sum(asks)+2*FEE)
            sale = cost/(1-COST)
            if sale > units*price+1e-8:
                raise ValueError('Hidden borrowing')
            units -= sale/price
            bil_fee = sale-cost
            option_fee = n*2*FEE
            fees += option_fee+bil_fee
            premium += n*100*sum(asks)
            held[(event['selection'], event['symbol'])] = {'event': event, 'quantity': n,
                'premium': n*100*sum(asks), 'option_fees': option_fee, 'bil_fee': bil_fee}
        value = mark()
        if value is None:
            misses.append({'date': day, 'reason': 'held_bid_mark_missing'})
        nav = None if value is None else units*price+value
        daily.append({'date': day, 'nav': nav, 'bil_value': units*price,
                      'option_bid_value': value, 'open_straddles': sum(p['quantity'] for p in held.values())})
    if held:
        raise ValueError('Options still held at end')
    known = all(r['nav'] is not None for r in daily)
    peak = START; mdd = 0.
    for row in daily:
        if row['nav'] is not None:
            peak = max(peak, row['nav']); mdd = min(mdd, row['nav']/peak-1)
    return {'mode': mode, 'total_return': daily[-1]['nav']/START-1, 'final_nav': daily[-1]['nav'],
            'fees_dollars': fees, 'premium_invested_dollars': premium, 'completed_trades': trades,
            'missing_or_unfilled': misses, 'daily': daily,
            'daily_max_drawdown': mdd if known else None, 'all_daily_marks_known': known,
            'average_option_bid_value_fraction': statistics.mean(r['option_bid_value']/r['nav'] for r in daily) if known else None}


def evaluate():
    freeze = json.loads((OUT / 'freeze.json').read_text())
    for path, expected in freeze['hashes'].items():
        if sha(ROOT / path) != expected:
            raise ValueError('Frozen input changed: ' + path)
    if (OUT / 'results.json').exists():
        raise ValueError('Already evaluated; preserve first result')
    prepared = json.loads((OUT / 'prepared.json').read_text())
    contracts = {c for e in prepared['events'] for c in e.get('contracts', [])}
    quotes = {}
    with zipfile.ZipFile(DATA / 'options_sample_2022H2.zip') as z:
        for day in prepared['dates']:
            quotes[day] = read_day(z, day, contracts=contracts)
    bil = stock_prices(PRICE_FILES['BIL'])
    models = {mode: simulate(prepared, quotes, bil, mode) for mode in ('signal', 'always', 'cash')}
    spy = stock_prices(PRICE_FILES['SPY'])
    result = {'scope': 'conditional 2022H2 two-market pilot; not proof of an executable edge',
              'implementation_gate': prepared['implementation_gate'], 'trading_goal_achieved': False,
              'models': models, 'raw_spy_total_return': spy[prepared['dates'][-1]]/spy[prepared['dates'][0]]-1,
              'input_hashes': freeze['hashes']}
    (OUT / 'results.json').write_text(json.dumps(result, indent=2))
    # Full selected-contract rows are kept locally for independent account reconstruction.
    (OUT / 'selected_contract_quotes.json').write_text(json.dumps(quotes))
    print(json.dumps({m: {k: v for k, v in r.items() if k not in ('daily', 'completed_trades')} for m, r in models.items()}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('prepare', 'evaluate'))
    args = parser.parse_args()
    prepare() if args.phase == 'prepare' else evaluate()
