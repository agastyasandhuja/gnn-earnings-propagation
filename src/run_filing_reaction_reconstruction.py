"""Run all frozen research-reconstruction scenarios without replacing v1."""
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import duckdb
import numpy as np

from filing_reaction_accounts import PHASES, WEIGHT_FIELDS, bootstrap_draws, comparisons
from filing_reaction_reconstruction import simulate

ROOT = Path(__file__).resolve().parents[1]
FORM = ROOT/'output/filing_customer_reaction_v1'
REC = FORM/'corporate_source_recovery_v1'
RECEIVED = REC/'received_asset_inputs_v1'
CONTROL = ROOT/'data/acquired/filing_customer_reaction_20261127'
OUT = FORM/'reconstructed_research_accounts_v1'
SCENARIOS = [('lag5_dividend', 5, True), ('lag0_dividend', 0, True),
             ('lag10_dividend', 10, True), ('lag5_no_dell_dividend', 5, False)]


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def encode(value):
    return json.dumps(value, indent=2, allow_nan=False)+'\n'


def summarize(book):
    months = defaultdict(list)
    for row in book['daily']:
        months[row['date'][:7]].append(row)
    monthly = []; previous = 100000.
    for month, rows in sorted(months.items()):
        end = rows[-1]['nav']
        monthly.append(dict(month=month, nav=end,
                            monthly_return=end/previous-1 if end is not None and previous is not None else None))
        previous = end
    book['monthly'] = monthly
    complete = book['complete_account'] and all(r['monthly_return'] is not None for r in monthly)
    book['complete_account'] = complete
    known = [r for r in book['daily'] if r['nav'] is not None]
    exposure = [r['gross_equity_exposure'] for r in known]
    result = dict(complete_account=complete, known_days=len(known), scheduled_days=len(book['daily']),
        known_complete_months=sum(r['monthly_return'] is not None for r in monthly),
        last_known_date=known[-1]['date'] if known else None, last_known_nav=book['last_known_nav'],
        first_unresolved=book['unresolved'][0] if book['unresolved'] else None,
        fees=book['fees'], unfilled_orders=len(book['unfilled']),
        distinct_filled_stocks=len(book['filled_stocks']), populated_trading_quarters=len(book['populated_trading_quarters']),
        conversions=book['conversions'], spanning_returns=len(book['spanning_returns']),
        unknown_daily_marks=len(book['unknown_daily_marks']),
        residual_unpriced_rights=book['residual_unpriced_rights'], unpaid_claims=book['unpaid_claims'],
        fully_liquidated=complete and not book['residual_unpriced_rights'] and not book['unpaid_claims'])
    if complete:
        value = book['final_nav']
        values = np.array([100000.]+[r['nav'] for r in known])
        result.update(final_nav=value, net_cagr=(value/100000.)**(12/len(monthly))-1,
            total_return=value/100000.-1,
            monthly_volatility_annualized=float(np.std([r['monthly_return'] for r in monthly], ddof=1)*math.sqrt(12)),
            average_gross_equity_exposure=float(np.mean(exposure)) if len(known) == len(book['daily']) else None,
            max_daily_drawdown=float(np.min(values/np.maximum.accumulate(values)-1)) if len(known) == len(book['daily']) else None,
            known_mark_average_gross_equity_exposure=float(np.mean(exposure)))
    return result


def load():
    with (FORM/'calendar.csv').open() as f:
        dates = {int(r['session_index']):r['date'] for r in csv.DictReader(f)}
    index = {day:i for i,day in dates.items()}
    counts = Counter(day[:7] for day in dates.values()); rf = {}
    with (ROOT/'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            month = f"{int(r['year'])}-{int(r['month']):02}"; value = float(r['R_F'])/100.
            if month in rf or not math.isfinite(value) or value <= -1:
                raise ValueError('Invalid monthly cash factor')
            rf[month] = value
    factors = {i:(1+rf[day[:7]])**(1/counts[day[:7]]) for i,day in dates.items() if '2010' <= day[:4] <= '2025'}
    claims = json.loads((RECEIVED/'per_old_share_claims.json').read_text())
    candidates = {r['case_index']:r for r in json.loads((RECEIVED/'successor_candidate_requests.json').read_text())}
    events = {}
    for r in claims:
        if not r['claims']:
            continue
        e = dict(case_index=r['case_index'], index=index[r['legal_completion_date']], cash=0.,
                 successor=None, shares=0., rights=0., precision_note=r['source_precision_note'])
        for c in r['claims']:
            value = float(c['units'])
            if not math.isfinite(value) or value < 0:
                raise ValueError('Invalid legal claim units')
            if c['kind'] == 'cash_receivable':
                e['cash'] += value
            elif c['kind'] == 'successor_share_entitlement':
                population = {int(q['permno']) for q in candidates[r['case_index']]['candidates']}
                if len(population) != 1 or e['successor'] is not None:
                    raise ValueError('Non-unique scoped successor identity')
                e['successor'] = next(iter(population)); e['shares'] = value
                if r['case_index'] == 69 and e['successor'] != 93002:
                    raise ValueError('Scoped Broadcom CUSIP exception changed')
            elif c['kind'] == 'contingent_right':
                e['rights'] += value
            else:
                raise ValueError('Unknown legal claim kind')
        if r['permno'] in events:
            raise ValueError('Duplicate old-security legal event')
        events[r['permno']] = e
    if len(events) != 94:
        raise ValueError('Legal event population changed')
    targets = {mode:defaultdict(dict) for mode in WEIGHT_FIELDS}
    crossing = []; boundaries = []; successor_needed = set()
    with gzip.open(FORM/'formation_targets.jsonl.gz', 'rt') as f:
        for r in map(json.loads, f):
            if dates[r['entry_index']] != r['entry_date'] or r['exit_index'] != r['entry_index']+5:
                raise ValueError('Changed target timing')
            for mode, field in WEIGHT_FIELDS.items():
                if r[field] > 0:
                    targets[mode][r['entry_index']][r['permno']] = r[field]
            if max(r[k] for k in WEIGHT_FIELDS.values()) <= 0 or r['permno'] not in events:
                continue
            e = events[r['permno']]
            if r['entry_index'] < e['index'] <= r['exit_index']:
                crossing.append(r)
                if e['successor'] is not None:
                    successor_needed.update((e['successor'], j) for j in range(e['index'], r['exit_index']+1))
            if r['entry_index'] == e['index'] or r['exit_index'] == e['index']:
                boundaries.append(r)
    prices = {}
    with duckdb.connect() as db:
        db.execute("SET memory_limit='1GB'"); db.execute('SET threads=1')
        db.execute('ATTACH ? AS source (READ_ONLY)', [str(FORM/'daily_inputs.duckdb')])
        db.execute("CREATE TEMP TABLE calendar AS SELECT * FROM read_csv(?,header=true,columns={session_index:'BIGINT',date:'DATE'})", [str(FORM/'calendar.csv')])
        db.execute("CREATE TEMP TABLE planned AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',columns={entry_index:'BIGINT',exit_index:'BIGINT',permno:'BIGINT',customer_weight:'DOUBLE',equal_weight:'DOUBLE',own_price_weight:'DOUBLE'}) WHERE greatest(customer_weight,equal_weight,own_price_weight)>0", [str(FORM/'formation_targets.jsonl.gz')])
        db.execute('CREATE TEMP TABLE needed AS SELECT DISTINCT p.permno,c.session_index,c.date FROM planned p JOIN calendar c ON c.session_index BETWEEN p.entry_index AND p.exit_index')
        cur = db.execute('SELECT c.session_index,d.* FROM source.daily d JOIN needed c ON c.permno=d.permno AND c.date=d.date')
        fields = [d[0] for d in cur.description]
        for values in cur.fetchall():
            row = dict(zip(fields, values)); key = row['permno'],row.pop('session_index')
            row['date'] = row['date'].isoformat(); row['previous_date'] = row['previous_date'].isoformat() if row['previous_date'] else None
            if key in prices:
                raise ValueError('Duplicate held source key')
            prices[key] = row
    with duckdb.connect(str(RECEIVED/'daily_inputs.duckdb'), read_only=True) as db:
        cur = db.execute('SELECT * FROM daily'); fields = [d[0] for d in cur.description]
        for values in cur.fetchall():
            row = dict(zip(fields, values)); row['date'] = row['date'].isoformat()
            row['previous_date'] = row['previous_date'].isoformat() if row['previous_date'] else None
            key = row['permno'],index[row['date']]
            if key in prices and prices[key] != row:
                raise ValueError('Original and supplemental source fields conflict')
            prices[key] = row
    if successor_needed-prices.keys():
        raise ValueError('Uncovered successor holding keys')
    return dates, factors, targets, prices, events, dict(
        crossing_planned_rows=len(crossing), legal_day_entry_or_exit_rows=len(boundaries),
        successor_required_keys=len(successor_needed), additional_missing_successor_keys=0,
        legal_date_boundaries=boundaries)


def main():
    freeze_path = CONTROL/'reconstructed_research_accounts_pre_score_freeze.json'
    freeze = json.loads(freeze_path.read_text())
    for name, expected in freeze['hashes'].items():
        path = (ROOT/name).resolve()
        if not path.is_relative_to(ROOT) or sha(path) != expected:
            raise ValueError('Changed reconstruction input: '+name)
    for name, expected in json.loads((CONTROL/'accounts_implementation_pre_payoff_freeze.json').read_text())['hashes'].items():
        if sha(ROOT/name) != expected:
            raise ValueError('Original strict account context changed')
    if not json.loads((RECEIVED/'independent_daily_source_audit.json').read_text())['passed']:
        raise ValueError('Received-stock independent source replay required')
    OUT.mkdir(exist_ok=False)
    dates, factors, targets, prices, events, preflight = load()
    (OUT/'full_target_legal_boundary_preflight.json').write_text(encode(preflight))
    matrix = bootstrap_draws(); results = {}
    originals = {phase:json.loads((FORM/'accounts_v1'/f'{phase}_accounts.json').read_text()) for phase in PHASES}
    original_results = json.loads((FORM/'accounts_v1/account_results.json').read_text())
    for name, lag, dividend in SCENARIOS:
        scenario = OUT/name; scenario.mkdir(); summaries = {}; primary = None
        for phase, (first, last) in PHASES.items():
            indices = [i for i,d in dates.items() if f'{first}-01-01' <= d <= f'{last}-12-31']
            books = {}; summaries[phase] = {}
            with gzip.open(scenario/f'{phase}_trace.jsonl.gz', 'wt') as trace:
                for mode in WEIGHT_FIELDS:
                    def emit(r):
                        trace.write(json.dumps(dict(r, mode=mode, phase=phase), allow_nan=False, sort_keys=True)+'\n')
                    book = simulate(indices, dates, factors, targets[mode], prices, events,
                                    mode, lag=lag, dell_dividend=dividend, emit=emit)
                    summaries[phase][mode] = summarize(book); books[mode] = book
                    print(json.dumps(dict(scenario=name, phase=phase, mode=mode,
                        summary=summaries[phase][mode]), allow_nan=False), flush=True)
            for mode in ('market', 'cash'):
                books[mode] = originals[phase][mode]
                summaries[phase][mode] = original_results['phase_summaries'][phase][mode]
            (scenario/f'{phase}_accounts.json').write_text(encode(books))
            if phase == 'evaluation':
                # Unknown intramonth equity marks cannot establish the exposure gate.
                for mode in WEIGHT_FIELDS:
                    if summaries[phase][mode].get('average_gross_equity_exposure') is None:
                        summaries[phase][mode]['average_gross_equity_exposure'] = 0.
                        summaries[phase][mode]['exposure_gate_verified'] = False
                primary = comparisons(books, summaries[phase], matrix)
        results[name] = dict(phase_summaries=summaries, primary_numerical_screen=primary)
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), scenarios=results,
        model='Qualified liquid-stock/cash/face-receivable research reconstruction; unpriced rights retained separately.',
        original_strict_results_preserved=True, independent_money_replay_passed=False,
        profitable_edge_verified=False, fresh_holdout=False, actual_cash_delivery_or_execution_verified=False,
        freeze_sha256=sha(freeze_path),
        output_hashes={str(p.relative_to(OUT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file()})
    (OUT/'research_results.json').write_text(encode(result))


if __name__ == '__main__':
    main()
