"""Independent explicit cash/contract ledger with bisection BIL orders."""
import datetime as dt
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/volatility_options_pilot'


def prices(path):
    obj = json.loads(path.read_text())['chart']['result'][0]
    return {dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat(): p
            for t, p in zip(obj['timestamp'], obj['indicators']['adjclose'][0]['adjclose'])}


def check():
    prepared = json.loads((OUT / 'prepared.json').read_text())
    result = json.loads((OUT / 'results.json').read_text())
    quotes = json.loads((OUT / 'selected_contract_quotes.json').read_text())
    freeze = json.loads((OUT / 'freeze.json').read_text())
    for name, expected in freeze['hashes'].items():
        with (ROOT / name).open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
                raise ValueError('Frozen input mismatch')
    equity = prices(ROOT / 'data/acquired/trading_prices_20261119/KO.json')
    spy = prices(ROOT / 'data/acquired/etf_history_20261119/SPY.json')
    bil = prices(ROOT / 'data/acquired/etf_history_20261119/BIL.json')
    calendar = sorted(spy)
    # Check cached rows directly against every original daily ZIP member, and
    # independently reconstruct the five selection-date contract minima.
    selected_ids = {c for e in prepared['events'] for c in e.get('contracts', [])}
    selection_days = {e['selection'] for e in prepared['events']}
    selection_rows = {}
    with zipfile.ZipFile(ROOT / 'data/acquired/options_sample_2022H2/options_sample_2022H2.zip') as archive:
        for index, day in enumerate(prepared['dates']):
            source_rows, selection = {}, []
            for row in csv.DictReader(io.StringIO(archive.read(f'day_by_date/{day}_options.csv').decode('utf-8-sig'))):
                if row['contract'] in selected_ids:
                    if row['contract'] in source_rows:
                        raise ValueError('Duplicate original contract row')
                    source_rows[row['contract']] = row
                if day in selection_days and row['underlying'] in ('KO', 'SPY'):
                    selection.append(row)
            if source_rows != quotes[day]:
                raise ValueError('Cached selected quotes differ from original ZIP')
            if day in selection_days:
                selection_rows[day] = selection
            if (index+1) % 32 == 0:
                print(f'original contract rows checked for {index+1}/127 sessions', flush=True)
    for event in prepared['events']:
        i = calendar.index(event['selection'])
        history = equity if event['symbol'] == 'KO' else spy
        returns = [math.log(history[calendar[j]]/history[calendar[j-1]]) for j in range(i-20, i+1)]
        mean = sum(returns)/21
        rv = math.sqrt(sum((r-mean)**2 for r in returns)/20*252)
        if abs(rv-event['hv21']) > 1e-12 or event['signal'] != (event['hv21'] > event['iv_ask']):
            raise ValueError('Feature or signal differs')
        if calendar[i+2] != event['entry'] or calendar[i+23] != event['exit']:
            raise ValueError('Wrong execution lag')
        pairs = {}
        for row in selection_rows[event['selection']]:
            if row['underlying'] != event['symbol'] or row['style'] != 'A' or row['settlement_time'] != 'PM':
                continue
            duration = (dt.date.fromisoformat(row['expiration'])-dt.date.fromisoformat(event['selection'])).days
            if not 45 <= duration <= 75 or row['contract'][:-15] != event['symbol']:
                continue
            try:
                bid, ask, iv, bs, az, spot = [float(row[k]) for k in ('bid', 'ask', 'iv_ask', 'bid_size', 'ask_size', 'underlying_close')]
            except ValueError:
                continue
            if not all(math.isfinite(x) and x > 0 for x in (bid, ask, iv, bs, az, spot)) or bid > ask:
                continue
            pairs.setdefault((row['expiration'], float(row['strike'])), {})[row['type']] = row
        choices = []
        for (expiry, strike), legs in pairs.items():
            if set(legs) == {'call', 'put'}:
                dte = (dt.date.fromisoformat(expiry)-dt.date.fromisoformat(event['selection'])).days
                choices.append(((abs(dte-60), abs(strike-float(legs['call']['underlying_close'])), expiry, strike), legs))
        _, minimum = min(choices, key=lambda x: x[0])
        if [minimum[k]['contract'] for k in ('call', 'put')] != event['contracts']:
            raise ValueError('Selected contract is not the independent minimum')
        if abs((float(minimum['call']['iv_ask'])+float(minimum['put']['iv_ask']))/2-event['iv_ask']) > 1e-12:
            raise ValueError('Buy-side IV differs from source')
    summaries = {}
    for mode in ('signal', 'always', 'cash'):
        money = 100_000.; shares = 0.; held = {}; fees = 0.; total_premium = 0.
        daily = []; trades = []; delta_fractions = []

        def invest(day):
            nonlocal money, shares, fees
            if money < 0:
                raise ValueError('Negative cash')
            lo, hi = 0., money/bil[day]
            for _ in range(90):
                mid = (lo+hi)/2
                if mid*bil[day]+.001*mid*bil[day] <= money:
                    lo = mid
                else:
                    hi = mid
            bought = lo
            fee = .001*bought*bil[day]
            money -= bought*bil[day]+fee; shares += bought; fees += fee

        def withdraw(day, needed):
            nonlocal money, shares, fees
            if money >= needed:
                return
            lo, hi = 0., shares
            if money+hi*bil[day]*(1-.001) < needed-1e-8:
                raise ValueError('Insufficient BIL to fund order')
            for _ in range(90):
                mid = (lo+hi)/2
                if money+mid*bil[day]-.001*mid*bil[day] >= needed:
                    hi = mid
                else:
                    lo = mid
            sold = hi; fee = .001*sold*bil[day]
            money += sold*bil[day]-fee; shares -= sold; fees += fee

        def options_value(day):
            value = 0.
            for _, (event, n, _, _) in held.items():
                for contract in event['contracts']:
                    row = quotes[day].get(contract)
                    if not row or not row['bid'] or float(row['bid']) <= 0:
                        raise ValueError('Unresolved independent daily mark')
                    value += n*100*float(row['bid'])
            return value

        invest(prepared['dates'][0])
        for day in prepared['dates']:
            for key, (event, n, original_cost, original_fee) in list(held.items()):
                if event['exit'] != day:
                    continue
                gross = sum(n*100*float(quotes[day][c]['bid']) for c in event['contracts'])
                fee = 2*n*.65
                money += gross-fee; fees += fee
                if money < 0:
                    withdraw(day, 0.)
                invest(day)
                trades.append({'selection': event['selection'], 'symbol': event['symbol'], 'quantity': n,
                               'pnl_after_option_fees': gross-original_cost-original_fee-fee})
                del held[key]
            for event in prepared['events']:
                if event['entry'] != day or event['status'] != 'selected' or mode == 'cash' or mode == 'signal' and not event['signal']:
                    continue
                rows = [quotes[day].get(c) for c in event['contracts']]
                if not all(r and r['bid'] and r['ask'] and float(r['ask']) >= float(r['bid']) > 0 and r['ask_size'] for r in rows):
                    continue
                nav = money+shares*bil[day]+options_value(day)
                premium_each = 100*sum(float(r['ask']) for r in rows)
                cap = min(int(r['ask_size']) for r in rows)
                n = 0
                while n < cap and (n+1)*premium_each+2*(n+1)*.65 <= .025*nav:
                    n += 1
                if n == 0:
                    continue
                premium = n*premium_each; fee = 2*n*.65
                withdraw(day, premium+fee)
                money -= premium+fee; fees += fee; total_premium += premium
                held[(event['selection'], event['symbol'])] = (event, n, premium, fee)
            value = options_value(day)
            nav = money+shares*bil[day]+value
            daily.append(nav)
            net_delta = 0.
            delta_known = True
            for event, n, _, _ in held.values():
                for contract in event['contracts']:
                    row = quotes[day][contract]
                    if not row['delta'] or not row['underlying_close']:
                        delta_known = False
                    else:
                        net_delta += n*100*float(row['delta'])*float(row['underlying_close'])
            delta_fractions.append(abs(net_delta)/nav if delta_known else None)
        target = result['models'][mode]
        errors = [abs(a-b['nav']) for a, b in zip(daily, target['daily'])]
        if len(daily) != len(target['daily']) or max(errors) > 1e-7:
            raise ValueError('Independent NAV differs')
        if abs(fees-target['fees_dollars']) > 1e-7 or abs(total_premium-target['premium_invested_dollars']) > 1e-7:
            raise ValueError('Independent fees or premiums differ')
        actual = {(t['selection'], t['symbol']): t for t in target['completed_trades']}
        if len(actual) != len(trades) or held:
            raise ValueError('Position count differs')
        for trade in trades:
            original = actual[(trade['selection'], trade['symbol'])]
            if original['quantity'] != trade['quantity'] or abs(original['option_pnl_after_option_fees']-trade['pnl_after_option_fees']) > 1e-7:
                raise ValueError('Independent trade differs')
        known_delta = [x for x in delta_fractions if x is not None]
        summaries[mode] = {'days': len(daily), 'completed_trades': len(trades), 'max_nav_error_dollars': max(errors),
                           'fees_dollars': fees, 'final_nav': daily[-1],
                           'source_delta_unknown_days': len(delta_fractions)-len(known_delta),
                           'known_day_mean_absolute_source_delta_notional_fraction': statistics.mean(known_delta) if known_delta else None,
                           'known_day_max_absolute_source_delta_notional_fraction': max(known_delta) if known_delta else None}
    return {'passed': True, 'method': 'No engine imports; original-ZIP contract row comparison on all 127 dates; independent selection minima and variance; explicit cash ledger and bisection BIL orders.',
            'models': summaries, 'trading_goal_achieved': False,
            'limitations': 'Exposure uses vendor-calculated Greeks; fills and standard multipliers remain conditional.'}


if __name__ == '__main__':
    output = check()
    (OUT / 'independent_account_audit.json').write_text(json.dumps(output, indent=2))
    print(json.dumps(output, indent=2))
