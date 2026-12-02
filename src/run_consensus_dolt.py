#!/usr/bin/env python3
"""Run strict pre-Walmart consensus vs subsequent supplier EPS diagnostics."""
import argparse
import csv
import json
import random
import math
from pathlib import Path
from statistics import fmean
from consensus_fundamentals import match_events, evaluate_expanding, evaluate_supplier_forecasts, SUPPLIERS


def read(path):
    with path.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--forecasts',type=Path,required=True);p.add_argument('--history',type=Path,required=True)
    p.add_argument('--supplier-events',type=Path,required=True);p.add_argument('--wmt-actuals',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():p.error('output directory must not already exist')
    if not a.wmt_actuals.is_file():p.error(f'verified source-release actual EPS ledger missing: {a.wmt_actuals}')
    forecasts=read(a.forecasts);events=read(a.supplier_events);source=read(a.wmt_actuals)
    history=json.loads(a.history.read_text())['rows']; by_month={}
    for r in history:
        key=(r['act_symbol'],r['period_end_date'][:7])
        if key in by_month:raise ValueError(f'ambiguous vendor actual EPS month {key}')
        by_month[key]=r
    actuals=[]
    for r in events:
        if r['ticker'] not in SUPPLIERS:continue
        month=r['period_end'][:7]; vendor=by_month.get((r['ticker'],month))
        # Keep even absent vendor values so the first future report is not silently skipped.
        actuals.append({'ticker':r['ticker'],'period_end':month,'reported_date':r['date'],
                        'actual_eps':vendor['reported'] if vendor else None,
                        'share_basis':'same_vendor_historical_eps_unverified',
                        'source_url':r['form_url'],'vendor_actual_source':'DoltHub eps_history master'})
    for r in source:
        if r['ticker']!='WMT':raise ValueError('source actual ledger includes non-WMT ticker')
        actuals.append({'ticker':'WMT','period_end':r['period_end'][:7],'reported_date':r['reported_date'],
                        'actual_eps':r['actual_eps'],'share_basis':'wmt_release_basis_verified','original_share_basis':r['share_basis'],
                        'source_url':r['source_url']})
    estimates=[]
    for r in forecasts:
        if r['metric']!='eps' or r['period_type'] not in ('Current Quarter','Next Quarter') or not r['consensus']:continue
        if r['forecast_commit_at'][:10]>=r['wmt_date'] or r['forecast_date']>=r['wmt_date']:continue
        estimates.append({'ticker':r['ticker'],'period_end':r['period_end'][:7],
            'estimate_asof_date':r['forecast_commit_at'][:10],'estimated_eps':r['consensus'],
            'estimate_vintage_status':'verified_point_in_time',
            'share_basis':'wmt_release_basis_verified' if r['ticker']=='WMT' else 'same_vendor_historical_eps_unverified',
            'source_url':r['source_url'],'forecast_commit':r['forecast_commit'],
            'forecast_date':r['forecast_date']})
    wmt=[{'date':r['reported_date']} for r in source]
    pairs,audit=match_events(wmt,estimates,actuals)
    results=evaluate_expanding(pairs)
    source_values=[r['source_signal'] for r in pairs]; targets=[r['equal_weight_target'] for r in pairs]
    if len(pairs)>=2:
        xm=fmean(source_values);ym=fmean(targets);den=sum((x-xm)**2 for x in source_values)
        slope=sum((x-xm)*(y-ym) for x,y in zip(source_values,targets))/den if den else None
    else:slope=None
    clusters=[]
    if len(pairs)>=3:
        rng=random.Random(17)
        for _ in range(5000):
            sample=rng.choices(pairs,k=len(pairs));xb=fmean(r['source_signal'] for r in sample);yb=fmean(r['equal_weight_target'] for r in sample)
            den=sum((r['source_signal']-xb)**2 for r in sample)
            if den:clusters.append(sum((r['source_signal']-xb)*(r['equal_weight_target']-yb) for r in sample)/den)
    clusters.sort()
    reused={}
    for r in pairs:
        for s in r['suppliers']:
            key=s['ticker']+':'+s['period_end'];reused[key]=reused.get(key,0)+1
    output={'method':'Source EPS surprise = (issuer-reported adjusted EPS minus immutable pre-release consensus)/abs(consensus). Target supplier EPS surprise uses first subsequent SEC 2.02 filing date proxy and consensus snapshot committed before WMT release; equal weight within WMT announcement.',
      'caveats':['Supplier release dates are SEC filing-date proxies, not verified release dates.','Supplier reported EPS values are latest vendor history; accounting basis and restatements are not independently verified against frozen estimates.', 'Snapshot commit proves the database value existed, not the vendor methodology or historical consensus lineage.','Source years were explored in earlier analyses; this is not an independent holdout.', 'Fiscal period matching uses ticker and YYYY-MM; verify fiscal period ends independently.', 'Source and target consensus near zero (<1e-6 absolute) excluded; large relative surprises may still dominate.', 'A target report may be reused across adjacent Walmart events; report count and bootstrap dependence limit inference.'],
      'n_events':len(pairs),'n_supplier_pairs':sum(len(r['suppliers']) for r in pairs),
      'reused_target_periods':{k:v for k,v in reused.items() if v>1},'source_to_target_slope':slope,
      'slope_event_bootstrap_ci95':[clusters[int(.025*len(clusters))],clusters[int(.975*len(clusters))-1]] if clusters else None,
      'source_to_target_pairs':pairs,'exclusions':audit,'expanding_origin':results,'supplier_level_expanding':evaluate_supplier_forecasts(pairs)}
    a.output.mkdir(parents=True);(a.output/'results.json').write_text(json.dumps(output,indent=2)+'\n')
    print(f"Matched {len(pairs)} Walmart events and {output['n_supplier_pairs']} supplier reports.")

if __name__=='__main__':main()
