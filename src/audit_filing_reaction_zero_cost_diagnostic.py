"""Frozen-auditor fork for the isolated zero-cost diagnostic; no engine imports.

The costed auditor remains immutable. Only the output location and exact zero-fee
linear trade equation differ; cash/claims/conversion/source checks are retained.
"""
import csv
import datetime as dt
from decimal import Decimal, localcontext
import gzip
import hashlib
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
FORM = ROOT/'output/filing_customer_reaction_v1'
REC = FORM/'corporate_source_recovery_v1'
RECEIVED = REC/'received_asset_inputs_v1'
OUT = FORM/'zero_cost_research_diagnostic_v1'
D = lambda value: Decimal(str(value))
TOL = D('0.000005')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def solve(assets, cash, weights):
    """Solve signed linear fee segments rather than the production bisection."""
    nav = cash+sum(assets.values(), D(0)); keys = assets.keys() | weights.keys()
    if not nav:
        return {}, D(0), D(0), D(0)
    c = D(0); bounds = sorted({D(0),nav} | {assets.get(p,D(0))/w for p,w in weights.items()
        if w and 0 < assets.get(p,D(0))/w < nav})
    for lo,hi in zip(bounds,bounds[1:]):
        mid = (lo+hi)/2
        signs = {p:D(1) if weights.get(p,D(0))*mid >= assets.get(p,D(0)) else D(-1) for p in keys}
        slope = 1+c*sum((signs[p]*weights.get(p,D(0)) for p in keys), D(0))
        numerator = nav+c*sum((signs[p]*assets.get(p,D(0)) for p in keys), D(0))
        post = numerator/slope
        if lo <= post <= hi:
            positions = {p:w*post for p,w in weights.items() if w}
            traded = sum((abs(positions.get(p,D(0))-assets.get(p,D(0))) for p in keys),D(0))
            return positions,post-sum(positions.values(),D(0)),c*traded,traded
    raise AssertionError('No self-financing signed fee solution')


def main():
    result = json.loads((OUT/'research_results.json').read_text())
    for name, expected in result['output_hashes'].items():
        if sha(OUT/name) != expected:
            raise AssertionError('Changed account payload')
    calendar = list(csv.DictReader((FORM/'calendar.csv').open()))
    dates = {int(r['session_index']):r['date'] for r in calendar}
    counts = {}
    for r in calendar:
        month = r['date'][:7]; counts[month] = counts.get(month,0)+1
    rf = {}
    with (ROOT/'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            rf[f"{int(r['year'])}-{int(r['month']):02}"] = D(r['R_F'])/100
    claims = {r['case_index']:r for r in json.loads((RECEIVED/'per_old_share_claims.json').read_text())}
    candidates = {r['case_index']:{int(c['permno']) for c in r['candidates']}
                  for r in json.loads((RECEIVED/'successor_candidate_requests.json').read_text())}
    with duckdb.connect(str(RECEIVED/'daily_inputs.duckdb'),read_only=True) as db:
        quotes = {(p,day.isoformat()):D(price) for p,day,price in db.execute('SELECT permno,date,price FROM daily').fetchall()}
    max_diff = D(0); checks = 0; traces = 0; books_checked = 0; conversions = 0
    def check(actual, expected):
        nonlocal max_diff,checks
        delta = abs(D(actual)-expected); max_diff = max(max_diff,delta); checks += 1
        if delta > TOL:
            raise AssertionError(f'Money mismatch {actual} vs {expected}, delta {delta}')
    with localcontext() as ctx:
        ctx.prec = 50
        factors = {i:(1+rf[day[:7]])**(D(1)/counts[day[:7]]) for i,day in dates.items()
                   if '2010' <= day[:4] <= '2025'}
        for scenario, payload in result['scenarios'].items():
            for phase in ('development','validation','evaluation'):
                path = OUT/scenario/f'{phase}_accounts.json'; books = json.loads(path.read_text())
                events = {}
                with gzip.open(OUT/scenario/f'{phase}_trace.jsonl.gz','rt') as f:
                    for r in map(json.loads,f):
                        events.setdefault((r['mode'],r['session_index']),[]).append(r)
                for mode in ('customer','equal','own_price'):
                    book = books[mode]; books_checked += 1
                    sleeves = [dict(cash=D(20000),assets={},claims=[]) for _ in range(5)]
                    lag = book['scenario']['payment_lag_sessions']; dividend = book['scenario']['dell_special_dividend_included']
                    accrued = D(0); rights = []; total_fee = D(0)
                    for daily in book['daily']:
                        i = daily['session_index']; incoming = {}; phase_events = events.get((mode,i),[])
                        for r in phase_events:
                            traces += 1; s = sleeves[r['sleeve']]; kind = r['kind']
                            if kind == 'cash_accrual':
                                check(r['before'],s['cash']); s['cash'] *= factors[i]; check(r['after'],s['cash'])
                            elif kind == 'held_return':
                                p = r['permno']; check(r['before'],s['assets'][p])
                                value = s['assets'][p]*(1+D(r['ret'])); check(r['after'],value)
                                if value:
                                    s['assets'][p] = value
                                else:
                                    del s['assets'][p]
                            elif kind == 'conversion':
                                p = r['old_permno']; check(r['old_value'],s['assets'][p])
                                quantity = s['assets'][p]/D(r['old_price']); check(r['old_quantity'],quantity)
                                source = next(v for v in claims.values() if v['permno'] == p)
                                if source['legal_completion_date'] != dates[i]:
                                    raise AssertionError('Conversion used wrong legal date')
                                cash = sum((D(c['units']) for c in source['claims'] if c['kind']=='cash_receivable'),D(0))
                                cash += D('.13') if source['case_index']==2 and dividend else D(0)
                                amount = cash*quantity; check(r['cash_claim'],amount)
                                if r['release'] != i+lag:
                                    raise AssertionError('Incorrect release lag')
                                if amount:
                                    s['claims'].append((i+lag,amount))
                                stock_claim = [c for c in source['claims'] if c['kind']=='successor_share_entitlement']
                                if stock_claim:
                                    if candidates[source['case_index']] != {r['successor']}:
                                        raise AssertionError('Incorrect successor identity')
                                    units = quantity*D(stock_claim[0]['units']); check(r['successor_units'],units)
                                    key = r['sleeve'],r['successor']
                                    incoming[key] = incoming.get(key,D(0))+units*quotes[r['successor'],dates[i]]
                                else:
                                    if r['successor'] is not None or r['successor_units'] != 0:
                                        raise AssertionError('Unexpected successor')
                                unit_rights = sum((D(c['units']) for c in source['claims'] if c['kind']=='contingent_right'),D(0))
                                check(r['rights_units'],unit_rights*quantity)
                                if unit_rights:
                                    rights.append((r['sleeve'],source['case_index'],unit_rights*quantity))
                                del s['assets'][p]; conversions += 1
                            elif kind == 'rebalance':
                                # Production defers aggregation until existing successors earn the daily return.
                                for (j,p),value in list(incoming.items()):
                                    sleeves[j]['assets'][p] = sleeves[j]['assets'].get(p,D(0))+value
                                    del incoming[j,p]
                                actual_before = {int(p):D(v) for p,v in r['assets_before'].items()}
                                if set(actual_before) != set(s['assets']):
                                    raise AssertionError('Rebalance asset membership changed')
                                for p,v in actual_before.items():
                                    check(v,s['assets'][p])
                                check(r['cash_before'],s['cash'])
                                weights = {int(p):D(w) for p,w in r['filled_weights'].items()}
                                assets,cash,fee,traded = solve(s['assets'],s['cash'],weights)
                                if set(assets) != {int(p) for p in r['assets_after']}:
                                    raise AssertionError('Post-trade asset membership changed')
                                for p,v in assets.items():
                                    check(r['assets_after'][str(p)],v)
                                check(r['cash_after'],cash); check(r['fee'],fee); check(r['traded_notional'],traded)
                                s.update(cash=cash,assets=assets); total_fee += fee
                            elif kind == 'cash_claim_release':
                                # Exact independently accumulated claims may differ in the last float digits.
                                matches = [(n,v) for n,(day,v) in enumerate(s['claims']) if day == r['release'] and abs(v-D(r['amount'])) < TOL]
                                if not matches or r['release'] > i:
                                    raise AssertionError('Release without due cash claim')
                                n,value = matches[0]; s['claims'].pop(n); s['cash'] += value
                            else:
                                raise AssertionError('Unknown trace event')
                        # A fatal conversion may emit an incoming asset before the book stops.
                        if daily['nav'] is not None:
                            if incoming:
                                raise AssertionError('Unaggregated received shares')
                            cash = sum((s['cash'] for s in sleeves),D(0))
                            stock = sum((sum(s['assets'].values(),D(0)) for s in sleeves),D(0))
                            receivable = sum((v for s in sleeves for _,v in s['claims']),D(0))
                            check(daily['cash'],cash); check(daily['equity'],stock)
                            check(daily['receivables'],receivable); check(daily['nav'],cash+stock+receivable)
                    check(book['fees'],total_fee)
                    if len(rights) != len(book['residual_unpriced_rights']):
                        raise AssertionError('Lost unpriced right')
                    for (j,k,v),r in zip(rights,book['residual_unpriced_rights']):
                        if r['sleeve'] != j or r['case_index'] != k or r['value'] is not None or r['liquidated']:
                            raise AssertionError('Unpriced right changed into valued/liquidated property')
                        check(r['quantity'],v)
    # Match every emitted return to compact source fields by SQL, independently of the engine.
    trace_paths = [str(p) for p in sorted(OUT.glob('*/*_trace.jsonl.gz'))]
    with duckdb.connect() as db:
        db.execute("SET memory_limit='1GB'"); db.execute('SET threads=1')
        db.execute('ATTACH ? AS original (READ_ONLY)',[str(FORM/'daily_inputs.duckdb')])
        db.execute('ATTACH ? AS received (READ_ONLY)',[str(RECEIVED/'daily_inputs.duckdb')])
        db.execute("CREATE TEMP TABLE days AS SELECT * FROM read_csv(?,header=true,columns={session_index:'BIGINT',date:'DATE'})",[str(FORM/'calendar.csv')])
        db.execute("CREATE TEMP TABLE returns AS SELECT DISTINCT permno,session_index,ret,previous_date,source_duration FROM read_json(?,format='newline_delimited',compression='gzip',columns={kind:'VARCHAR',permno:'BIGINT',session_index:'BIGINT',ret:'DOUBLE',previous_date:'DATE',source_duration:'VARCHAR'}) WHERE kind='held_return'",[trace_paths])
        unmatched = db.execute('''SELECT count(*) FROM returns r JOIN days c USING(session_index)
          WHERE NOT EXISTS(SELECT 1 FROM original.daily d WHERE d.permno=r.permno AND d.date=c.date
            AND d.ret=r.ret AND d.previous_date=r.previous_date AND d.duration_flag=r.source_duration)
          AND NOT EXISTS(SELECT 1 FROM received.daily d WHERE d.permno=r.permno AND d.date=c.date
            AND d.ret=r.ret AND d.previous_date=r.previous_date AND d.duration_flag=r.source_duration)''').fetchone()[0]
        if unmatched:
            raise AssertionError('Trace returns differ from compact source')
        source_return_keys = db.execute('SELECT count(*) FROM returns').fetchone()[0]
    report = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), passed=True,
        scenarios=len(result['scenarios']), equity_books=books_checked, trace_events=traces,
        monetary_checks=checks, conversions=conversions, source_return_keys=source_return_keys,
        source_return_mismatches=0, maximum_money_difference_dollars=str(max_diff), tolerance_dollars=str(TOL),
        independent_arithmetic='50-digit Decimal, exact zero-fee linear trades; frozen costed-auditor fork, no production imports.',
        limitations='Arithmetic/source-return replay under frozen research assumptions; not an independent certificate of legal timing, broker delivery, price semantics, executable CVR liquidation or a profitable edge.',
        input_hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'research_results.json']})
    with (OUT/'independent_money_replay.json').open('x') as f:
        f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
