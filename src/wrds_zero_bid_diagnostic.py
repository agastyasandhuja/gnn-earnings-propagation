"""Post-result event economics; never an executable portfolio or profit screen."""
import datetime as dt
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output/wrds_zero_bid_diagnostic'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def number(value, zero=False):
    try:
        value = float(value)
        return value if math.isfinite(value) and (value >= 0 if zero else value > 0) else None
    except (ValueError, TypeError):
        return None


def economics(event, quotes, cash):
    rows = []
    for day in (event['entry'], event['exit']):
        pair = []
        for key, cp in (('call_optionid', 'C'), ('put_optionid', 'P')):
            r = quotes.get((day, event[key]))
            if r is None:
                raise ValueError('missing_quote')
            if (r['secid'], r['cp_flag'], r['exdate']) != (event['secid'], cp, event['expiry']):
                raise ValueError('incompatible_identity')
            if (r['ss_flag'], r['contract_size'], r['exercise_style'], r['am_settlement']) != ('0', '100', 'A', '0'):
                raise ValueError('unverified_convention')
            bid = number(r['best_bid'], zero=day == event['exit'])
            ask, factor, strike = (number(r[k]) for k in ('best_offer', 'cfadj', 'strike_price'))
            if any(v is None for v in (bid, ask, factor, strike)) or bid > ask:
                raise ValueError('missing_invalid_or_crossed_quote')
            pair.append({'bid': bid, 'ask': ask, 'factor': factor, 'strike': strike})
        if pair[0]['factor'] != pair[1]['factor'] or pair[0]['strike'] != pair[1]['strike']:
            raise ValueError('unequal_leg_action')
        rows.append(pair)
    entry, exit_rows = rows
    quantity = exit_rows[0]['factor'] / entry[0]['factor']
    if quantity <= 0 or not math.isclose(quantity, round(quantity), abs_tol=1e-8, rel_tol=0):
        raise ValueError('noninteger_adjusted_contract')
    quantity = round(quantity)
    if not math.isclose(exit_rows[0]['strike'] * quantity / 1000,
                        entry[0]['strike'] / 1000, abs_tol=.005, rel_tol=0):
        raise ValueError('incompatible_split_strike')
    carry = cash[event['exit']] / cash[event['entry']] - 1
    scenarios = {}
    for scenario in ('zero_recovery', 'frictionless_midpoint'):
        if scenario == 'zero_recovery':
            cost = 100 * sum(r['ask'] for r in entry) + 1.30
            recovery = 100 * quantity * sum(r['bid'] for r in exit_rows) - 1.30 * quantity
        else:
            cost = 50 * sum(r['bid'] + r['ask'] for r in entry)
            recovery = 50 * quantity * sum(r['bid'] + r['ask'] for r in exit_rows)
        scenarios[scenario] = {'entry_cost': cost, 'exit_recovery': recovery,
                               'net_option_pnl': recovery-cost,
                               'event_return': recovery/cost-1,
                               'cash_relative_return': recovery/cost-1-carry}
    return {'exit_quantity': quantity, 'observed_zero_bid_exit_legs': sum(r['bid'] == 0 for r in exit_rows),
            'cash_return': carry, 'scenarios': scenarios}


def aggregate(rows):
    by_issuer = defaultdict(list)
    for row in rows:
        by_issuer[row['ticker']].append(row)
    result = {'eligible_events': len(rows), 'issuers': len(by_issuer),
              'events_with_zero_bid_exit': sum(r['observed_zero_bid_exit_legs'] > 0 for r in rows),
              'zero_bid_exit_legs': sum(r['observed_zero_bid_exit_legs'] for r in rows), 'scenarios': {}}
    for scenario in ('zero_recovery', 'frictionless_midpoint'):
        issuer_means = {ticker: {metric: sum(r['scenarios'][scenario][metric] for r in group)/len(group)
                                 for metric in ('event_return', 'cash_relative_return')}
                        for ticker, group in by_issuer.items()}
        result['scenarios'][scenario] = {
            'issuer_equal_event_return': sum(r['event_return'] for r in issuer_means.values())/len(issuer_means) if rows else None,
            'issuer_equal_cash_relative_return': sum(r['cash_relative_return'] for r in issuer_means.values())/len(issuer_means) if rows else None,
            'one_initial_contract_pnl_subtotal': sum(r['scenarios'][scenario]['net_option_pnl'] for r in rows),
            'issuer_means': issuer_means}
    return result


def run():
    result_path = OUT / 'results.json'
    if result_path.exists():
        raise ValueError('Preserve first diagnostic output')
    protocol = json.loads((OUT/'protocol_freeze.json').read_text())
    for name, expected in protocol['hashes'].items():
        if sha(ROOT/name) != expected:
            raise ValueError('Frozen input changed: '+name)
    frozen = json.loads((ROOT/'output/wrds_options_account/freeze.json').read_text())
    # Verify the original source and implementation freeze without altering it.
    for name, expected in frozen['hashes'].items():
        if sha(ROOT/name) != expected:
            raise ValueError('Original account input changed: '+name)
    source = json.loads((ROOT/'output/wrds_options_account/held_quotes.json').read_text())
    quotes = {(r['date'], r['optionid']): r for r in source}
    if len(quotes) != len(source):
        raise ValueError('Duplicate exact contract/date')
    rows, exclusions = [], []
    for event in frozen['events']:
        groups = ['spy_control'] if event['ticker'] == 'SPY' else ['always']
        models = ['augmented'] if event['ticker'] == 'SPY' else ['augmented', 'iv', 'own']
        signals = [m for m in models if math.sqrt(event['predictions'][m]) > event['provider_iv']]
        if event['ticker'] == 'SPY':
            groups = ['spy_control'] if signals else []
        else:
            groups += signals
        identity = {k:event[k] for k in ('ticker','secid','selection','entry','exit','expiry','call_optionid','put_optionid')}
        try:
            calc = economics(event, quotes, frozen['cash_proxy'])
        except ValueError as error:
            exclusions.append({**identity, 'groups': groups, 'reason': str(error)})
            continue
        rows.append({**identity, 'groups': groups, **calc})
    groups = {}
    for group in ('augmented','iv','own','always','spy_control'):
        selected = [r for r in rows if group in r['groups']]
        excluded = [r for r in exclusions if group in r['groups']]
        groups[group] = {**aggregate(selected), 'unresolved_events':len(excluded),
                         'planned_events':len(selected)+len(excluded),
                         'years':{str(y):aggregate([r for r in selected if r['selection'][:4] == str(y)]) for y in range(2020,2026)}}
    result = {'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(), 'post_result_diagnostic':True,
              'executable_account':False, 'working_trading_edge_verified':False,
              'protocol_freeze_sha256':sha(OUT/'protocol_freeze.json'), 'code_sha256':sha(Path(__file__)),
              'events_considered':len(frozen['events']), 'groups':groups, 'exclusions':exclusions, 'events':rows}
    result_path.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'events_considered':result['events_considered'], 'groups':{
        k:{a:b for a,b in v.items() if a not in ('years',)} for k,v in groups.items()}},indent=2))


if __name__ == '__main__':
    run()
