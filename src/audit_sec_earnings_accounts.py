"""Independent raw-source Decimal replay for all seven earnings-graph accounts.

Adapted from the prior independently validated first-close auditor, without
importing the production cash-account or earnings-graph evaluation engines.
"""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import defaultdict
from decimal import Decimal as D

import duckdb
import numpy as np

from audit_wrds_customer_accounts import ROOT, number, sha, near, independent_budget, FEE

FORM = ROOT / 'output/sec_earnings_graph_v1'
FAST = ROOT / 'output/wrds_customer_first_close_v1'
FROZEN = ROOT / 'data/acquired/sec_graph_earnings_20261126'
DATA = ROOT / 'data/acquired/wrds_customer_first_close_20261126'
OUT = FORM / 'accounts_v1'
CORE = ('PERMCO', 'CUSIP', 'DlyPrc', 'DlyPrcFlg', 'TradingStatusFlg', 'ConditionalType',
        'DlyPrevPrc', 'DlyPrevPrcFlg', 'DlyPrevDt', 'DlyRet', 'DlyRetMissFlg', 'DlyRetDurFlg', 'DlyDelFlg')
COMPARATORS = ('equal','own_earnings','own_price','customer_price','market','cash')


def independent_draws():
    generator=np.random.Generator(np.random.PCG64(17))
    starts=generator.integers(0,73,size=(5000,7))
    return (starts[:,:,None]+np.arange(12)).reshape(5000,84)


def independent_summary(book):
    complete=book['complete_account'];monthly=book['monthly']
    result=dict(complete_account=complete,final_nav=book['final_nav'],fees=book['fees'],
                unfilled_orders=len(book['unfilled']),unresolved_records=len(book['unresolved']),
                provider_delisting_events=len(book['terminal_events']),
                endpoint_recovered_holding_events=len(book.get('endpoint_recovered_events',[])))
    if not complete:
        return dict(result,total_return=None,cagr=None,annual_volatility=None,maximum_drawdown=None)
    navs=np.array([100000.]+[r['nav'] for r in monthly],dtype=float)
    returns=np.array([r['monthly_return'] for r in monthly],dtype=float)
    if not np.all(np.isfinite(navs)) or not np.all(np.isfinite(returns)):
        raise ValueError('Nonfinite completed account summary')
    return dict(result,total_return=float(navs[-1]/100000.-1),cagr=float((navs[-1]/100000.)**(12/len(monthly))-1),
                annual_volatility=float(returns.std(ddof=1)*math.sqrt(12)),
                maximum_drawdown=float(np.min(navs/np.maximum.accumulate(navs)-1)))


def primary_complete(book):
    return (book['complete_account'] is True
            and [r['period'] for r in book['monthly']]==list(range(24228,24312))
            and all(isinstance(r.get('monthly_return'),(int,float)) and not isinstance(r['monthly_return'],bool)
                    and math.isfinite(r['monthly_return']) and r['monthly_return']>=-1 for r in book['monthly']))


def independent_screen(books,summaries,coverage,indices):
    expected=independent_draws()
    if not np.issubdtype(indices.dtype,np.integer) or not np.array_equal(indices,expected):
        raise ValueError('Stored block-bootstrap matrix differs from fixed independent seed/draws')
    comparisons={}
    for mode in COMPARATORS:
        if not primary_complete(books['customer']) or not primary_complete(books[mode]):
            comparisons[mode]={'assessable':False};continue
        a=np.array([r['monthly_return'] for r in books['customer']['monthly']])
        b=np.array([r['monthly_return'] for r in books[mode]['monthly']])
        differences=a-b
        means=np.mean(differences[expected],axis=1)
        comparisons[mode]={'assessable':True,'mean_monthly_improvement':float(differences.mean()),
            'lower_one_sided_99_1667':float(np.partition(means,41)[41]),
            'higher_net_cagr':summaries['customer']['cagr']>summaries[mode]['cagr']}
    passed=(coverage and primary_complete(books['customer']) and summaries['customer']['cagr'] is not None
            and summaries['customer']['cagr']>0 and all(c['assessable'] and c['higher_net_cagr']
            and c['mean_monthly_improvement']>0 and c['lower_one_sided_99_1667']>0 for c in comparisons.values()))
    return comparisons,bool(passed)


def compare_statistic(expected,actual):
    if isinstance(expected,bool):
        if not isinstance(actual,bool) or expected!=actual:raise ValueError('Independent boolean statistic differs')
    elif expected is None or isinstance(expected,int):
        if expected!=actual:raise ValueError('Independent account statistic differs')
    elif (not isinstance(actual,(int,float)) or isinstance(actual,bool) or not math.isfinite(actual)
            or abs(float(expected)-actual)>1e-12*max(1,abs(float(expected)),abs(actual))):
        raise ValueError('Independent numeric account statistic differs')


def verify_screen_and_summaries(result):
    summaries={};phase_books={}
    for phase in ('development','validation','evaluation'):
        path=ROOT / result['account_files'][phase]['path']
        if sha(path)!=result['account_files'][phase]['sha256']:raise ValueError('Audited account artifact changed')
        books=json.loads(path.read_text());phase_books[phase]=books
        if set(books)!={'customer',*COMPARATORS}:raise ValueError('All seven fixed books are required')
        summaries[phase]={mode:independent_summary(book) for mode,book in books.items()}
        if set(result['phase_summaries'][phase])!=set(books):raise ValueError('Missing account summary')
        for mode,metrics in summaries[phase].items():
            actual=result['phase_summaries'][phase][mode]
            if set(metrics)!=set(actual):raise ValueError('Independent account summary fields differ')
            for field,value in metrics.items():compare_statistic(value,actual[field])
    form=json.loads((FORM / 'formation_freeze.json').read_text())
    rows={r['holding_period']:r for r in form['coverage']}
    coverage=all(h in rows and rows[h]['cohort']>=200 and rows[h]['selected']>=40
                 and rows[h]['max_weight'] is not None and rows[h]['max_weight']<=.05 for h in range(24228,24312))
    indices=np.load(OUT / 'bootstrap_indices.npy',allow_pickle=False)
    if sha(OUT / 'bootstrap_indices.npy')!=result['bootstrap_indices_sha256']:raise ValueError('Bootstrap payload hash differs')
    comparisons,passed=independent_screen(phase_books['evaluation'],summaries['evaluation'],coverage,indices)
    if set(result['primary_comparisons'])!=set(COMPARATORS):raise ValueError('Missing primary comparator')
    for mode,metrics in comparisons.items():
        for field,value in metrics.items():compare_statistic(value,result['primary_comparisons'][mode][field])
        if not metrics['assessable'] and set(result['primary_comparisons'][mode])!={'assessable','reason'}:
            raise ValueError('Unassessable comparison contains unsupported statistics')
    if (coverage!=result['coverage_pass'] or passed!=result['numerical_candidate_screen_pass']
            or result['bootstrap_lower_sorted_index']!=41 or result['profitable_edge_verified'] is not False):
        raise ValueError('Independent fixed-screen decision differs')
    return {'all_twenty_one_account_summaries_verified':True,'six_primary_comparisons_verified':True,
            'fixed_common_bootstrap_matrix_verified':True,'numerical_candidate_screen_pass_confirmed':passed}


def safe_rows(path):
    total = 0
    with gzip.open(path, 'rb') as stream:
        def lines():
            nonlocal total
            while True:
                line = stream.readline(65537)
                if not line: return
                total += len(line)
                assert len(line) <= 65536 and total <= 32 * 1024**3
                yield line.decode('utf-8-sig' if total == len(line) else 'utf-8')
        yield from csv.DictReader(lines())


def quote_error(row):
    if row is None: return 'missing_first_session_observation'
    if row['variants'] != 1: return 'ambiguous_first_session_observation'
    p = number(row['DlyPrc'])
    if p is None or p <= 0: return 'invalid_first_close'
    if row['DlyPrcFlg'] != 'TR': return 'unavailable_actual_first_close'
    if row['TradingStatusFlg'] != 'A' or row['ConditionalType'] != 'RW': return 'not_active_regular_way'
    return None


def bridge_error(row, previous_quote, previous_day):
    error = quote_error(row)
    if error: return error
    r = number(row['DlyRet'])
    if r is None or r <= -1: return 'invalid_first_session_return'
    if row['DlyRetMissFlg'] != 'NA': return 'first_return_missing_flag_' + row['DlyRetMissFlg']
    if row['DlyRetDurFlg'] not in {'D1', 'D2', 'D3', 'D4', 'DU'}: return 'not_single_session_return'
    if row['DlyDelFlg'] != 'N': return 'first_session_delisting_unresolved'
    if row['DlyPrevDt'] != previous_day or row['DlyPrevPrcFlg'] != 'TR': return 'previous_actual_trade_unverified'
    p = number(row['DlyPrevPrc'])
    if p is None or p <= 0: return 'invalid_previous_trade'
    if not previous_quote or len(previous_quote) != 1: return 'prior_monthly_quote_missing_or_ambiguous'
    price, flag, date, _, _ = next(iter(previous_quote))
    if flag != 'TR' or date != previous_day: return 'prior_monthly_actual_trade_unverified'
    if price is None or price <= 0 or abs(price-p) > max(D('.000005'), D('1e-8') * max(abs(price), abs(p))):
        return 'daily_monthly_previous_price_conflict'
    return None


def replay():
    audit_path = OUT / 'independent_account_audit.json'
    if audit_path.exists(): raise ValueError('Preserve first independent replay')
    frozen_path = OUT / 'evaluation_freeze.json'
    frozen = json.loads(frozen_path.read_text())
    for path, digest in frozen['hashes'].items(): assert sha(ROOT / path) == digest
    result_path = OUT / 'account_results.json'; result = json.loads(result_path.read_text())
    assert result['evaluation_freeze_sha256'] == sha(frozen_path)
    acquisition = json.loads((DATA / 'acquisition.json').read_text())
    assert sha(DATA / 'daily_ciz.csv.gz') == acquisition['sha256']
    weights = defaultdict(lambda: defaultdict(dict)); needed = set()
    with duckdb.connect(str(FORM / 'formation.duckdb'), read_only=True) as db:
        calendar = {h: (f.isoformat(), last.isoformat(), n) for h, f, last, n in db.execute('SELECT * FROM calendar').fetchall()}
        for h, p, ew, cw, oe, op, cp in db.execute('SELECT holding_period,permno,equal_weight,customer_weight,own_earnings_weight,own_price_weight,customer_price_weight FROM formation_targets').fetchall():
            for mode, w in [('equal', ew), ('customer', cw), ('own_earnings', oe), ('own_price', op), ('customer_price', cp)]:
                if w > 0: weights[h][mode][p] = D(str(w))
            needed.update(((p, h-1), (p, h), (p, h+1)))
    first_dates = {f for h, (f, _, _) in calendar.items() if 24059 <= h <= 24311}
    whole_hash = hashlib.sha256(); whole_count = selected_count = 0
    # Confirm that the compact CSV contains exactly the full export's scheduled
    # first-session rows, including ordering and duplicates, before using it.
    for r in safe_rows(DATA / 'daily_ciz.csv.gz'):
        whole_count += 1
        if r['DlyCalDt'] in first_dates:
            whole_hash.update((json.dumps(r, separators=(',', ':'), ensure_ascii=True) + '\n').encode())
            selected_count += 1
        if whole_count % 10000000 == 0: print(json.dumps({'independent_daily_rows_checked': whole_count}), flush=True)
    assert whole_count == acquisition['rows']
    compact_hash = hashlib.sha256(); compact_count = 0; choices = defaultdict(set); first_market = defaultdict(set)
    for r in safe_rows(FAST / 'first_session_raw.csv.gz'):
        compact_hash.update((json.dumps(r, separators=(',', ':'), ensure_ascii=True) + '\n').encode()); compact_count += 1
        day = r['DlyCalDt']; h = int(day[:4]) * 12 + int(day[5:7]) - 1; p = int(r['PERMNO'])
        assert day == calendar[h][0]
        first_market[h].add(number(r['vwretd']))
        if (p, h) in needed and r['SecInfoStartDt'] <= day <= r['SecInfoEndDt']:
            choices[p, h].add(tuple(r[k] for k in CORE))
    assert compact_count == selected_count and compact_hash.digest() == whole_hash.digest()
    first = {}
    for key, variants in choices.items():
        r = dict(zip(CORE, next(iter(variants)))); r['variants'] = len(variants); first[key] = r
    assert all(len(v) == 1 and next(iter(v)) is not None for v in first_market.values())
    first_market = {h: next(iter(v)) for h, v in first_market.items()}
    quotes = defaultdict(set); returns = defaultdict(set); market = {}; monthly_count = 0
    for r in safe_rows(ROOT / 'data/acquired/wrds_customer_momentum_20261125/crsp_monthly_ciz.csv.gz'):
        monthly_count += 1; day = r['MthCalDt']; h = int(day[:4])*12 + int(day[5:7])-1; p = int(r['PERMNO'])
        m = number(r['vwretd']); assert h not in market or market[h] == m; market[h] = m
        if (p, h) not in needed: continue
        quotes[p, h].add((number(r['MthPrc']), r['MthPrcFlg'], r['MthPrcDt'], r['TradingStatusFlg'], r['ConditionalType']))
        returns[p, h].add((number(r['MthRet']), r['MthRetFlg'], r['MthDelFlg']))
    assert monthly_count == 2133140
    for r in json.loads((ROOT / 'data/acquired/wrds_customer_daily_recovery_20261125/endpoint_recovery_ledger.json').read_text())['return_overrides']:
        returns[r['permno'], r['period']] = {(D(r['decimal_return']), 'EP', 'N')}
    rf = {}
    with (ROOT / 'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv').open(newline='', encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream): rf[int(r['year'])*12 + int(r['month'])-1] = D(r['R_F'])/100
    reports = {}; total_known = total_bridges = 0
    for phase, (start, end) in {'development': (24120, 24155), 'validation': (24156, 24227), 'evaluation': (24228, 24311)}.items():
        path = ROOT / result['account_files'][phase]['path']; assert sha(path) == result['account_files'][phase]['sha256']
        books = json.loads(path.read_text()); reports[phase] = {}
        assert set(books) == {'customer', *COMPARATORS}
        for mode, book in books.items():
            assert len(book['monthly']) == end-start+1
            cash = D(100000); assets = {}; previous = cash; fees = D(0); stopped = False
            unresolved = []; unfilled = []; terminals = []; endpoint = []; bridges = []; known = 0; max_error = 0.
            for i, h in enumerate(range(start, end+1)):
                ref = book['monthly'][i]; assert ref['period'] == h
                if stopped: assert ref['nav'] is None; continue
                one_day = (1+rf[h]) ** (D(1) / D(calendar[h][2])); rest = (1+rf[h]) / one_day
                if mode in ('market', 'cash'):
                    fee = D(0)
                    if mode == 'cash': cash *= 1+rf[h]
                    elif i == 0:
                        cash *= one_day; fee = cash*FEE; cash -= fee
                        cash *= (1+market[h])/(1+first_market[h])
                    else: cash *= 1+market[h]
                    if mode == 'market' and h == end:
                        endfee = cash*FEE; cash -= endfee; fee += endfee
                    fees += fee; nav = cash
                else:
                    bad = [(p, bridge_error(first.get((p, h)), quotes.get((p, h-1)), calendar[h-1][1])) for p in assets]
                    bad = [(p, err) for p, err in bad if err]
                    if bad:
                        unresolved.extend((h, 'existing_first_close', p, err) for p, err in bad)
                        stopped = True; assert ref['nav'] is None; continue
                    for p in assets: assets[p] *= 1+number(first[p, h]['DlyRet'])
                    cash *= one_day; fill = {}
                    for p, w in weights[h][mode].items():
                        err = quote_error(first.get((p, h)))
                        if err: unfilled.append((h, p, err))
                        else: fill[p] = w
                    assets, cash, fee = independent_budget(assets, cash, fill); fees += fee; bad = []; tails = {}
                    for p in assets:
                        err = bridge_error(first.get((p, h)), quotes.get((p, h-1)), calendar[h-1][1])
                        if not err:
                            r = returns.get((p, h))
                            if not r or len(r) != 1: err = 'missing_or_ambiguous_monthly_return'
                            else:
                                ret, flag, deletion = next(iter(r))
                                if ret is None or ret < -1: err = 'invalid_monthly_return'
                                elif flag not in ('CR', 'DE', 'EP'): err = 'unverified_monthly_flag_' + flag
                                elif flag == 'DE' and deletion not in ('A', 'P'): err = 'unverified_delisting_return_' + deletion
                        if err: bad.append((p, err))
                        else: tails[p] = (1+ret)/(1+number(first[p, h]['DlyRet']))
                    if bad:
                        unresolved.extend((h, 'held_tail_outcome', p, err) for p, err in bad)
                        stopped = True; assert ref['nav'] is None; continue
                    cash *= rest; remaining = {}
                    for p, value in assets.items():
                        ret, flag, deletion = next(iter(returns[p, h])); endvalue = value*tails[p]
                        bridges.append((h, p, number(first[p, h]['DlyRet']), ret, tails[p]))
                        if flag == 'DE': cash += endvalue; terminals.append((h, p, endvalue))
                        elif endvalue > 0: remaining[p] = endvalue
                        if flag == 'EP': endpoint.append((h, p))
                    assets = remaining
                    if h == end:
                        for p in assets:
                            q = quotes.get((p, h)); err = None
                            if not q or len(q) != 1: err = 'missing_or_ambiguous_final_quote'
                            else:
                                price, flag, date, status, condition = next(iter(q))
                                if price is None or price <= 0: err = 'invalid_final_price'
                                elif flag != 'TR' or date != calendar[h][1]: err = 'unavailable_actual_final_close'
                                elif status != 'A' or condition != 'RW': err = 'final_not_active_regular_way'
                            if err: bad.append((p, err))
                        if bad:
                            unresolved.extend((h, 'final_liquidation', p, err) for p, err in bad)
                            stopped = True; assert ref['nav'] is None; continue
                        fee = sum(assets.values())*FEE; fees += fee; cash += sum(assets.values())-fee; assets = {}
                    nav = cash+sum(assets.values())
                near(nav, ref['nav']); near(nav/previous-1, ref['monthly_return']); previous = nav
                known += 1; max_error = max(max_error, abs(float(nav)-ref['nav']))
            near(fees, book['fees'])
            assert unresolved == [(r['period'], r['kind'], r['permno'], r['reason']) for r in book['unresolved']]
            assert unfilled == [(r['period'], r['permno'], r['reason']) for r in book['unfilled']]
            assert book['complete_account'] == (not stopped)
            if stopped: assert book['final_nav'] is None
            else: near(cash+sum(assets.values()), book['final_nav'])
            if mode not in ('market', 'cash'):
                assert endpoint == [(r['period'], r['permno']) for r in book['endpoint_recovered_events']]
                assert [(h,p) for h,p,v in terminals] == [(r['period'],r['permno']) for r in book['terminal_events']]
                for (_,_,value), r in zip(terminals, book['terminal_events']): near(value, r['end_value_credited_to_cash'])
                assert len(bridges) == len(book['monthly_daily_bridges'])
                for (h,p,firstret,monthlyret,growth), r in zip(bridges, book['monthly_daily_bridges']):
                    assert (h,p) == (r['period'],r['permno'])
                    near(firstret,r['first_session_return']); near(monthlyret,r['monthly_return']); near(growth,r['remaining_month_growth'])
            reports[phase][mode] = {'known_months_verified': known, 'maximum_nav_difference': max_error,
                                    'unresolved_observations': len(unresolved), 'complete_account': not stopped,
                                    'daily_monthly_bridges_verified': len(bridges)}
            total_known += known; total_bridges += len(bridges)
    statistical_audit=verify_screen_and_summaries(result)
    inputs=[ROOT / 'src/audit_sec_earnings_accounts.py',ROOT / 'src/audit_wrds_customer_accounts.py',
            FORM / 'independent_formation_audit.json',FROZEN / 'cash_auditor_implementation_pre_audit_freeze.json',
            OUT / 'evaluation_freeze.json',OUT / 'account_results.json']
    report = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'passed': True,
              'audit_implementation_sha256': sha(ROOT / 'src/audit_sec_earnings_accounts.py'),
              'results_sha256': sha(result_path), 'raw_daily_rows_verified': whole_count,
              'exact_first_session_rows_verified': selected_count, 'monthly_source_rows_verified': monthly_count,
              'known_account_months_verified': total_known, 'daily_monthly_bridges_verified': total_bridges,
              **statistical_audit,'hashes':{str(p.relative_to(ROOT)):sha(p) for p in inputs},
              'accounts': reports, 'actual_cash_receipts_or_execution_verified': False, 'profitable_edge_verified': False,
              'scope': 'Original full daily export exact compact selection, independent historical used-field resolution, original monthly CSV and Decimal assets/cash with independent piecewise-linear fee budget. Every known monthly NAV/return, supported bridge, unfilled order, modeled terminal credit and first unsupported stop checked for all seven books. All summaries, six comparisons, fixed bootstrap draws and screen decision independently checked. No production account/compact/evaluation-engine import.'}
    audit_path.write_text(json.dumps(report, indent=2) + '\n'); print(json.dumps(report, indent=2))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args();ready=(OUT / 'account_results.json').exists()
    if args.dry_run:
        print(json.dumps({'earnings_graph_account_results_exist':ready,'independent_account_audit_run':False}));return
    if not ready:raise ValueError('Completed new seven-book account results required')
    frozen=json.loads((FROZEN / 'cash_auditor_implementation_pre_audit_freeze.json').read_text())
    for path,value in frozen['hashes'].items():
        if sha(ROOT / path)!=value:raise ValueError('Cash auditor implementation/input freeze changed')
    audit=json.loads((FORM / 'independent_formation_audit.json').read_text())
    if audit.get('passed') is not True:raise ValueError('Independent full formation audit required')
    for path,value in audit['hashes'].items():
        if sha(ROOT / path)!=value:raise ValueError('Independent formation audit dependency changed')
    old=json.loads((ROOT / 'output/wrds_customer_momentum_identity_v2/formation_freeze.json').read_text())
    if sha(ROOT / 'data/acquired/wrds_customer_momentum_20261125/crsp_monthly_ciz.csv.gz')!=old['crsp_source_sha256']:
        raise ValueError('Raw monthly source hash changed')
    daily=json.loads((FAST / 'daily_panel_freeze.json').read_text())
    if sha(FAST / 'first_session_raw.csv.gz')!=daily['retained_raw_sha256']:raise ValueError('Compact raw daily source hash changed')
    replay()


if __name__ == '__main__': main()
