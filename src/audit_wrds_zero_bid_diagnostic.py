"""Independent original-CSV, Decimal event-payoff reconstruction."""
import csv
import datetime as dt
import gzip
import hashlib
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'output/wrds_zero_bid_diagnostic'
D = Decimal


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def close(a, b):
    if a is None or b is None:
        assert a is b
    else:
        assert abs(float(a)-float(b)) <= max(1e-8, abs(float(a))*1e-10), (a, b)


def reconstruct(e, raw, cash):
    pairs = []
    for day in (e['entry'], e['exit']):
        legs = []
        for oid, cp in ((e['call_optionid'], 'C'), (e['put_optionid'], 'P')):
            r = raw.get((day, oid))
            if r is None:
                return None
            if (r['secid'], r['cp_flag'], r['exdate'], r['ss_flag'], r['contract_size'], r['exercise_style'], r['am_settlement']) != (e['secid'], cp, e['expiry'], '0', '100', 'A', '0'):
                return None
            try:
                bid, ask, factor, strike = [D(r[k]) for k in ('best_bid','best_offer','cfadj','strike_price')]
            except InvalidOperation:
                return None
            if not all(x.is_finite() for x in (bid,ask,factor,strike)):
                return None
            if bid < 0 or (day == e['entry'] and bid == 0) or min(ask,factor,strike) <= 0 or bid > ask:
                return None
            legs.append((bid,ask,factor,strike))
        if legs[0][2:] != legs[1][2:]:
            return None
        pairs.append(legs)
    start, end = pairs
    quantity = end[0][2]/start[0][2]
    if quantity != quantity.to_integral_value() or abs(end[0][3]*quantity-start[0][3]) > D('5'):
        return None
    carry = D(str(cash[e['exit']]))/D(str(cash[e['entry']]))-1
    buy = sum(r[1] for r in start)*100+D('1.30')
    sell = sum(r[0] for r in end)*100*quantity-D('1.30')*quantity
    mid_buy = sum(r[0]+r[1] for r in start)*50
    mid_sell = sum(r[0]+r[1] for r in end)*50*quantity
    return {'quantity':quantity,'zero':sum(r[0] == 0 for r in end),'carry':carry,
            'scenarios':{name:{'entry_cost':cost,'exit_recovery':recovery,
                         'net_option_pnl':recovery-cost,'event_return':recovery/cost-1,
                         'cash_relative_return':recovery/cost-1-carry}
                         for name,cost,recovery in (('zero_recovery',buy,sell),('frictionless_midpoint',mid_buy,mid_sell))}}


def check_aggregate(saved, selected):
    assert saved['eligible_events'] == len(selected)
    issuers = defaultdict(list)
    for row in selected:
        issuers[row['ticker']].append(row['calc'])
    assert saved['issuers'] == len(issuers)
    assert saved['zero_bid_exit_legs'] == sum(r['calc']['zero'] for r in selected)
    assert saved['events_with_zero_bid_exit'] == sum(r['calc']['zero'] > 0 for r in selected)
    for name, summary in saved['scenarios'].items():
        for metric in ('event_return','cash_relative_return'):
            issuer_values = []
            for issuer, rows in issuers.items():
                mean = sum(r['scenarios'][name][metric] for r in rows)/len(rows)
                close(mean, summary['issuer_means'][issuer][metric])
                issuer_values.append(mean)
            close(sum(issuer_values)/len(issuer_values) if issuer_values else None,
                  summary['issuer_equal_'+metric])
        close(sum(r['calc']['scenarios'][name]['net_option_pnl'] for r in selected),
              summary['one_initial_contract_pnl_subtotal'])


def run():
    result_path = OUT/'results.json'
    result = json.loads(result_path.read_text())
    protocol_path = OUT/'protocol_freeze.json'
    assert sha(protocol_path) == result['protocol_freeze_sha256']
    assert sha(ROOT/'src/wrds_zero_bid_diagnostic.py') == result['code_sha256']
    for name, value in json.loads(protocol_path.read_text())['hashes'].items():
        assert sha(ROOT/name) == value
    frozen = json.loads((ROOT/'output/wrds_options_account/freeze.json').read_text())
    manifest = json.loads((ROOT/'data/acquired/wrds_options_20261124/held_contract_history/manifest.json').read_text())
    raw = {}
    for batch in manifest['completed']:
        path = ROOT/batch['local_file']; assert sha(path) == batch['sha256']
        with gzip.open(path,'rt',newline='') as stream:
            count = 0
            for r in csv.DictReader(stream):
                key = r['date'],r['optionid']; assert key not in raw
                raw[key] = r; count += 1
        assert count == batch['rows']
    kept = {(r['secid'],r['selection']):r for r in result['events']}
    excluded = {(r['secid'],r['selection']):r for r in result['exclusions']}
    assert len(kept)+len(excluded) == result['events_considered'] == len(frozen['events'])
    checks = []
    for e in frozen['events']:
        key = e['secid'],e['selection']
        model_names = ['augmented'] if e['ticker'] == 'SPY' else ['augmented','iv','own']
        positive = [n for n in model_names if D(str(e['predictions'][n])).sqrt() > D(str(e['provider_iv']))]
        groups = (['spy_control'] if positive else []) if e['ticker'] == 'SPY' else ['always']+positive
        calc = reconstruct(e,raw,frozen['cash_proxy'])
        saved = kept.get(key) if calc else excluded.get(key)
        assert saved and saved['groups'] == groups
        if not calc:
            continue
        assert saved['exit_quantity'] == calc['quantity']
        assert saved['observed_zero_bid_exit_legs'] == calc['zero']
        close(saved['cash_return'],calc['carry'])
        for scenario, values in calc['scenarios'].items():
            for metric, value in values.items():
                close(value,saved['scenarios'][scenario][metric])
        checks.append({'ticker':e['ticker'],'year':e['selection'][:4],'groups':groups,'calc':calc})
    for group, saved in result['groups'].items():
        selected = [r for r in checks if group in r['groups']]
        check_aggregate(saved,selected)
        missing = sum(group in r['groups'] for r in excluded.values())
        assert saved['unresolved_events'] == missing
        assert saved['planned_events'] == len(selected)+missing
        for year, summary in saved['years'].items():
            check_aggregate(summary,[r for r in selected if r['year'] == year])
    assert not result['working_trading_edge_verified'] and not result['executable_account']
    record = {'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,
              'raw_rows':len(raw),'planned_events_verified':len(frozen['events']),
              'eligible_events_verified':len(checks),'explicit_exclusions_verified':len(excluded),
              'groups_and_yearly_aggregates_verified':True,'results_sha256':sha(result_path),
              'scope':'Independent raw gzip/CSV, Decimal contract payoff and carry arithmetic; no diagnostic-engine import.',
              'working_trading_edge_verified':False}
    (OUT/'independent_audit.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(record,indent=2))


if __name__ == '__main__':
    run()
