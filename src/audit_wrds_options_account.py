"""Independent Decimal-cash replay of the fixed WRDS accounts from raw exports."""
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from decimal import Decimal, ROUND_FLOOR
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/wrds_options_20261124'
OUT = ROOT / 'output/wrds_options_account'
D = Decimal


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def near(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-5), (a, b)


def positive(x):
    try:
        return D(x).is_finite() and D(x) > 0
    except Exception:
        return False


def main():
    freeze_path = OUT / 'freeze.json'
    frozen = json.loads(freeze_path.read_text())
    result = json.loads((OUT / 'results.json').read_text())
    assert result['freeze_sha256'] == sha(freeze_path)
    for name, value in frozen['hashes'].items():
        assert sha(ROOT / name) == value, name
    for name, value in frozen['original_protocol_freeze']['hashes'].items():
        assert sha(ROOT / name) == value, name
    manifest = json.loads((DATA / 'held_contract_history/manifest.json').read_text())
    raw = {}
    for b in manifest['completed']:
        source = ROOT / b['local_file']; assert sha(source) == b['sha256']
        with gzip.open(source, 'rt', newline='') as f:
            count = 0
            for r in csv.DictReader(f):
                key = r['date'], r['optionid']; assert key not in raw
                raw[key] = r; count += 1
            assert count == b['rows']
    normalized = json.loads((OUT / 'held_quotes.json').read_text())
    assert len(raw) == len(normalized) == 301161
    for r in normalized:
        original = raw[(r['date'], r['optionid'])]
        assert all(original[k] == value for k, value in r.items())
    with gzip.open(DATA / 'security_prices.csv.gz', 'rt') as f:
        calendar = sorted(r['date'] for r in csv.DictReader(f) if r['secid'] == '109820')
    for e in frozen['events']:
        i = calendar.index(e['selection'])
        assert (e['entry'], e['exit']) == (calendar[i+2], calendar[i+23])
        assert e['selection'] < e['entry'] < e['exit'] < e['expiry']
    def legs(event, day, purchase=False):
        if day >= event['expiry']:
            return None
        q = [raw.get((day, event[k])) for k in ('call_optionid', 'put_optionid')]
        if any(r is None for r in q):
            return None
        for r, kind in zip(q, ('C', 'P')):
            if (r['secid'], r['cp_flag'], r['exdate']) != (event['secid'], kind, event['expiry']):
                return None
            if (r['ss_flag'], r['contract_size'], r['exercise_style'], r['am_settlement']) != ('0', '100', 'A', '0'):
                return None
            if not all(positive(r[k]) for k in ('cfadj', 'strike_price', 'best_bid')):
                return None
            if positive(r['best_offer']) and D(r['best_bid']) > D(r['best_offer']):
                return None
            if purchase and not positive(r['best_offer']):
                return None
        if D(q[0]['cfadj']) != D(q[1]['cfadj']) or D(q[0]['strike_price']) != D(q[1]['strike_price']):
            return None
        return q
    def liquidation(p, day):
        q = legs(p['e'], day)
        if q is None:
            return None
        ratio = D(q[0]['cfadj'])/p['factor']
        quantity = p['n'] * ratio
        if abs(quantity-quantity.to_integral_value()) > D('0.00000001'):
            return None
        n = int(quantity.to_integral_value())
        if n <= 0 or abs(D(q[0]['strike_price'])/1000*ratio-p['strike']) > D('.005'):
            return None
        return D(100)*n*sum(D(r['best_bid']) for r in q) - D('1.30')*n, n
    audits = {}
    for name, record in result['account_files'].items():
        path = ROOT / record['path']; assert sha(path) == record['sha256']
        account = json.loads(path.read_text())
        mode = 'augmented' if name == 'spy_control' else name
        events = [e for e in frozen['events'] if (e['ticker'] == 'SPY') == (name == 'spy_control')]
        scheduled = defaultdict(list)
        for e in events:
            yes = mode == 'always' or mode != 'cash' and math.sqrt(e['predictions'][mode]) > e['provider_iv']
            if yes: scheduled[e['entry']].append(e)
        cash = D(100000); held = {}; finished = []; missing = unfilled = 0
        fees = premium = interest_total = D(0); previous = None; max_error = 0.
        for day, observed in zip(frozen['dates'], account['daily']):
            assert observed['date'] == day
            if previous:
                interest = cash*(D(str(frozen['cash_proxy'][day]))/D(str(frozen['cash_proxy'][previous]))-1)
                cash += interest; interest_total += interest
            for key, p in list(held.items()):
                if p['e']['exit'] != day: continue
                value = liquidation(p, day)
                if value is None:
                    missing += 1; continue
                net, n = value; cash += net; fees += D('1.30')*n
                finished.append((p, net, n)); del held[key]
            for e in sorted(scheduled[day], key=lambda e:(e['ticker'], e['selection'])):
                marks = [liquidation(p, day) for p in held.values()]
                if any(m is None for m in marks):
                    missing += 1; continue
                q = legs(e, day, purchase=True)
                if q is None:
                    unfilled += 1; continue
                current = cash + sum(m[0] for m in marks)
                unit = D(100)*sum(D(r['best_offer']) for r in q) + D('1.30')
                n = int((min(D('.025')*max(D(0), current), max(D(0), cash))/unit).to_integral_value(rounding=ROUND_FLOOR))
                if n < 1:
                    unfilled += 1; continue
                cost = unit*n; cash -= cost
                assert cash >= 0
                fees += D('1.30')*n; premium += cost-D('1.30')*n
                held[e['secid']+':'+e['selection']] = {'e':e, 'n':n, 'factor':D(q[0]['cfadj']),
                                                       'strike':D(q[0]['strike_price'])/1000, 'cost':cost}
            marks = [liquidation(p, day) for p in held.values()]
            missing += sum(m is None for m in marks)
            expected = cash+sum(m[0] for m in marks) if all(m is not None for m in marks) else None
            assert (expected is None) == (observed['nav'] is None)
            if expected is not None:
                near(expected, observed['nav']); max_error = max(max_error, abs(float(expected)-observed['nav']))
            near(cash, observed['cash']); previous = day
        assert len(finished) == len(account['trades'])
        for (p, proceeds, n), trade in zip(finished, account['trades']):
            assert trade['event'] == p['e'] and trade['entry_quantity'] == p['n'] and trade['exit_quantity'] == n
            near(proceeds-p['cost'], trade['net_option_pnl'])
        assert missing == len(account['unresolved']) and unfilled == len(account['unfilled'])
        assert sorted(held) == sorted(account['final_open_positions'])
        near(cash, account['final_cash']); near(fees, account['actual_option_fees'])
        near(premium, account['option_premium_paid']); near(interest_total, account['cash_accrual'])
        complete = missing == 0 and not held
        assert complete == account['complete_account']
        audits[name] = {'daily_rows':len(account['daily']), 'completed_trades':len(finished),
                        'unresolved_records':missing, 'complete_account':complete,
                        'maximum_known_nav_replay_error_dollars':max_error}
    assert result['numerical_profit_screen_pass'] is False
    assert any(not v['complete_account'] for k,v in audits.items() if k != 'spy_control')
    out = {'audited_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,
           'raw_history_rows':len(raw),'normalized_rows_verified_against_raw':True,
           'accounts':audits,'results_sha256':sha(OUT/'results.json'),
           'working_trading_edge_verified':False,
           'scope':'Independent raw-source Decimal cash replay, exact IDs/causal dates, integer budgets, fees, daily known/unknown NAV, unresolved positions and trades. No account-engine import; missing-data screen failure independently reproduced.'}
    (OUT/'independent_audit.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))


if __name__ == '__main__':
    main()
