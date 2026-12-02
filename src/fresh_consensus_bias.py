#!/usr/bin/env python3
"""Predeclared fresh-consensus bias diagnostics; no return or trading inference."""
import argparse
import csv
import datetime as dt
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from statistics import fmean, median
from zoneinfo import ZoneInfo

MODELS=('consensus','trailing8_median','longrun_mean','half_median')


def normalized(actual,consensus):
    try: actual,consensus=float(actual),float(consensus)
    except (ValueError,TypeError):return None
    if not math.isfinite(actual) or not math.isfinite(consensus) or abs(consensus)<0.01:return None
    return (actual-consensus)/abs(consensus)


def known_before_release(row,max_age):
    report=dt.date.fromisoformat(row['reported_date']); snap=dt.date.fromisoformat(row['snapshot_date'])
    commit=dt.datetime.fromisoformat(row['commit_at'].replace('Z','+00:00'))
    if commit.tzinfo is None:commit=commit.replace(tzinfo=dt.timezone.utc)
    cutoff=dt.datetime.combine(report,dt.time.min,ZoneInfo('America/New_York'))
    return 0 < (report-snap).days <= max_age and commit < cutoff


def analyze(raw, tickers, start, end, max_age=14):
    available=[];exclusions=defaultdict(int);seen=set()
    for original in raw:
        row=dict(original)
        if row['ticker'] not in tickers or row.get('cutoff_days','1')!='1':continue
        if row.get('status','matched')!='matched' or not row.get('snapshot_date') or not row.get('commit_at'):
            exclusions['missing_consensus_snapshot']+=1;continue
        basis=row.get('eps_basis_verified',row.get('actual_basis_verified','')).lower()
        release=row.get('release_date_verified',row.get('actual_basis_verified','')).lower()
        if release!='true' or basis!='true':
            exclusions['unverified_release_or_basis']+=1;continue
        if not known_before_release(row,max_age):exclusions['stale_or_post_cutoff']+=1;continue
        value=normalized(row['actual_eps'],row['consensus'])
        if value is None:exclusions['invalid_or_nearzero_consensus']+=1;continue
        key=(row['ticker'],row['period_end'][:7])
        if key in seen:raise ValueError(f'duplicate verified ticker period {key}')
        seen.add(key);row['target']=value;available.append(row)
    available.sort(key=lambda r:(r['reported_date'],r['ticker']))
    predictions=[]
    for row in available:
        if not start<=row['reported_date']<=end:continue
        # Unknown intraday report times: a prior date must precede the local commit date.
        decision=dt.datetime.fromisoformat(row['commit_at'].replace('Z','+00:00'))
        if decision.tzinfo is None:decision=decision.replace(tzinfo=dt.timezone.utc)
        decision_date=decision.astimezone(ZoneInfo('America/New_York')).date().isoformat()
        prior=[p for p in available if p['reported_date']<decision_date]
        own=[p['target'] for p in prior if p['ticker']==row['ticker']]
        pooled=[p['target'] for p in prior]
        if len(own)<4:
            exclusions['insufficient_prior_issuer_reports']+=1;continue
        med=median(own[-8:])
        mean=fmean(own)
        signs=[(x>0)-(x<0) for x in own]
        counts={k:signs.count(k) for k in (-1,0,1)}
        majority=max(counts,key=lambda k:(counts[k],-abs(k),k))
        predictions.append({**row,'n_prior_own':len(own),'n_prior_pooled':len(pooled),'prior_majority_sign':majority,
          'consensus':0.0,'trailing8_median':med,'longrun_mean':mean,'half_median':med*.5,
          'input_eps_consensus':float(row['consensus'])})
    return predictions,dict(exclusions)


def metrics(rows):
    out={}
    for name in MODELS:
        errors=[r[name]-r['target'] for r in rows];firms=defaultdict(list);quarters=defaultdict(list)
        for r,e in zip(rows,errors):
            firms[r['ticker']].append(abs(e))
            d=dt.date.fromisoformat(r['reported_date']);quarters[(d.year,(d.month-1)//3+1)].append(abs(e))
        if errors:
            out[name]={'n_reports':len(rows),'n_firms':len(firms),'relative_eps_mae':fmean(abs(e) for e in errors),
              'relative_eps_rmse':math.sqrt(fmean(e*e for e in errors)),
              'equal_firm_mae':fmean(fmean(x) for x in firms.values()),'equal_quarter_mae':fmean(fmean(x) for x in quarters.values()),
              'dollar_eps_mae':fmean(abs(e)*abs(r['input_eps_consensus']) for e,r in zip(errors,rows)),
              'directional_accuracy':fmean(((r[name]>0)-(r[name]<0))==((r['target']>0)-(r['target']<0)) for r in rows)}
    if rows:
        out['sign_benchmarks']={'always_positive_accuracy':fmean(r['target']>0 for r in rows),
          'prior_majority_accuracy':fmean(r['prior_majority_sign']==((r['target']>0)-(r['target']<0)) for r in rows)}
    return out


def paired_quarter_bootstrap(rows,left='consensus',right='trailing8_median',seed=17,repeats=5000):
    blocks=defaultdict(list)
    for r in rows:
        d=dt.date.fromisoformat(r['reported_date']);key=(d.year,(d.month-1)//3+1)
        blocks[key].append((r['ticker'],abs(r[left]-r['target'])-abs(r[right]-r['target'])))
    if not blocks:return None
    def equal_firm(sample):
        firms=defaultdict(list)
        for ticker,value in sample:firms[ticker].append(value)
        return fmean(fmean(values) for values in firms.values())
    rng=random.Random(seed);values=list(blocks.values());draws=[]
    for _ in range(repeats):
        sample=[v for group in rng.choices(values,k=len(values)) for v in group]
        draws.append(equal_firm(sample))
    draws.sort()
    return {'estimate':equal_firm([v for group in values for v in group]),'ci95':[draws[125],draws[4874]],
            'quarters':len(values),'n_reports':len(rows),'note':'Complete calendar-quarter blocks, equal issuer weights; few blocks give unstable intervals.'}


def diagnostics(rows):
    def difference(subset):
        firms=defaultdict(list)
        for r in subset:firms[r['ticker']].append(abs(r['target'])-abs(r['trailing8_median']-r['target']))
        return fmean(fmean(v) for v in firms.values()) if firms else None
    byfirm=defaultdict(list);byquarter=defaultdict(list)
    for r in rows:
        byfirm[r['ticker']].append(r)
        d=dt.date.fromisoformat(r['reported_date']);byquarter[f'{d.year}-Q{(d.month-1)//3+1}'].append(r)
    firmdiff={k:difference(v) for k,v in sorted(byfirm.items())}
    quarterdiff={k:difference(v) for k,v in sorted(byquarter.items())}
    return {'per_firm_improvement':firmdiff,'per_quarter_improvement':quarterdiff,
      'firms_improved':sum(v>0 for v in firmdiff.values()),'quarters_improved':sum(v>0 for v in quarterdiff.values()),
      'leave_one_firm_out':{t:difference([r for r in rows if r['ticker']!=t]) for t in sorted(byfirm)}}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True);p.add_argument('--tickers',type=Path,required=True);p.add_argument('--start',required=True);p.add_argument('--end',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():p.error('output must not exist')
    with a.input.open(newline='',encoding='utf-8-sig') as f:raw=list(csv.DictReader(f))
    with a.tickers.open(newline='',encoding='utf-8-sig') as f:tickers={r['ticker'] for r in csv.DictReader(f)}
    primary,counts=analyze(raw,tickers,a.start,a.end,14);sensitivity,counts7=analyze(raw,tickers,a.start,a.end,7)
    result={'primary':{'metrics':metrics(primary),'paired':paired_quarter_bootstrap(primary),'diagnostics':diagnostics(primary),'predictions':primary,'exclusions':counts},
            'fresh7_sensitivity':{'metrics':metrics(sensitivity),'paired':paired_quarter_bootstrap(sensitivity),'diagnostics':diagnostics(sensitivity),'predictions':sensitivity,'exclusions':counts7},
            'note':'Fixed models and thresholds; fewer than four prior issuer outcomes are excluded from the shared panel. Snapshot and commit timing apply at supplier pre-release cutoff, not Walmart date.'}
    a.output.mkdir(parents=True);(a.output/'results.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
