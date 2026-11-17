#!/usr/bin/env python3
"""Auditable event study. All inputs must be point-in-time, split-adjusted data."""
import argparse
import bisect
import csv
import datetime as dt
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

from event_study import summarize as summarize_events
from forecast_metrics import summarize_forecasts
from gnn import fit_predict as fit_gnn

RETURN_CONVENTION = 'log'


def read_csv(path, required):
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        missing = set(required) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f'{path}: missing columns {sorted(missing)}')
        return list(reader)


def day(s):
    return dt.date.fromisoformat(s)


def load(prices_path, events_path, edges_path):
    prices = {}
    for r in read_csv(prices_path, ['date', 'ticker', 'adj_close']):
        key = (day(r['date']), r['ticker'].upper())
        price = float(r['adj_close'])
        if key in prices or not math.isfinite(price) or price <= 0:
            raise ValueError(f'duplicate or invalid price: {key}')
        prices[key] = price
    dates = sorted(d for d, t in prices if t == 'SPY')
    if not dates:
        raise ValueError('SPY trading calendar is missing')
    events = read_csv(events_path, ['ticker', 'date', 'time'])
    edges = read_csv(edges_path, ['supplier', 'customer', 'start_date', 'end_date', 'available_date'])
    return prices, dates, events, edges


def event_session(date, timing, calendar):
    """BMO = date's session, AMC = following session; unknown is excluded."""
    if timing not in ('BMO', 'AMC'):
        return None
    i = bisect.bisect_left(calendar, date)
    if timing == 'AMC' and i < len(calendar) and calendar[i] == date:
        i += 1
    return i if i < len(calendar) else None


def excess(prices, dates, ticker, start, end):
    # Close-to-close cumulative log excess returns, inclusive of start/end sessions.
    if start < 1 or end >= len(dates):
        return None
    if any((dates[i], ticker) not in prices or (dates[i], 'SPY') not in prices for i in range(start-1,end+1)):
        return None
    try:
        stock = prices[(dates[end], ticker)] / prices[(dates[start - 1], ticker)]
        spy = prices[(dates[end], 'SPY')] / prices[(dates[start - 1], 'SPY')]
        return math.log(stock) - math.log(spy) if RETURN_CONVENTION == 'log' else stock - spy
    except KeyError:
        return None


def validated_edge_intervals(edges, exploratory_dates):
    valid_edges = []
    for e in edges:
        s, c = e['supplier'].upper(), e['customer'].upper()
        start = day(e['start_date'])
        if not e['available_date'] and not exploratory_dates:
            raise ValueError('edge available_date is missing; supply verified dates or explicitly select --exploratory-dates')
        begin = max(start, day(e['available_date'])) if e['available_date'] else start
        end = day(e['end_date']) if e['end_date'] else dt.date.max
        if s == c or end < start:
            raise ValueError('invalid directed supplier/customer edge')
        if begin <= end:  # retrospectively disclosed after expiration cannot be used
            valid_edges.append((s, c, begin, end))
    return valid_edges


def edge_snapshots(rows, edges, exploratory_dates):
    ranges = validated_edge_intervals(edges, exploratory_dates)
    return {
        text_date: {(s, c) for s, c, begin, end in ranges if begin <= day(text_date) <= end}
        for text_date in {row['date'] for row in rows}
    }


def build_rows(prices, dates, events, edges, tickers, horizon, exploratory_dates=False, require_history=True, group_control=False):
    valid_edges = validated_edge_intervals(edges, exploratory_dates)
    counts = Counter(input_events=len(events))
    rows = []
    seen = set()
    for e in events:
        ticker, date, timing = e['ticker'].upper(), day(e['date']), e['time'].strip().upper()
        if ticker not in tickers or not (2018 <= date.year <= 2025):
            counts['outside_universe_or_period'] += 1
            continue
        key = (ticker, date)
        if key in seen:
            raise ValueError(f'duplicate event: {key}')
        seen.add(key)
        if exploratory_dates:
            timing = 'BMO'  # RDQ-aligned: no AMC shift, first session on/after date
            counts['rdq_aligned_events'] += 1
        i = event_session(date, timing, dates)
        if i is None:
            counts['unknown_timing_or_calendar_end'] += 1
            continue
        # An event must be published on a session; otherwise the vendor time is ambiguous.
        if not exploratory_dates and date not in dates:
            counts['nontrading_event_date'] += 1
            continue
        reaction = excess(prices, dates, ticker, i, i + 1)
        if reaction is None:
            counts['missing_announcer_reaction'] += 1
            continue
        counts['eligible_events'] += 1
        active = {(s,c) for s,c,a,b in valid_edges if a <= date <= b and s in tickers and c in tickers}
        for peer in sorted(tickers - {ticker}):
            counts['candidate_pairs'] += 1
            y = excess(prices, dates, peer, i + 2, i + horizon)
            history = excess(prices, dates, peer, i - 20, i - 1)
            market = None
            if i >= 21:
                try:
                    market = math.log(prices[(dates[i-1], 'SPY')] / prices[(dates[i-21], 'SPY')])
                except KeyError:
                    pass
            if y is None:
                counts['missing_outcome'] += 1
                continue
            if require_history and (history is None or market is None):
                counts['missing_history'] += 1
                continue
            group_momentum = None
            if group_control:
                group = [value for member in tickers - {ticker, peer} if (value := excess(prices, dates, member, i-20, i-1)) is not None]
                if not group and require_history:
                    counts['missing_history'] += 1
                    continue
                group_momentum = sum(group)/len(group) if group else None
            # Direction is supplier -> customer. Two directions remain separate features.
            forward = int((ticker,peer) in active)
            backward = int((peer,ticker) in active)
            peer_in_degree = sum(c == peer for s,c in active)
            peer_out_degree = sum(s == peer for s,c in active)
            rows.append(dict(event_id=f'{ticker}:{date}', announcer=ticker, peer=peer,
                date=date.isoformat(), decision=dates[i+1].isoformat(), outcome_start=dates[i+2].isoformat(),
                outcome_end=dates[i+horizon].isoformat(), history=history, market=market, group_momentum=group_momentum,
                reaction=reaction, forward=forward, backward=backward, peer_in_degree=peer_in_degree, peer_out_degree=peer_out_degree, y=y))
    counts['usable_pairs'] = len(rows)
    assert counts['candidate_pairs'] == counts['missing_outcome'] + counts['missing_history'] + counts['usable_pairs']
    return rows, dict(counts)


def solve(a, b):
    n = len(b)
    a = [list(row) + [b[i]] for i,row in enumerate(a)]
    for i in range(n):
        pivot = max(range(i,n), key=lambda j: abs(a[j][i]))
        if abs(a[pivot][i]) < 1e-15:
            raise ValueError('singular regression')
        a[i], a[pivot] = a[pivot], a[i]
        v = a[i][i]
        a[i] = [x/v for x in a[i]]
        for j in range(n):
            if j != i:
                v = a[j][i]
                a[j] = [x-v*y for x,y in zip(a[j], a[i])]
    return [a[i][-1] for i in range(n)]


def features(r, model, mapping=None):
    out = [1.0, r['history'], r['market']]
    if r.get('group_momentum') is not None: out.append(r['group_momentum'])
    if model != 'baseline':
        out += [r['reaction']]
    if model in ('graph', 'placebo'):
        if mapping is None:
            f, b = r['forward'], r['backward']
        else:
            f, b = mapping.get((r['date'], r['announcer'], r['peer']), (0, 0))
        out += [f, b, f*r['reaction'], b*r['reaction']]
    return out


def fit_predict(train, test, model, mapping=None):
    xs = [features(r, model, mapping) for r in train]
    p = len(xs[0]); ridge = 1e-4
    a = [[sum(x[i]*x[j] for x in xs) + (ridge if i == j and i else 0) for j in range(p)] for i in range(p)]
    b = [sum(x[i]*r['y'] for x,r in zip(xs,train)) for i in range(p)]
    coef = solve(a,b)
    return [sum(a*b for a,b in zip(features(r,model,mapping),coef)) for r in test]


def evaluate(rows, edges, tickers, seed=17, placebo_repeats=100, exploratory_dates=False):
    # Expanding year-based splits, with all training outcomes ending before test decisions.
    predictions = []
    years = sorted({int(r['decision'][:4]) for r in rows})
    for year in years[1:]:
        test = [r for r in rows if int(r['decision'][:4]) == year]
        cutoff = min(r['decision'] for r in test)
        train = [r for r in rows if int(r['decision'][:4]) < year and r['outcome_end'] < cutoff]
        if len(train) < 20:
            continue
        pred = {m: fit_predict(train,test,m) for m in ('baseline','announcer','graph')}
        pred['gnn'] = fit_gnn(train, test, seed=seed)
        pred['mlp_no_graph'] = fit_gnn(train, test, seed=seed, messages=False)
        for i,r in enumerate(test):
            predictions.append({**r, **{m:pred[m][i] for m in pred}, 'fold':year})
    if not predictions:
        return {'error':'insufficient chronological data for evaluation'}, []
    def mae(m, subset=predictions):
        return sum(abs(r['y']-r[m]) for r in subset)/len(subset)
    results = {'n_predictions':len(predictions), 'mae':{m:mae(m) for m in ('baseline','announcer','graph','gnn','mlp_no_graph')}, 'forecast_metrics':summarize_forecasts(predictions, ('baseline','announcer','graph','gnn','mlp_no_graph'))}
    # Retrain within each chronological fold without any events from the held-out announcer.
    heldout = {}
    for announcer in sorted({r['announcer'] for r in predictions}):
        errs = defaultdict(list)
        for year in years[1:]:
            test = [r for r in rows if int(r['decision'][:4]) == year and r['announcer'] == announcer]
            fold = [r for r in rows if int(r['decision'][:4]) == year]
            if not test or not fold: continue
            cutoff = min(r['decision'] for r in fold)
            train = [r for r in rows if int(r['decision'][:4]) < year and r['outcome_end'] < cutoff and r['announcer'] != announcer]
            if len(train) < 20: continue
            for model in ('announcer','graph'):
                pred = fit_predict(train,test,model)
                errs[model].extend(abs(r['y']-p) for r,p in zip(test,pred))
        if errs:
            heldout[announcer] = {'n':len(errs['graph']), **{m+'_mae':sum(v)/len(v) for m,v in errs.items()}}
    results['leave_one_announcer_out'] = heldout
    # A single node permutation per run is applied to the entire dated graph.
    rng = random.Random(seed)
    placebo_improvements = []
    names = sorted(tickers)
    snapshots = edge_snapshots(rows, edges, exploratory_dates)
    for _ in range(placebo_repeats):
        shuffled = names[:]; rng.shuffle(shuffled); perm = dict(zip(names,shuffled))
        relabeled = {d: {(perm.get(a,a),perm.get(b,b)) for a,b in es} for d,es in snapshots.items()}
        mapping = {}
        for r in rows:
            a = r['announcer']; b = r['peer']; active = relabeled[r['date']]
            mapping[(r['date'],a,b)] = (int((a,b) in active),int((b,a) in active))
        absolute_errors = []
        reference_errors = []
        for year in years[1:]:
            test = [r for r in rows if int(r['decision'][:4]) == year]
            cutoff = min(r['decision'] for r in test)
            train = [r for r in rows if int(r['decision'][:4]) < year and r['outcome_end'] < cutoff]
            if len(train) < 20: continue
            pp = fit_predict(train,test,'placebo',mapping)
            ref = fit_predict(train,test,'announcer')
            absolute_errors.extend(abs(r['y']-p) for r,p in zip(test,pp))
            reference_errors.extend(abs(r['y']-p) for r,p in zip(test,ref))
        if absolute_errors:
            placebo_improvements.append((sum(reference_errors)-sum(absolute_errors))/len(absolute_errors))
    observed = mae('announcer')-mae('graph')
    results['graph_relabel_placebo'] = {'seed':seed, 'repeats':len(placebo_improvements), 'observed_mae_improvement':observed, 'null_improvements':placebo_improvements, 'one_sided_randomization_p':(1+sum(x>=observed for x in placebo_improvements))/(1+len(placebo_improvements))}
    # Bootstrap whole calendar quarters, preserving within-quarter clusters.
    groups = defaultdict(list)
    for r in predictions: groups[f"{r['date'][:4]}-Q{(int(r['date'][5:7])-1)//3+1}"].append(r)
    rng = random.Random(seed); keys = sorted(groups)
    diffs=[]; neural_vs_mlp=[]; neural_vs_ridge=[]
    for _ in range(2000):
        sample = [r for _ in keys for r in groups[rng.choice(keys)]]
        diffs.append(mae('announcer',sample)-mae('graph',sample))
        neural_vs_mlp.append(mae('mlp_no_graph',sample)-mae('gnn',sample))
        neural_vs_ridge.append(mae('graph',sample)-mae('gnn',sample))
    diffs.sort(); neural_vs_mlp.sort(); neural_vs_ridge.sort()
    results['quarterly_block_bootstrap_mae_improvement'] = {'estimate':mae('announcer')-mae('graph'), 'ci95':[diffs[49],diffs[1949]], 'blocks':len(keys), 'note':'Descriptive calendar-quarter block bootstrap; dependence across quarter boundaries may remain.'}
    results['gnn_paired_quarterly_bootstrap'] = {name:{'estimate':mae(reference)-mae('gnn'),'ci95':[values[49],values[1949]],'blocks':len(keys)} for name,reference,values in [('versus_no_graph_mlp','mlp_no_graph',neural_vs_mlp),('versus_directed_ridge','graph',neural_vs_ridge)]}
    return results, predictions


def write_rows(path, rows):
    if not rows: return
    with open(path,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def main():
    global RETURN_CONVENTION
    p=argparse.ArgumentParser(); p.add_argument('--prices',required=True); p.add_argument('--events',required=True); p.add_argument('--edges',required=True); p.add_argument('--universe',required=True); p.add_argument('--output',default='output'); p.add_argument('--return-convention', choices=['log','simple'], default='log'); p.add_argument('--placebo-repeats',type=int,default=100); p.add_argument('--group-control',action='store_true',help='Add lagged equal-weight peer cohort excess return, excluding source and recipient'); p.add_argument('--exploratory-dates',action='store_true',help='Use RDQ-aligned sessions and edge start dates without disclosure dates; NOT point-in-time verified')
    a=p.parse_args();
    if a.placebo_repeats < 0: p.error('--placebo-repeats must be nonnegative')
    RETURN_CONVENTION=a.return_convention; out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    universe={r['ticker'].upper() for r in read_csv(a.universe,['ticker'])}
    if len(universe)<2 or 'SPY' in universe: raise ValueError('universe must contain at least two unique non-SPY tickers')
    prices,dates,events,edges=load(a.prices,a.events,a.edges)
    for h in (6,21):
        rows,counts=build_rows(prices,dates,events,edges,universe,h,a.exploratory_dates,group_control=a.group_control)
        results,pred=evaluate(rows,edges,universe,placebo_repeats=a.placebo_repeats,exploratory_dates=a.exploratory_dates)
        event_rows,event_counts=build_rows(prices,dates,events,edges,universe,h,a.exploratory_dates,require_history=False)
        snapshots = edge_snapshots(event_rows, edges, a.exploratory_dates)
        by_event = {row['event_id']: snapshots[row['date']] for row in event_rows}
        with open(out/f'graph_snapshots_2_{h}.csv','w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=['date','supplier','customer'])
            writer.writeheader()
            for date, pairs in sorted(snapshots.items()):
                for supplier,customer in sorted(pairs):
                    writer.writerow({'date':date,'supplier':supplier,'customer':customer})
        write_rows(out/f'graph_snapshot_counts_2_{h}.csv',[{'date':d,'edge_count':len(es)} for d,es in sorted(snapshots.items())])
        event_study = summarize_events(event_rows, by_event, universe, placebo_repeats=a.placebo_repeats)
        (out/f'results_2_{h}.json').write_text(json.dumps({'mode':'exploratory_date_only' if a.exploratory_dates else 'verified_inputs_required','return_convention':RETURN_CONVENTION,'group_control':a.group_control,'counts':counts,'event_study_counts':event_counts,'event_study':event_study,'evaluation':results},indent=2)+'\n')
        write_rows(out/f'panel_2_{h}.csv',rows); write_rows(out/f'predictions_2_{h}.csv',pred)

if __name__ == '__main__': main()
