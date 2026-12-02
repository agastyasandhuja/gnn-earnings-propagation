"""First-session-close accounts; raw quality failures remain unresolved."""
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

import duckdb
import numpy as np

from wrds_customer_momentum_accounts_recovered import rebalance, summary

ROOT = Path(__file__).resolve().parents[1]
FORM = ROOT / 'output/wrds_customer_first_close_v1'
OLD = ROOT / 'output/wrds_customer_momentum_identity_v2'
DATA = ROOT / 'data/acquired/wrds_customer_first_close_20261126'
RECOVERY = ROOT / 'data/acquired/wrds_customer_daily_recovery_20261125'
OUT = FORM / 'accounts_v1'
COST = .0025
PHASES = {'development': (24060, 24155), 'validation': (24156, 24227), 'evaluation': (24228, 24311)}


def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def quote_error(row):
    if row is None: return 'missing_first_session_observation'
    if row['variants'] != 1: return 'ambiguous_first_session_observation'
    if row['price'] is None or not math.isfinite(row['price']) or row['price'] <= 0: return 'invalid_first_close'
    if row['priceflag'] != 'TR': return 'unavailable_actual_first_close'
    if row['trading_status'] != 'A' or row['conditional_type'] != 'RW': return 'not_active_regular_way'
    return None


def bridge_error(row, prior_quote, previous_session):
    error = quote_error(row)
    if error: return error
    r = row['ret']
    if r is None or not math.isfinite(r) or r <= -1: return 'invalid_first_session_return'
    if row['missing_flag'] != 'NA': return 'first_return_missing_flag_' + str(row['missing_flag'])
    if row['duration_flag'] not in ('D1', 'D2', 'D3', 'D4', 'DU'): return 'not_single_session_return'
    if row['delisting_flag'] != 'N': return 'first_session_delisting_unresolved'
    if row['previous_date'] != previous_session or row['previous_priceflag'] != 'TR': return 'previous_actual_trade_unverified'
    p = row['previous_price']
    if p is None or not math.isfinite(p) or p <= 0: return 'invalid_previous_trade'
    if prior_quote is None or prior_quote['variants'] != 1: return 'prior_monthly_quote_missing_or_ambiguous'
    if prior_quote['priceflag'] != 'TR' or prior_quote['price_date'] != previous_session: return 'prior_monthly_actual_trade_unverified'
    base = prior_quote['price']
    if base is None or not math.isfinite(base) or base <= 0 or not math.isclose(base, p, rel_tol=1e-8, abs_tol=5e-6):
        return 'daily_monthly_previous_price_conflict'
    return None


def equity_account(periods, targets, first, monthly_quotes, returns, calendar, rf, mode):
    assets = {}; cash = 100000.; previous = cash; failed = False; fees = turnover = 0.
    records = []; unfilled = []; unresolved = []; terminal = []; endpoint = []; bridges = []
    for h in periods:
        if failed:
            records.append({'period': h, 'nav': None, 'monthly_return': None}); continue
        first_day, last_day, sessions = calendar[h]
        day_factor = (1 + rf[h]) ** (1 / sessions)
        tail_factor = (1 + rf[h]) / day_factor
        bad = []
        for p in assets:
            err = bridge_error(first.get((p, h)), monthly_quotes.get((p, h - 1)), calendar[h - 1][1])
            if err: bad.append((p, err))
        if bad:
            unresolved += [{'period': h, 'kind': 'existing_first_close', 'permno': p, 'reason': e} for p, e in bad]
            failed = True; records.append({'period': h, 'nav': None, 'monthly_return': None}); continue
        # Existing assets earn day one before the closing rebalance. New entries do not.
        for p in assets: assets[p] *= 1 + first[p, h]['ret']
        cash *= day_factor
        desired = targets.get(h, {}).get(mode, {})
        fill = {}
        for p, w in desired.items():
            err = quote_error(first.get((p, h)))
            if err: unfilled.append({'period': h, 'permno': p, 'target_weight': w, 'reason': err})
            else: fill[p] = w
        assets, cash, fee, traded = rebalance(assets, cash, fill, COST)
        fees += fee; turnover += traded
        cash_fraction = cash / (cash + math.fsum(assets.values()))
        bad = []; tails = {}
        for p in assets:
            err = bridge_error(first.get((p, h)), monthly_quotes.get((p, h - 1)), calendar[h - 1][1])
            if err: bad.append((p, err)); continue
            r = returns.get((p, h))
            if r is None or r['variants'] != 1: bad.append((p, 'missing_or_ambiguous_monthly_return')); continue
            ret, flag, deletion = r['ret'], r['retflag'], r['delflag']
            if ret is None or not math.isfinite(ret) or ret < -1: err = 'invalid_monthly_return'
            elif flag not in ('CR', 'DE', 'EP'): err = 'unverified_monthly_flag_' + str(flag)
            elif flag == 'DE' and deletion not in ('A', 'P'): err = 'unverified_delisting_return_' + str(deletion)
            if err: bad.append((p, err)); continue
            tails[p] = (1 + ret) / (1 + first[p, h]['ret'])
        if bad:
            unresolved += [{'period': h, 'kind': 'held_tail_outcome', 'permno': p, 'reason': e} for p, e in bad]
            failed = True; records.append({'period': h, 'nav': None, 'monthly_return': None}); continue
        cash *= tail_factor; remaining = {}
        for p, value in assets.items():
            r = returns[p, h]; end = value * tails[p]
            bridges.append({'period': h, 'permno': p, 'first_session_return': first[p, h]['ret'],
                            'monthly_return': r['ret'], 'remaining_month_growth': tails[p]})
            if r['retflag'] == 'EP': endpoint.append({'period': h, 'permno': p, 'full_month_return': r['ret']})
            if r['retflag'] == 'DE':
                cash += end
                terminal.append({'period': h, 'permno': p, 'end_value_credited_to_cash': end,
                                 'cash_receipt_timing_independently_verified': False})
            elif end > 0: remaining[p] = end
        assets = remaining; final_fee = 0.
        if h == periods[-1] and assets:
            for p in assets:
                q = monthly_quotes.get((p, h)); err = None
                if q is None or q['variants'] != 1: err = 'missing_or_ambiguous_final_quote'
                elif q['price'] is None or not math.isfinite(q['price']) or q['price'] <= 0: err = 'invalid_final_price'
                elif q['priceflag'] != 'TR' or q['price_date'] != last_day: err = 'unavailable_actual_final_close'
                elif q['trading_status'] != 'A' or q['conditional_type'] != 'RW': err = 'final_not_active_regular_way'
                if err: bad.append((p, err))
            if bad:
                unresolved += [{'period': h, 'kind': 'final_liquidation', 'permno': p, 'reason': e} for p, e in bad]
                failed = True; records.append({'period': h, 'nav': None, 'monthly_return': None}); continue
            final_fee = COST * math.fsum(assets.values()); fees += final_fee
            turnover += math.fsum(assets.values()) / (cash + math.fsum(assets.values()))
            cash += math.fsum(assets.values()) - final_fee; assets = {}
        nav = cash + math.fsum(assets.values())
        records.append({'period': h, 'nav': nav, 'monthly_return': nav / previous - 1, 'fees': fee + final_fee,
                        'turnover': traded, 'initial_cash_fraction': cash_fraction,
                        'planned_names': len(desired), 'filled_names': len(fill)})
        previous = nav
    return {'mode': mode, 'monthly': records, 'fees': fees, 'turnover': turnover,
            'unfilled': unfilled, 'unresolved': unresolved, 'terminal_events': terminal,
            'endpoint_recovered_events': endpoint, 'monthly_daily_bridges': bridges,
            'complete_account': not failed, 'final_nav': records[-1]['nav'] if not failed else None,
            'execution_capacity_verified': False, 'terminal_cash_receipts_verified': not terminal}


def proxy_account(periods, market, first_market, calendar, rf, mode):
    nav = 100000.; rows = []; fees = 0.
    for i, h in enumerate(periods):
        previous = nav; fee = 0.
        if mode == 'cash': nav *= 1 + rf[h]
        elif i == 0:
            nav *= (1 + rf[h]) ** (1 / calendar[h][2])
            fee = nav * COST; nav -= fee
            nav *= (1 + market[h]) / (1 + first_market[h])
        else: nav *= 1 + market[h]
        if mode == 'market' and i == len(periods) - 1:
            end_fee = COST * nav; fee += end_fee; nav -= end_fee
        fees += fee
        rows.append({'period': h, 'nav': nav, 'monthly_return': nav / previous - 1, 'fees': fee})
    return {'mode': mode, 'monthly': rows, 'fees': fees, 'unfilled': [], 'unresolved': [], 'terminal_events': [],
            'complete_account': True, 'final_nav': nav, 'execution_capacity_verified': False}


def attach(db, path, alias):
    if alias not in ('formation',): raise ValueError('Unknown database alias')
    db.execute("ATTACH '" + str(path).replace("'", "''") + "' AS " + alias + ' (READ_ONLY)')


def dictionaries(db, query):
    cursor = db.execute(query); cols = [c[0] for c in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


def main():
    OUT.mkdir(exist_ok=True)
    freeze_path = OUT / 'evaluation_freeze.json'
    result_path = OUT / 'account_results.json'
    if freeze_path.exists() or result_path.exists(): raise ValueError('Preserve first account code/input freeze')
    formation = json.loads((FORM / 'formation_freeze.json').read_text())
    audit = json.loads((FORM / 'formation_independent_audit.json').read_text())
    daily = json.loads((FORM / 'daily_panel_freeze.json').read_text())
    assert audit['passed'] and audit['formation_freeze_sha256'] == sha(FORM / 'formation_freeze.json')
    assert sha(FORM / 'formation.duckdb') == formation['database_sha256']
    assert sha(FORM / 'first_session.duckdb') == daily['compact_database_sha256']
    files = [Path(__file__), ROOT / 'src/wrds_customer_momentum_accounts_recovered.py',
             ROOT / 'docs/protocol-wrds-customer-first-close.md', DATA / 'protocol_freeze.json', DATA / 'acquisition.json',
             FORM / 'formation_freeze.json', FORM / 'formation_independent_audit.json', FORM / 'formation.duckdb',
             FORM / 'daily_panel_freeze.json', FORM / 'first_session.duckdb', OLD / 'panel.duckdb',
             RECOVERY / 'endpoint_recovery_ledger.json', RECOVERY / 'endpoint_independent_audit.json',
             ROOT / 'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv']
    frozen = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'first_close_payoffs_scored': False,
              'hashes': {str(p.relative_to(ROOT)): sha(p) for p in files}}
    freeze_path.write_text(json.dumps(frozen, indent=2) + '\n')
    targets = {}; coverage = formation['primary_coverage_pass']
    with duckdb.connect(str(FORM / 'formation.duckdb'), read_only=True) as db:
        for h, p, ew, cw, ow in db.execute('SELECT holding_period,permno,equal_weight,customer_weight,own_weight FROM formation_targets').fetchall():
            month = targets.setdefault(h, {'equal': {}, 'customer': {}, 'own': {}})
            for mode, w in [('equal', ew), ('customer', cw), ('own', ow)]:
                if w > 0: month[mode][p] = w
        calendar = {h: (f, last, n) for h, f, last, n in db.execute('SELECT * FROM calendar').fetchall()}
    with duckdb.connect(str(FORM / 'first_session.duckdb'), read_only=True) as db:
        attach(db, FORM / 'formation.duckdb', 'formation')
        first = {(r['permno'], r['period']): r for r in dictionaries(db, '''SELECT d.* FROM first_session d JOIN
          (SELECT permno,holding_period AS period FROM formation.formation_targets UNION
           SELECT permno,holding_period+1 AS period FROM formation.formation_targets) needed USING(permno,period)''')}
        first_market = dict(db.execute('SELECT period,ret FROM market_first_session WHERE variants=1').fetchall())
    with duckdb.connect(str(OLD / 'panel.duckdb'), read_only=True) as db:
        attach(db, FORM / 'formation.duckdb', 'formation')
        returns = {(r['permno'], r['period']): r for r in dictionaries(db, '''SELECT d.* FROM monthly_returns d JOIN
          (SELECT DISTINCT permno,holding_period AS period FROM formation.formation_targets) needed USING(permno,period)''')}
        quotes = {(r['permno'], r['period']): r for r in dictionaries(db, '''SELECT q.* FROM monthly_quotes q JOIN
          (SELECT permno,holding_period-1 AS period FROM formation.formation_targets UNION
           SELECT permno,holding_period AS period FROM formation.formation_targets) needed USING(permno,period)''')}
        market = dict(db.execute('SELECT period,ret FROM market_returns WHERE variants=1').fetchall())
    for r in json.loads((RECOVERY / 'endpoint_recovery_ledger.json').read_text())['return_overrides']:
        if (r['permno'], r['period']) in returns:
            returns[r['permno'], r['period']] = {'ret': r['return'], 'retflag': 'EP', 'delflag': 'N', 'variants': 1}
    rf = {}
    with files[-1].open(newline='', encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream): rf[int(r['year']) * 12 + int(r['month']) - 1] = float(r['R_F']) / 100
    accounts = {}; summaries = {}; artifacts = {}
    for phase, (start, end) in PHASES.items():
        periods = list(range(start, end + 1))
        books = {mode: equity_account(periods, targets, first, quotes, returns, calendar, rf, mode) for mode in ('customer', 'equal', 'own')}
        books.update({mode: proxy_account(periods, market, first_market, calendar, rf, mode) for mode in ('market', 'cash')})
        path = OUT / (phase + '_accounts.json'); path.write_text(json.dumps(books, indent=2, allow_nan=False) + '\n')
        artifacts[phase] = {'path': str(path.relative_to(ROOT)), 'sha256': sha(path)}
        summaries[phase] = {mode: summary(book) for mode, book in books.items()}; accounts[phase] = books
    rng = np.random.default_rng(17); draws = []
    for _ in range(5000):
        draw = []
        while len(draw) < 84:
            start = int(rng.integers(0, 84 - 12 + 1)); draw += list(range(start, start + 12))
        draws.append(draw[:84])
    indices = np.array(draws); comparisons = {}; books = accounts['evaluation']
    for mode in ('equal', 'own', 'market', 'cash'):
        if not books['customer']['complete_account'] or not books[mode]['complete_account']:
            comparisons[mode] = {'assessable': False, 'reason': 'incomplete account'}; continue
        difference = np.array([a['monthly_return'] - b['monthly_return'] for a, b in zip(books['customer']['monthly'], books[mode]['monthly'])])
        comparisons[mode] = {'assessable': True, 'mean_monthly_improvement': float(np.mean(difference)),
                             'lower_one_sided_98_75': float(np.sort(np.mean(difference[indices], axis=1))[62]),
                             'higher_net_cagr': summaries['evaluation']['customer']['cagr'] > summaries['evaluation'][mode]['cagr']}
    primary = summaries['evaluation']['customer']
    passed = coverage and primary['complete_account'] and primary['cagr'] > 0 and all(
        c.get('assessable') and c['higher_net_cagr'] and c['mean_monthly_improvement'] > 0 and c['lower_one_sided_98_75'] > 0 for c in comparisons.values())
    result = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'evaluation_freeze_sha256': sha(freeze_path),
              'phase_summaries': summaries, 'account_files': artifacts, 'primary_comparisons': comparisons,
              'coverage_pass': coverage, 'numerical_candidate_screen_pass': bool(passed),
              'independent_account_audit_pass': False, 'profitable_edge_verified': False,
              'limitations': ['Historical development data are not a pristine holdout.', 'Fractional closing fills and capacity unverified.',
                              'Cash proxy split geometrically, not actual daily broker interest.', 'Provider terminal cash receipt timing unverified.']}
    result_path.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(summaries, indent=2))


if __name__ == '__main__': main()
