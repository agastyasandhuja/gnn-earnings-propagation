"""Fixed offline option accounts. No broker connection or executable orders."""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from volatility_options_pilot import stock_prices

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/wrds_options_20261124'
OUT = ROOT / 'output/wrds_options_account'
START, FEE, BUDGET = 100000., .65, .025
NAMES = ('augmented', 'iv', 'own', 'always', 'cash')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def good(value):
    try:
        x = float(value)
        return math.isfinite(x) and x > 0
    except (TypeError, ValueError):
        return False


def signal(event, mode):
    return mode == 'always' or mode != 'cash' and math.sqrt(event['predictions'][mode]) > event['provider_iv']


def inspect_legs(event, day, quotes, entry=False):
    legs = [quotes.get((day, event[k])) for k in ('call_optionid', 'put_optionid')]
    if not all(legs):
        return None, 'missing_quote'
    for leg, kind in zip(legs, ('C', 'P')):
        if leg['secid'] != event['secid'] or leg['cp_flag'] != kind or leg['exdate'] != event['expiry']:
            return None, 'incompatible_contract_identity'
        if (leg['ss_flag'], leg['contract_size'], leg['exercise_style'], leg['am_settlement']) != ('0', '100', 'A', '0'):
            return None, 'unresolved_contract_convention'
        if not good(leg['cfadj']):
            return None, 'invalid_adjustment_factor'
        if not good(leg['strike_price']):
            return None, 'invalid_contract_strike'
        if not good(leg['best_bid']):
            return None, 'missing_positive_bid'
        if good(leg['best_offer']) and float(leg['best_bid']) > float(leg['best_offer']):
            return None, 'crossed_quote'
        if entry and not good(leg['best_offer']):
            return None, 'missing_positive_entry_ask'
    if not math.isclose(float(legs[0]['cfadj']), float(legs[1]['cfadj']), rel_tol=1e-10):
        return None, 'unequal_leg_adjustments'
    if float(legs[0]['strike_price']) != float(legs[1]['strike_price']):
        return None, 'unequal_leg_strikes'
    return legs, None


def position_mark(position, day, quotes):
    event = position['event']
    if day >= event['expiry']:
        return None, None, 'unresolved_position_reached_expiry'
    legs, error = inspect_legs(event, day, quotes)
    if error:
        return None, None, error
    factor = float(legs[0]['cfadj']) / position['entry_factor']
    if not math.isclose(float(legs[0]['strike_price']) / 1000 * factor,
                        position['entry_strike'], rel_tol=0, abs_tol=.005):
        return None, 'incompatible_split_strike'
    quantity = position['quantity'] * factor
    if not math.isclose(quantity, round(quantity), rel_tol=0, abs_tol=1e-8) or quantity <= 0:
        return None, None, 'noninteger_adjusted_position'
    quantity = int(round(quantity))
    gross = 100 * quantity * sum(float(r['best_bid']) for r in legs)
    # Liquidation equity reserves the specified exit commission; cash pays it once at exit.
    return gross - 2 * quantity * FEE, quantity, None


def simulate(events, quotes, dates, cash_proxy, mode):
    if mode not in NAMES or len(dates) < 2 or dates != sorted(set(dates)):
        raise ValueError('Invalid account mode or calendar')
    if any(not good(cash_proxy.get(d)) for d in dates):
        raise ValueError('Incomplete cash-yield proxy')
    entries = defaultdict(list)
    seen = set()
    for e in events:
        key = e['secid'], e['selection']
        if key in seen or not e['selection'] < e['entry'] < e['exit'] < e['expiry']:
            raise ValueError('Duplicate event or invalid causal/expiry order')
        seen.add(key)
        if e['entry'] in dates and signal(e, mode):
            entries[e['entry']].append(e)
    held, trades, unfilled, unresolved, adjustments, daily = {}, [], [], [], [], []
    cash = START
    accrual = premium_total = actual_fees = 0.
    previous = None
    for day in dates:
        if previous is not None:
            interest = cash * (cash_proxy[day] / cash_proxy[previous] - 1)
            cash += interest
            accrual += interest
        # Scheduled exits precede alphabetical entries. Never invent a later replacement exit.
        for key, p in list(held.items()):
            if p['event']['exit'] != day:
                continue
            net, quantity, error = position_mark(p, day, quotes)
            if error:
                unresolved.append({'date': day, 'kind': 'exit', 'key': key, 'reason': error})
                continue
            cash += net
            if cash < -1e-8:
                raise ValueError('Exit would require hidden borrowing')
            exit_fee = 2 * quantity * FEE
            if quantity != p['last_quantity']:
                adjustments.append({'date': day, 'key': key, 'old_quantity': p['last_quantity'], 'new_quantity': quantity})
            actual_fees += exit_fee
            trades.append({'event': p['event'], 'entry_quantity': p['quantity'],
                           'exit_quantity': quantity, 'entry_premium': p['premium'],
                           'entry_fees': p['entry_fees'], 'exit_fees': exit_fee,
                           'exit_gross': net + exit_fee, 'net_option_pnl': net - p['cost']})
            del held[key]

        def current_marks():
            total = 0.
            for key, p in held.items():
                value, quantity, error = position_mark(p, day, quotes)
                if error:
                    return None
                total += value
            return total

        for e in sorted(entries[day], key=lambda e: (e['ticker'], e['selection'])):
            value = current_marks()
            key = e['secid'] + ':' + e['selection']
            if value is None:
                unresolved.append({'date': day, 'kind': 'entry_budget', 'key': key, 'reason': 'unknown_current_liquidation_equity'})
                continue
            legs, error = inspect_legs(e, day, quotes, entry=True)
            if error:
                unfilled.append({'date': day, 'key': key, 'reason': error})
                continue
            equity = cash + value
            per_contract = 100 * sum(float(r['best_offer']) for r in legs) + 2 * FEE
            quantity = math.floor(min(BUDGET * max(0, equity), max(0, cash)) / per_contract)
            if quantity < 1:
                unfilled.append({'date': day, 'key': key, 'reason': 'whole_straddle_exceeds_budget_or_cash'})
                continue
            cost = quantity * per_contract
            premium = quantity * 100 * sum(float(r['best_offer']) for r in legs)
            entry_fee = quantity * 2 * FEE
            cash -= cost
            if cash < -1e-8:
                raise ValueError('Hidden borrowing at entry')
            premium_total += premium; actual_fees += entry_fee
            held[key] = {'event': e, 'quantity': quantity, 'entry_factor': float(legs[0]['cfadj']),
                         'entry_strike': float(legs[0]['strike_price']) / 1000,
                         'last_quantity': quantity, 'cost': cost, 'premium': premium, 'entry_fees': entry_fee}
        total = 0.
        known = True
        for key, p in held.items():
            value, quantity, error = position_mark(p, day, quotes)
            if error:
                known = False
                unresolved.append({'date': day, 'kind': 'mark', 'key': key, 'reason': error})
            else:
                total += value
                if quantity != p['last_quantity']:
                    adjustments.append({'date': day, 'key': key, 'old_quantity': p['last_quantity'], 'new_quantity': quantity})
                    p['last_quantity'] = quantity
        daily.append({'date': day, 'cash': cash, 'nav': cash + total if known else None,
                      'option_liquidation_value': total if known else None, 'open_positions': len(held)})
        previous = day
    return {'mode': mode, 'daily': daily, 'trades': trades, 'unfilled': unfilled,
            'unresolved': unresolved, 'adjustments': adjustments, 'cash_accrual': accrual,
            'option_premium_paid': premium_total, 'actual_option_fees': actual_fees,
            'final_cash': cash, 'final_open_positions': list(held),
            'complete_account': not unresolved and not held and all(r['nav'] is not None for r in daily)}


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / 'freeze.json'
    if target.exists():
        raise ValueError('Existing account freeze must be preserved')
    protocol = json.loads((DATA / 'options_account_protocol_freeze.json').read_text())
    for name, expected in protocol['hashes'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('Protocol/prediction input changed: ' + name)
    manifest = json.loads((DATA / 'held_contract_history/manifest.json').read_text())
    if manifest['pending'] or len(manifest['completed']) != 6:
        raise ValueError('Incomplete contract acquisition')
    fixed = set((DATA / 'test_selected_optionids.txt').read_text().split())
    quote_fields = ('secid', 'cp_flag', 'exdate', 'ss_flag', 'contract_size', 'exercise_style',
                    'am_settlement', 'cfadj', 'best_bid', 'best_offer', 'strike_price')
    quotes = {}
    sources = []
    for batch in manifest['completed']:
        path = ROOT / batch['local_file']
        if sha(path) != batch['sha256'] or path.stat().st_size > 10000000:
            raise ValueError('Raw history hash/size mismatch')
        sources.append(path)
        with gzip.open(path, 'rt', newline='') as f:
            reader = csv.DictReader(f)
            if len(reader.fieldnames) != len(set(reader.fieldnames)):
                raise ValueError('Duplicate history header')
            count = 0
            for r in reader:
                count += 1
                if count > 100000 or r['optionid'] not in fixed:
                    raise ValueError('Unexpected history scope')
                key = r['date'], r['optionid']
                if key in quotes:
                    raise ValueError('Duplicate exact-contract date')
                quotes[key] = {k: r[k] for k in quote_fields}
            if count != batch['rows']:
                raise ValueError('History row count differs')
    with gzip.open(DATA / 'security_prices.csv.gz', 'rt') as f:
        calendar = sorted(r['date'] for r in csv.DictReader(f) if r['secid'] == '109820')
    events = json.loads((ROOT / 'output/wrds_staples_volatility/frozen_predictions.json').read_text())['events']
    test = []
    for raw in events:
        if raw['split'] != 'test':
            continue
        e = dict(raw); i = calendar.index(e['selection'])
        if i + 23 >= len(calendar):
            raise ValueError('Frozen event lacks required fixed exit session')
        e.update(entry=calendar[i+2], exit=calendar[i+23])
        if e['exit'] >= e['expiry']:
            raise ValueError('Fixed exit reaches expiry')
        test.append(e)
    dates = [d for d in calendar if '2020-01-01' <= d <= '2025-08-29']
    bil_file = ROOT / 'data/acquired/etf_history_20261119/BIL.json'
    cash = stock_prices(bil_file)
    if any(d not in cash for d in dates):
        raise ValueError('Missing cash proxy session')
    # Save normalized data separately so the immutable freeze is compact and auditable.
    quote_path = OUT / 'held_quotes.json'
    quote_path.write_text(json.dumps([{'date': d, 'optionid': oid, **r} for (d, oid), r in sorted(quotes.items())], allow_nan=False))
    sources += [Path(__file__), ROOT / 'src/volatility_options_pilot.py', bil_file,
                DATA / 'held_contract_history/manifest.json', DATA / 'security_prices.csv.gz', quote_path]
    freeze = {'frozen_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
              'original_protocol_freeze': protocol, 'events': test, 'dates': dates,
              'cash_proxy': {d: cash[d] for d in dates},
              'hashes': {str(p.relative_to(ROOT)): sha(p) for p in sources},
              'quote_rows': len(quotes), 'exact_ids_returned': len({oid for d, oid in quotes}),
              'valuation_interpretation': 'Recorded bid liquidation value less specified closing commissions; actual cash fees charged once at execution.',
              'payoffs_computed': False}
    target.write_text(json.dumps(freeze, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'frozen_events': len(test), 'quote_rows': len(quotes), 'calendar_sessions': len(dates)}))


def metrics(account, cash_proxy):
    daily = account['daily']; final = daily[-1]['nav']
    total = final / START - 1 if final is not None else None
    years = (dt.date.fromisoformat(daily[-1]['date'])-dt.date.fromisoformat(daily[0]['date'])).days / 365.25
    complete_marks = all(r['nav'] is not None and r['nav'] > 0 for r in daily)
    volatility = sharpe = drawdown = active = None
    if complete_marks:
        rets = np.array([b['nav']/a['nav']-1 for a, b in zip(daily, daily[1:])])
        cash = np.array([cash_proxy[b['date']]/cash_proxy[a['date']]-1 for a, b in zip(daily, daily[1:])])
        volatility = float(np.std(rets, ddof=1)*math.sqrt(252))
        excess = rets - cash
        std = float(np.std(excess, ddof=1))
        sharpe = float(np.mean(excess)/std*math.sqrt(252)) if std > 1e-14 else None
        peak = START; drawdown = 0.
        for r in daily:
            peak = max(peak, r['nav']); drawdown = min(drawdown, r['nav']/peak-1)
        active = float(np.mean([r['option_liquidation_value']/r['nav'] for r in daily]))
    return {'final_nav': final, 'total_return': total,
            'cagr': (final/START)**(1/years)-1 if final is not None and final > 0 else None,
            'annual_volatility': volatility, 'cash_excess_sharpe': sharpe, 'maximum_drawdown': drawdown,
            'mean_liquidation_option_exposure': active, 'trades': len(account['trades']),
            'unfilled': len(account['unfilled']), 'unresolved': len(account['unresolved']),
            'adjustments': len(account['adjustments']), 'premium': account['option_premium_paid'],
            'fees': account['actual_option_fees'], 'cash_accrual': account['cash_accrual'],
            'final_cash': account['final_cash'], 'final_open_positions': len(account['final_open_positions']),
            'complete_account': account['complete_account']}


def monthly(account):
    ends = {}
    for r in account['daily']:
        ends[r['date'][:7]] = r['nav']
    result = {}; previous = START
    for month, nav in sorted(ends.items()):
        result[month] = nav/previous-1 if nav is not None and previous is not None and previous > 0 else None
        previous = nav
    return result


def evaluate():
    if (OUT / 'results.json').exists():
        raise ValueError('Existing account results must be preserved')
    freeze_path = OUT / 'freeze.json'
    frozen = json.loads(freeze_path.read_text())
    for name, expected in frozen['hashes'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('Frozen implementation/data changed: ' + name)
    raw = json.loads((OUT / 'held_quotes.json').read_text())
    quotes = {(r['date'], r['optionid']): r for r in raw}
    staples = [e for e in frozen['events'] if e['ticker'] != 'SPY']
    control = [e for e in frozen['events'] if e['ticker'] == 'SPY']
    accounts = {n: simulate(staples, quotes, frozen['dates'], frozen['cash_proxy'], n) for n in NAMES}
    accounts['spy_control'] = simulate(control, quotes, frozen['dates'], frozen['cash_proxy'], 'augmented')
    summary = {n: metrics(a, frozen['cash_proxy']) for n, a in accounts.items()}
    comparisons = {}
    monthlies = {n: monthly(a) for n, a in accounts.items()}
    months = sorted(monthlies['augmented']); rng = np.random.default_rng(17)
    block = 12
    draws = []
    for _ in range(5000):
        indices = []
        while len(indices) < len(months):
            start = int(rng.integers(0, len(months)-block+1))
            indices.extend(range(start, start+block))
        draws.append(indices[:len(months)])
    for n in ('iv', 'own', 'always', 'cash'):
        valid = accounts['augmented']['complete_account'] and accounts[n]['complete_account']
        if not valid or any(monthlies[k][m] is None for k in ('augmented', n) for m in months):
            comparisons[n] = {'assessable': False, 'reason': 'incomplete account or monthly NAV'}
            continue
        difference = np.array([monthlies['augmented'][m]-monthlies[n][m] for m in months])
        resampled = np.mean(difference[np.array(draws)], axis=1)
        comparisons[n] = {'assessable': True, 'mean_monthly_improvement': float(np.mean(difference)),
                          'lower_one_sided_98_75': float(np.sort(resampled)[62]),
                          'higher_net_cagr': summary['augmented']['cagr'] > summary[n]['cagr']}
    passed = (summary['augmented']['trades'] > 0 and accounts['augmented']['complete_account']
              and all(c.get('assessable') and c['higher_net_cagr'] and c['mean_monthly_improvement'] > 0
                      and c['lower_one_sided_98_75'] > 0 for c in comparisons.values()))
    account_files = {}
    for n, a in accounts.items():
        p = OUT / (n + '_account.json'); p.write_text(json.dumps(a, indent=2, allow_nan=False)+'\n')
        account_files[n] = {'path': str(p.relative_to(ROOT)), 'sha256': sha(p)}
    result = {'scored_at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'freeze_sha256': sha(freeze_path),
              'summary': summary, 'comparisons': comparisons, 'numerical_profit_screen_pass': passed,
              'independent_audit_pass': False, 'executable_capacity_verified': False,
              'working_trading_edge_verified': False, 'account_files': account_files,
              'note': 'Counterfactual quote fills and BIL cash-yield proxy; incomplete accounts are not silently discarded.'}
    (OUT / 'results.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k != 'account_files'}, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=('prepare', 'evaluate')); args = p.parse_args()
    (prepare if args.command == 'prepare' else evaluate)()
