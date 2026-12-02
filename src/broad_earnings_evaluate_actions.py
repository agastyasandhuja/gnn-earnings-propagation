#!/usr/bin/env python3
"""Evaluate the frozen first-seen earnings account; never drop missing held prices."""
import argparse,csv,datetime as dt,hashlib,json,math,random
from collections import defaultdict
from pathlib import Path
from statistics import fmean, median
from broad_earnings_engine_actions import simulate,PriceCoverageError


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def performance(rows,bil,dates):
    if len(rows)<2:return None
    first=rows[0]['nav']/(1+rows[0]['daily_return']);last=rows[-1]['nav'];years=(dt.date.fromisoformat(rows[-1]['date'])-dt.date.fromisoformat(rows[0]['date'])).days/365.25
    returns=[r['daily_return'] for r in rows];mu=fmean(returns);sd=math.sqrt(sum((x-mu)**2 for x in returns)/(len(returns)-1))
    excess=[];index={date:i for i,date in enumerate(dates)}
    for r in rows:
        i=index[r['date']]
        if i:excess.append(r['daily_return']-(bil[r['date']]/bil[dates[i-1]]-1))
    em=fmean(excess);es=math.sqrt(sum((x-em)**2 for x in excess)/(len(excess)-1)) if len(excess)>1 else 0
    peak=first;dd=0.0
    for r in rows:peak=max(peak,r['nav']);dd=min(dd,r['nav']/peak-1)
    return {'n_sessions':len(rows),'start':rows[0]['date'],'end':rows[-1]['date'],'total_return':last/first-1,
      'cagr':(last/first)**(1/years)-1 if years else None,'annualized_volatility':sd*math.sqrt(252),
      'excess_bil_sharpe':em/es*math.sqrt(252) if es>1e-10 else None,'max_drawdown':dd,
      'gross_traded_notional':sum(r['turnover'] for r in rows),'mean_stock_exposure':fmean(r['stock_exposure'] for r in rows),
      'note':'CAGR and drawdown computed on one continuous account; BIL earnings, costs and pre-2025 carry positions included.'}


def monthly(rows):
    m={}
    for r in rows:m[r['date'][:7]]=m.get(r['date'][:7],1.0)*(1+r['daily_return'])
    return {k:v-1 for k,v in m.items()}


def block_bootstrap(left,right):
    a,b=monthly(left),monthly(right);months=sorted(set(a)&set(b));diff=[a[m]-b[m] for m in months]
    if len(diff)<6:return {'months':len(diff),'error':'fewer than six months'}
    rng=random.Random(17);draws=[]
    for _ in range(5000):
        sample=[]
        while len(sample)<len(diff):
            start=rng.randrange(len(diff)-5);sample.extend(diff[start:start+6])
        draws.append(12*fmean(sample[:len(diff)]))
    draws.sort();return {'months':len(diff),'block_months':6,'annualized_mean_difference':12*fmean(diff),
      'one_sided_97_5_lower_bound':draws[125],'ci95':[draws[125],draws[4874]],
      'note':'Paired six-month moving blocks; November 2026 is partial and few blocks limit inference.'}


def event_diagnostics(events,dates,prices):
    index={date:i for i,date in enumerate(dates)};complete=[];censored=0;missing=0
    for e in events:
        if not e['entry_date'] or e['entry_date'] < '2025-01-01' or e['entry_date'] not in index:continue
        i=index[e['entry_date']]
        if i+60>=len(dates):censored+=1;continue
        span=dates[i:i+61]
        if any((d,t) not in prices for d in span for t in (e['ticker'],'SPY')):
            missing+=1;continue
        start,end=span[0],span[-1]
        excess=prices[(end,e['ticker'])]/prices[(start,e['ticker'])]-prices[(end,'SPY')]/prices[(start,'SPY')]
        complete.append({'ticker':e['ticker'],'period_end':e['period_end'],'entry_date':start,'exit_date':end,'buy_signal':e['buy'],'stock_minus_spy':excess})
    return {'complete_60_session_events':len(complete),'censored_at_cutoff':censored,'missing_prices':missing,
      'mean_stock_minus_spy_all':fmean(x['stock_minus_spy'] for x in complete) if complete else None,
      'mean_stock_minus_spy_signal':fmean(x['stock_minus_spy'] for x in complete if x['buy_signal']) if any(x['buy_signal'] for x in complete) else None,
      'events':complete,'entry_period':'2025-01-01 onward','note':'Event averages are descriptive and do not represent an investable capital-account return; 60-day windows may overlap or cross later company events.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prepared','freeze','action-manifest','action-code-freeze','calendar','prices','price-manifest','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():p.error('output must not exist')
    freeze=json.loads(a.freeze.read_text())
    if sha(a.prepared)!=freeze['prepared_sha256']:raise ValueError('prepared event ledger changed')
    for path,digest in freeze['sha256'].items():
        if sha(Path(path))!=digest:raise ValueError(f'frozen input changed: {path}')
    action_lock=json.loads(a.action_code_freeze.read_text())
    for path,digest in action_lock['sha256'].items():
        if sha(Path(path))!=digest:raise ValueError(f'frozen corporate-action input changed: {path}')
    action_rows=json.loads(a.action_manifest.read_text())['rows'];actions={}
    for action in action_rows:
        ticker=action['baseline_ticker']
        if ticker in actions:raise ValueError(f'duplicate corporate action {ticker}')
        actions[ticker]=action
    successors={d['ticker'] for action in action_rows for d in action.get('stock_deliveries',[]) if d.get('ticker')}
    manifest=json.loads(a.price_manifest.read_text())
    recorded={str(Path(k).resolve()):v for k,v in manifest['sha256'].items()}
    if recorded.get(str(a.prices.resolve()))!=sha(a.prices):raise ValueError('price file differs from acquisition manifest')
    prepared=json.loads(a.prepared.read_text());universe=set(prepared['universe']);events=prepared['events'];fraction=prepared['threshold']['historical_positive_signal_fraction']
    with a.calendar.open(newline='',encoding='utf-8-sig') as f:dates=[r['date'] for r in csv.DictReader(f) if '2024-09-30'<=r['date']<='2026-11-19']
    if not dates or dates[0]!='2024-09-30':raise ValueError('expected initial 2024-09-30 BIL session')
    prices={};raw_prices={};price_tickers=set();dollar_volume={}
    with a.prices.open(newline='',encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if r['ticker'] not in universe|{'BIL','SPY'}|successors or r['date']<dates[0] or r['date']>dates[-1]:continue
            key=(r['date'],r['ticker']);price=float(r['adj_close'])
            if key in prices or not math.isfinite(price) or price<=0:raise ValueError(f'invalid or duplicate price {key}')
            prices[key]=price;price_tickers.add(r['ticker'])
            try:
                close=float(r['close'])
                if close>0 and math.isfinite(close):raw_prices[key]=close
            except (KeyError,ValueError,TypeError):pass
            try:
                volume=float(r['volume'])
                if key in raw_prices and volume>=0 and math.isfinite(raw_prices[key]*volume):dollar_volume[key]=raw_prices[key]*volume
            except (KeyError,ValueError,TypeError):pass
    missing_tickers=sorted(universe-price_tickers)
    per_ticker_coverage={}
    for ticker in sorted(universe):
        observed=[d for d in dates if (d,ticker) in prices]
        per_ticker_coverage[ticker]={'sessions':len(dates),'available':len(observed),'missing':len(dates)-len(observed),
          'first':observed[0] if observed else None,'last':observed[-1] if observed else None}
    accounts={};full={};trades={};open_positions={};failures={}
    for mode in ('signal','exposure','bil','spy'):
        for cost in (10,25,50):
            try:
                daily,activity,opened=simulate(dates,prices,universe,events,mode=mode,exposure=fraction,cost_bps=cost,identity_ends=prepared['identity_ends'],actions=actions,raw_prices=raw_prices)
            except PriceCoverageError as e:
                failures[f'{mode}:{cost}']=str(e);continue
            evalrows=[r for r in daily if r['date']>='2025-01-01'];bil={d:prices[(d,'BIL')] for d in dates}
            key=f'{mode}:{cost}';full[key]=daily;trades[key]=activity;open_positions[key]=opened
            accounts[key]={'evaluation':performance(evalrows,bil,dates),
              'by_year':{str(y):performance([r for r in evalrows if r['date'][:4]==str(y)],bil,dates) for y in (2025,2026)},
              'by_quarter':{f'{y}-Q{q}':performance([r for r in evalrows if r['date'][:4]==str(y) and (int(r['date'][5:7])-1)//3+1==q],bil,dates) for y in (2025,2026) for q in (1,2,3,4) if any(r['date'][:4]==str(y) and (int(r['date'][5:7])-1)//3+1==q for r in evalrows)},
              'open_positions':len(opened),'trades':len(activity)}
    paired={}
    for cost in (10,25,50):
        k=f'signal:{cost}';b=f'exposure:{cost}'
        if k in full and b in full:paired[str(cost)]=block_bootstrap([r for r in full[k] if r['date']>='2025-01-01'],[r for r in full[b] if r['date']>='2025-01-01'])
    # Report observed daily market dollar volume on entry dates, not capacity or executable spread.
    entry_values=[dollar_volume.get((r['entry_date'],r['ticker'])) for r in events if r['entry_date'] and r['buy']]
    finite=[x for x in entry_values if x is not None]
    liquidity={'eligible_signal_entries':len(entry_values),'entry_day_dollar_volume_available':len(finite),
               'median_entry_day_dollar_volume':median(finite) if finite else None,
               'note':'Raw close times reported volume on the entry date; not average liquidity, capacity, slippage or a fill guarantee.'}
    # Price completeness and fundamental/timestamp audits are separate prerequisites.
    result={'gate':'not_established_until_source_timing_metric_corporate_action_and_independent_audits_pass',
      'coverage':{'universe':len(universe),'tickers_with_any_price':len(universe&price_tickers),'missing_tickers':missing_tickers,
                  'failures':failures,'per_ticker':per_ticker_coverage},'threshold':prepared['threshold'],'event_counts':prepared['counts'],'accounts':accounts,'paired_vs_exposure':paired,
      'open_positions':open_positions,'corporate_action_input':str(a.action_manifest),'liquidity':liquidity,'event_diagnostics':event_diagnostics(events,dates,prices),'note':'No guarantee or live orders; any missing held/execution price invalidates that account. A positive result alone is insufficient.'}
    a.output.mkdir(parents=True);(a.output/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    for key,rows in full.items():
        with (a.output/(key.replace(':','_')+'_daily.csv')).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for key,rows in trades.items():
        if rows:
            with (a.output/(key.replace(':','_')+'_trades.csv')).open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    paths=[a.prepared,a.freeze,a.action_manifest,a.action_code_freeze,a.calendar,a.prices,a.price_manifest,Path('src/broad_earnings_evaluate_actions.py')]
    (a.output/'input_hashes.json').write_text(json.dumps({str(x):sha(x) for x in paths},indent=2)+'\n')
    print(json.dumps({'accounts':len(accounts),'failures':failures,'missing_tickers':missing_tickers}))

if __name__=='__main__':main()
