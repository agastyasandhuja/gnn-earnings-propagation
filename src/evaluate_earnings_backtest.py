#!/usr/bin/env python3
"""Evaluate frozen earnings models against 2026 prices on identical events."""
import argparse,csv,datetime as dt,hashlib,json,math,random
from collections import Counter,defaultdict
from pathlib import Path
from statistics import fmean
from earnings_backtest_core import event_return,fixed_slot_daily,sign


def read(path):
    with path.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def select(events,dates,prices,window):
    accepted=[];reasons=Counter();occupied={}
    for e in sorted(events,key=lambda x:(x['entry_date'] if window=='primary' else x['drift_entry'],x['ticker'])):
        outcome=event_return(e,prices,window)
        if outcome is None:reasons['missing_endpoint_or_censored']+=1;continue
        start=outcome['entry'];end=outcome['exit']
        between=[d for d in dates if start<=d<=end]
        if not between or between[0]!=start or between[-1]!=end or any((d,t) not in prices for d in between for t in (e['ticker'],'SPY')):
            reasons['missing_intermediate_session']+=1;continue
        if e['ticker'] in occupied and start<occupied[e['ticker']]:reasons['overlap_keep_earlier']+=1;continue
        occupied[e['ticker']]=end;accepted.append({**e,'outcome':outcome})
    return accepted,dict(reasons)


def paired(events,first,second,seed=17):
    blocks=defaultdict(list)
    for e in events:
        d=dt.date.fromisoformat(e['reported_date']);q=f'{d.year}-Q{(d.month-1)//3+1}'
        a,b=sign(first(e)),sign(second(e));excess=e['outcome']['unhedged_excess']
        # One dollar gross slot: half stock/half hedge, fixed 10bps each side.
        difference=.5*(a-b)*excess-.002*(bool(a)-bool(b))
        blocks[q].append((e['ticker'],difference))
    def company_equal(samples):
        firms=defaultdict(list)
        for t,v in samples:firms[t].append(v)
        return fmean(fmean(v) for v in firms.values())
    if not blocks:return None
    values=list(blocks.values());rng=random.Random(seed);draws=[]
    for _ in range(5000):draws.append(company_equal([x for g in rng.choices(values,k=len(values)) for x in g]))
    draws.sort();return {'company_equal_improvement_per_dollar_gross':company_equal([x for g in values for x in g]),
      'ci95':[draws[125],draws[4874]],'quarters':len(values),'n_events':len(events),
      'note':'Calendar-quarter resampling with very few blocks; retrospective and descriptive.'}


def stats(daily,trades,dates):
    net=[daily[d]['net_pnl'] for d in dates];gross=[daily[d]['gross_pnl'] for d in dates]
    nav=1.0;peak=1.0;drawdown=0.0
    for v in net:
        nav+=v;peak=max(peak,nav);drawdown=min(drawdown,nav/peak-1)
    return {'n_trades':len(trades),'first_session':dates[0] if dates else None,'last_session':dates[-1] if dates else None,
      'sessions':len(dates),'gross_pnl_per_initial_dollar':sum(gross),'net_pnl_per_initial_dollar':sum(net),
      'annualized_net_simple':sum(net)*252/len(dates) if dates else None,
      'turnover_per_initial_dollar':sum(daily[d]['turnover'] for d in dates),
      'cost_per_initial_dollar':sum(daily[d]['cost'] for d in dates),
      'max_active_slots':max((daily[d]['active_slots'] for d in dates),default=0),'max_drawdown':drawdown,
      'note':'Fixed initial dollar slots; additive P&L, no reinvestment or financing. Reported return is per initial dollar, not per active dollar.'}


def intercept_only_training_mean(keys, prices):
    return fmean(prices[(e['exit'],e['ticker'])]/prices[(e['entry'],e['ticker'])]-prices[(e['exit'],'SPY')]/prices[(e['entry'],'SPY')] for e in keys) if keys else None


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepared',type=Path,required=True);p.add_argument('--prepared-freeze',type=Path,required=True);p.add_argument('--input-freeze',type=Path,required=True);p.add_argument('--calendar',type=Path,required=True);p.add_argument('--training-prices',type=Path,required=True);p.add_argument('--prices',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():p.error('output must not exist')
    freeze=json.loads(a.prepared_freeze.read_text())
    if hashlib.sha256(a.prepared.read_bytes()).hexdigest()!=freeze['prepared_sha256']:raise ValueError('frozen event/model file has changed')
    inputs=json.loads(a.input_freeze.read_text())
    for path,digest in inputs['sha256'].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest:raise ValueError(f'frozen input changed: {path}')
    if str(a.training_prices) not in inputs['sha256']:raise ValueError('training price file was not part of model freeze')
    train_prices={(r['date'],r['ticker']):float(r['adj_close']) for r in read(a.training_prices)}
    prepared=json.loads(a.prepared.read_text());calendar=[r['date'] for r in read(a.calendar)]
    model=prepared['model'];keys=model.get('training_keys',[])
    training_mean=intercept_only_training_mean(keys,train_prices)
    # The first access to 2026 reaction prices occurs only after the checks above.
    prices={}
    for r in read(a.prices):
        if r['date']>'2026-11-19':continue
        key=(r['date'],r['ticker']);value=float(r['adj_close'])
        if key in prices or not math.isfinite(value) or value<=0:raise ValueError(f'invalid price {key}')
        prices[key]=value
    dates=[d for d in calendar if d<='2026-11-19'];model=prepared['model']
    cohorts={};cases=[]
    if model['available']:
        cases.append(('primary','primary_events','primary',{
          'calibrated':lambda e:model['intercept']+model['slope']*float(e['trailing8_median']),
          'intercept_only':lambda e:training_mean,'always_long':lambda e:1.0}))
    cases.append(('secondary_pead','secondary_events','drift',{
      'calibrated':lambda e:float(e['target'])-float(e['trailing8_median']),
      'raw_surprise':lambda e:float(e['target']),'always_long':lambda e:1.0}))
    all_daily=[];all_trades=[]
    for label,key,window,signals in cases:
        events,exclusions=select(prepared[key],dates,prices,window)
        if not events:
            cohorts[label]={'n_events':0,'exclusions':exclusions};continue
        first=min(e['outcome']['entry'] for e in events);sample_start=min(first,'2026-01-01');sample=[d for d in dates if sample_start<=d<='2026-11-19']
        summaries={}
        for name,signal in signals.items():
            summaries[name]={}
            for cost in (0,10,25):
                daily,trades=fixed_slot_daily(events,dates,prices,signal,cost,window=window)
                summaries[name][str(cost)]=stats(daily,trades,sample)
                if cost==10:
                    all_daily.extend({'strategy':label,'model':name,'date':d,**daily[d]} for d in sample)
                    all_trades.extend({'strategy':label,'model':name,**t} for t in trades)
            daily,trades=fixed_slot_daily(events,dates,prices,signal,10,window=window,actual_exit_notional=True)
            summaries[name]['10_actual_exit_notional_sensitivity']=stats(daily,trades,sample)
        benchmarks=[x for x in signals if x!='calibrated']
        cohorts[label]={'n_events':len(events),'n_companies':len({e['ticker'] for e in events}),
          'n_quarters':len({e['reported_date'][:4]+'Q'+str((int(e['reported_date'][5:7])-1)//3+1) for e in events}),
          'exclusions':exclusions,'models':summaries,
          'paired_vs_benchmarks_10bps':{b:paired(events,signals['calibrated'],signals[b]) for b in benchmarks},
          'event_keys':[{'ticker':e['ticker'],'period_end':e['period_end'],'reported_date':e['reported_date'],'entry':e['outcome']['entry'],'exit':e['outcome']['exit']} for e in events]}
    result={'frozen_model':model,'intercept_only_training_mean':training_mean,'cohorts':cohorts,'warnings':['Retrospective EPS selection and prior exploration mean this is not a pristine time holdout.', 'Short borrow, financing, tax, corporate actions and intraday execution are not modeled.', 'Fixed entry and exit transaction costs approximate exit notional; actual-notional sensitivity is reported.', 'At most four calendar quarters make block inference unreliable.']}
    a.output.mkdir(parents=True);(a.output/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    for name,rows in [('daily.csv',all_daily),('trades.csv',all_trades)]:
        if rows:
            with (a.output/name).open('w',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (a.output/'input_hashes.json').write_text(json.dumps({str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in (a.prepared,a.prepared_freeze,a.input_freeze,a.calendar,a.training_prices,a.prices,Path('src/evaluate_earnings_backtest.py'))},indent=2)+'\n')
    print({name:value['n_events'] for name,value in cohorts.items()})

if __name__=='__main__':main()
