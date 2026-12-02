#!/usr/bin/env python3
"""Frozen two-family ETF test: development freeze, then heldout evaluation."""
import argparse,csv,datetime as dt,hashlib,json,math,random
from collections import defaultdict
from pathlib import Path
from statistics import fmean
from rotation_engine import month_end_signals,next_session_map,sma_slot_weights,industry_12_1_weights,simulate,performance

ASSETS=('SPY','EFA','IEF','VNQ','DBC')
SECTORS=('XLB','XLE','XLF','XLI','XLK','XLP','XLU','XLV','XLY')
ALL=set(ASSETS)|set(SECTORS)|{'BIL'}


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def load(files, dev_only=False):
    prices={}
    for path in files:
        with path.open(newline='',encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                if r['ticker'] not in ALL:continue
                if dev_only and r['date']>'2015-12-31':raise ValueError('development file contains post-2015 data')
                value=float(r['adj_close']);key=(r['date'],r['ticker'])
                if key in prices or not math.isfinite(value) or value<=0:raise ValueError(f'bad or duplicate price: {key}')
                prices[key]=value
    return prices


def orders_for(dates,prices,family):
    ends=month_end_signals(dates);following=next_session_map(dates);orders={}
    for signal in ends:
        execution=following[signal]
        if execution<'2008-01-01':continue
        weights=sma_slot_weights(signal,ends,prices,ASSETS) if family=='trend' else industry_12_1_weights(signal,ends,prices,SECTORS)
        if weights is not None:orders[execution]={'signal_date':signal,'weights':weights}
    return orders


def static_orders(strategy_orders,weights):
    return {date:{'signal_date':v['signal_date'],'weights':weights} for date,v in strategy_orders.items()}


def volatility(rows):
    values=[r['daily_return'] for r in rows];avg=fmean(values)
    return math.sqrt(sum((x-avg)**2 for x in values)/(len(values)-1))*math.sqrt(252)


def run_base(prices,family):
    all_dates=sorted(d for d,t in prices if t=='SPY')
    orders=orders_for(all_dates,prices,family)
    if not orders:raise ValueError(f'no eligible {family} orders')
    first=min(orders);idx=all_dates.index(first)
    if idx==0:raise ValueError('no preceding session for first execution')
    dates=all_dates[idx-1:];weights={x:1/len(ASSETS if family=='trend' else SECTORS) for x in (ASSETS if family=='trend' else SECTORS)}
    refs={'same_universe':weights,'spy':{'SPY':1.0},'bil':{'BIL':1.0}}
    return dates,orders,refs


def matching(prices):
    output={}
    for family in ('trend','industry'):
        dates,orders,refs=run_base(prices,family);strategy=simulate(dates,prices,orders,cost_bps=10)
        strategy_dev=[r for r in strategy if '2008-01-01'<=r['date']<='2015-12-31']
        sv=volatility(strategy_dev);output[family]={'strategy_development_volatility':sv,'matching':{}}
        for name in ('same_universe','spy'):
            ref=simulate(dates,prices,static_orders(orders,refs[name]),cost_bps=10)
            rv=volatility([r for r in ref if '2008-01-01'<=r['date']<='2015-12-31'])
            ratio=min(1.0,sv/rv) if rv else 1.0
            output[family]['matching'][name]={'comparator_development_volatility':rv,'risky_weight':ratio,'bil_weight':1-ratio,'cap_prevents_leverage':sv>rv}
    return output


def summary(rows,prices,dates):
    result=performance(rows)
    if not result:return None
    allidx={d:i for i,d in enumerate(dates)};differences=[]
    for r in rows:
        i=allidx[r['date']]
        if i<1:continue
        rbil=prices[(r['date'],'BIL')]/prices[(dates[i-1],'BIL')]-1
        differences.append(r['daily_return']-rbil)
    if len(differences)>1:
        mean=fmean(differences);sd=math.sqrt(sum((x-mean)**2 for x in differences)/(len(differences)-1))
        result['annualized_excess_sharpe_over_bil']=mean/sd*math.sqrt(252) if sd else None
    return result


def monthly(rows):
    result={}
    for r in rows:result[r['date'][:7]]=result.get(r['date'][:7],1.0)*(1+r['daily_return'])
    return {k:v-1 for k,v in result.items()}


def paired_block(strategy,comparator,seed=17):
    s=monthly(strategy);b=monthly(comparator);months=sorted(set(s)&set(b));v=[s[m]-b[m] for m in months]
    if len(v)<12:return {'months':len(v),'error':'fewer than 12 months'}
    rng=random.Random(seed);starts=range(len(v)-11);draws=[]
    for _ in range(5000):
        sample=[]
        while len(sample)<len(v):
            i=rng.choice(starts);sample.extend(v[i:i+12])
        draws.append(12*fmean(sample[:len(v)]))
    draws.sort()
    return {'months':len(v),'block_months':12,'annualized_mean_difference':12*fmean(v),
      'one_sided_97_5_percent_lower_bound':draws[125], 'two_sided_95_interval':[draws[125],draws[4874]],
      'note':'Overlapping 12-month moving-block bootstrap of paired monthly arithmetic returns; terminal November 2026 is partial. Two predeclared families; one-sided 97.5% bound per family.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='mode',required=True)
    for name in ('prepare','evaluate'):
        q=sub.add_parser(name);q.add_argument('--development',type=Path,required=True);q.add_argument('--protocol',type=Path,required=True);q.add_argument('--manifest',type=Path,required=True);q.add_argument('--output',type=Path,required=True)
        if name=='evaluate':q.add_argument('--freeze',type=Path,required=True);q.add_argument('--validation',type=Path,required=True);q.add_argument('--terminal',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():p.error('output directory must be new')
    inputs=[a.protocol,a.manifest,a.development,Path('src/rotation_engine.py'),Path('src/run_etf_research.py')]
    if a.mode=='prepare':
        prices=load([a.development],dev_only=True);config=matching(prices)
        a.output.mkdir(parents=True);payload={'prepared_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'config':config,
           'sha256':{str(x):sha(x) for x in inputs},'note':'Risk-match weights fixed using 2008–15 only; no validation or terminal file parsed.'}
        (a.output/'freeze.json').write_text(json.dumps(payload,indent=2)+'\n');print(json.dumps(config,indent=2));return
    frozen=json.loads(a.freeze.read_text())
    for name,digest in frozen['sha256'].items():
        if sha(Path(name))!=digest:raise ValueError(f'frozen input changed: {name}')
    manifest=json.loads(a.manifest.read_text())['sha256']
    recorded={str(Path(name).resolve()):digest for name,digest in manifest.items()}
    for path in (a.development,a.validation,a.terminal):
        if recorded.get(str(path.resolve()))!=sha(path):raise ValueError(f'blind source file differs from input freeze: {path}')
    prices=load([a.development,a.validation,a.terminal]);allresults={};all_daily=[]
    for family in ('trend','industry'):
        dates,orders,refs=run_base(prices,family);weights=frozen['config'][family]['matching']
        schedules={'strategy':orders,'same_universe':static_orders(orders,refs['same_universe']),
                   'spy':static_orders(orders,refs['spy']),'bil':static_orders(orders,refs['bil'])}
        for name in ('same_universe','spy'):
            risk=weights[name]['risky_weight'];blend={k:v*risk for k,v in refs[name].items()};blend['BIL']=1-risk
            schedules[name+'_risk_matched']=static_orders(orders,blend)
        family_results={};primary_runs={}
        for name,plan in schedules.items():
            for cost in (5,10,25):
                rows=simulate(dates,prices,plan,cost_bps=cost)
                slices={'development':[r for r in rows if '2008-01-01'<=r['date']<='2015-12-31'],
                  'validation':[r for r in rows if '2016-01-01'<=r['date']<='2019-12-31'],
                  'terminal':[r for r in rows if '2020-01-01'<=r['date']<='2026-11-19']}
                family_results.setdefault(name,{})[str(cost)]={part:summary(partrows,prices,dates) for part,partrows in slices.items()}
                if cost==10:
                    primary_runs[name]=slices
                    for r in rows:
                        if r['date']>='2016-01-01':all_daily.append({'family':family,'model':name,'date':r['date'],'nav':r['nav'],'daily_return':r['daily_return'],'turnover':r['turnover'],'invested':r['invested'],'risky_exposure':r['risky_exposure'],'cash_proxy_weight':r['cash_proxy_weight']})
        stat={part:{name:paired_block(primary_runs['strategy'][part],primary_runs[name][part]) for name in ('same_universe_risk_matched','spy_risk_matched')} for part in ('validation','terminal')}
        years={str(y):{name:summary([r for r in primary_runs[name]['terminal'] if r['date'][:4]==str(y)],prices,dates) for name in ('strategy','same_universe_risk_matched','spy_risk_matched','bil')} for y in range(2020,2027)}
        allresults[family]={'models':family_results,'paired_blocks_10bps':stat,'terminal_calendar_years_10bps':years,'n_monthly_orders':len(orders)}
    a.output.mkdir(parents=True);(a.output/'results.json').write_text(json.dumps({'frozen_config':frozen['config'],'families':allresults},indent=2)+'\n')
    with (a.output/'daily_10bps.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(all_daily[0]));w.writeheader();w.writerows(all_daily)
    (a.output/'input_hashes.json').write_text(json.dumps({str(x):sha(x) for x in inputs+[a.freeze,a.validation,a.terminal]},indent=2)+'\n')

if __name__=='__main__':main()
