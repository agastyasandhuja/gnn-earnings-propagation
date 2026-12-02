#!/usr/bin/env python3
"""Build 2021–25 development records and evaluate predeclared EPS models."""
import argparse
import csv
import datetime as dt
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from supplier_forecast_model import predict,metrics,MODELS


def read(path):
    with path.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def numeric(value):
    return float(value) if value not in (None,'') else None


def build_records(pairs, revisions, fundamentals, wmt_features):
    rev=defaultdict(dict)
    for r in revisions:
        key=(r['decision_date'],r['ticker'],r['target_period'][:7]);role=r['snapshot_role']
        if r['commit_at'][:10]>=r['decision_date'] or r['snapshot_date']>=r['decision_date']:
            raise ValueError(f'post-decision consensus {key}')
        if role in rev[key]:raise ValueError(f'duplicate consensus snapshot {key} {role}')
        rev[key][role]=r
    facts={(r['decision_date'],r['ticker']):r for r in fundamentals}
    wmt={r['decision_date']:r for r in wmt_features}
    candidates=[]; exclusions=defaultdict(int)
    chosen_dates={}
    for event in pairs:
        for target in event['suppliers']:
            key=(target['ticker'],target['period_end'])
            chosen_dates[key]=max(chosen_dates.get(key,''),event['date'])
    exclusions['prior_competing_decisions']=sum(len(e['suppliers']) for e in pairs)-len(chosen_dates)
    for event in pairs:
        date=event['date']; wkey=(date,'WMT',event['source_period_end'][:7]); source=rev.get(wkey,{}).get('latest')
        if not source or abs(float(source['consensus']))<.01:
            exclusions['missing_or_nearzero_wmt_consensus']+=1;continue
        shock=(event['source_actual_eps']-float(source['consensus']))/abs(float(source['consensus']))
        for target in event['suppliers']:
            ticker=target['ticker']
            if chosen_dates[(ticker,target['period_end'])]!=date:continue
            key=(date,ticker,target['period_end'][:7]); snapshots=rev.get(key,{})
            latest=snapshots.get('latest')
            if not latest or abs(float(latest['consensus']))<.01:
                exclusions['missing_or_nearzero_supplier_consensus']+=1;continue
            expected=float(latest['consensus']); earlier=snapshots.get('earlier')
            change=None
            if earlier and abs(float(earlier['consensus']))>=.01:
                days=(dt.date.fromisoformat(latest['snapshot_date'])-dt.date.fromisoformat(earlier['snapshot_date'])).days
                if days>=7:change=(expected-float(earlier['consensus']))/abs(float(earlier['consensus']))
            fact=facts.get((date,ticker),{}); available=bool(fact.get('filed') and fact['filed']<date and fact.get('period_end') and 0 <= (dt.date.fromisoformat(date)-dt.date.fromisoformat(fact['period_end'])).days<=200)
            wf=wmt.get(date,{})
            candidates.append({'decision_date':date,'ticker':ticker,'period_end':target['period_end'],'outcome_date':target['reported_date'],
                'target':(target['actual_eps']-expected)/abs(expected),'actual_eps':target['actual_eps'],'consensus_eps':expected,
                'revenue_growth_yoy':numeric(fact.get('revenue_growth_yoy')) if available else None,
                'gross_margin':numeric(fact.get('gross_margin')) if available else None,
                'gross_margin_change_yoy':numeric(fact.get('gross_margin_change_yoy')) if available else None,
                'analyst_revision':change,'wmt_eps_surprise':shock,
                'wmt_us_comp_growth':numeric(wf.get('wmt_us_comp_growth')),'wmt_inventory_growth_yoy':numeric(wf.get('wmt_inventory_growth_yoy')),'wmt_gross_margin_change_yoy':numeric(wf.get('wmt_gross_margin_change_yoy')),
                'wmt_guidance_revision':numeric(wf.get('wmt_guidance_revision')),
                'forecast_source':latest['source_url'],'forecast_commit':latest['commit_hash'],
                'fact_source':fact.get('source_url','') if available else ''})
    chosen={}
    for r in candidates:
        key=(r['ticker'],r['period_end'])
        if key not in chosen or chosen[key]['decision_date']<r['decision_date']:chosen[key]=r
    return sorted(chosen.values(),key=lambda r:(r['decision_date'],r['ticker'])),dict(exclusions)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pairs',type=Path,required=True);p.add_argument('--revisions',type=Path,required=True);p.add_argument('--verification',type=Path,required=True);p.add_argument('--fundamentals',type=Path,required=True);p.add_argument('--wmt-features',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():p.error('output must not exist')
    pairs=json.loads(a.pairs.read_text())['source_to_target_pairs']
    if any(s['reported_date']>='2026-01-01' for event in pairs for s in event['suppliers']):p.error('development input includes holdout outcomes')
    verification={(r['ticker'],r['period_end'][:7]):r for r in read(a.verification)}
    for event in pairs:
        for target in event['suppliers']:
            v=verification.get((target['ticker'],target['period_end'][:7]))
            if not v or v['release_date_verified'].lower()!='true' or v['eps_basis_verified'].lower()!='true' or v['reported_date']!=target['reported_date'] or abs(float(v['issuer_actual_eps'])-float(target['actual_eps']))>1e-9:
                p.error(f'unverified supplier EPS or release: {target["ticker"]} {target["period_end"]}')
    rows,exclusions=build_records(pairs,read(a.revisions),read(a.fundamentals),read(a.wmt_features) if a.wmt_features else [])
    dev=[];validation=[]
    for date in sorted({r['decision_date'] for r in rows}):
        year=date[:4]
        if year>'2025':continue
        test=[r for r in rows if r['decision_date']==date and r['outcome_date']<'2026-01-01']
        if not test:continue
        cutoff='2025-01-01' if year=='2025' else date
        train=[r for r in rows if r['decision_date']<cutoff and r['outcome_date']<cutoff]
        predicted=predict(train,test)
        (validation if year=='2025' else dev).extend(predicted)
    fields=['revenue_growth_yoy','gross_margin','gross_margin_change_yoy','analyst_revision','wmt_eps_surprise','wmt_us_comp_growth','wmt_inventory_growth_yoy','wmt_gross_margin_change_yoy','wmt_guidance_revision']
    result={'status':'development_only_not_holdout','rows':rows,'exclusions':exclusions,'development':{'metrics':metrics(dev),'predictions':dev},'validation_2025':{'metrics':metrics(validation),'predictions':validation},
      'feature_coverage':{k:sum(r.get(k) is not None for r in rows) for k in fields},'feature_denominator':len(rows),
      'limitations':['Supplier actual dates and adjusted EPS are matched to issuer verification; consensus accounting basis remains vendor-defined.', 'No 2026 outcomes were evaluated.', 'WMT operating fields absent from supplied file remain missing, not zero facts.']}
    a.output.mkdir(parents=True);(a.output/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    files=[a.pairs,a.revisions,a.fundamentals,a.verification]+([a.wmt_features] if a.wmt_features else [])
    (a.output/'input_hashes.json').write_text(json.dumps({str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in files},indent=2)+'\n')
    print(f'Development records {len(rows)}, validation predictions {len(validation)}.')

if __name__=='__main__':main()
