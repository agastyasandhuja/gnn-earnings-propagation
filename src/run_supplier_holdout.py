#!/usr/bin/env python3
"""Frozen 2026 supplier holdout: run only after model/protocol hash lock."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import fmean
from run_supplier_development import read,build_records
from supplier_forecast_model import predict,metrics,MODELS


def verify_lock(path):
    lock=json.loads(path.read_text())
    for name,expected in lock.get('sha256',lock.get('files',{})).items():
        file=Path(name)
        if hashlib.sha256(file.read_bytes()).hexdigest()!=expected:
            raise ValueError(f'locked file changed: {name}')


def make_pairs(source,targets):
    # Each source can select only its first subsequent verified report per firm;
    # build_records then picks the latest source per supplier-period before coverage checks.
    pairs=[]
    for w in source:
        date=w['reported_date']; selected=[]
        for ticker in ('KHC','CAG','PG','CPB','KMB','GIS'):
            eligible=[r for r in targets if r['ticker']==ticker and 0<(dt.date.fromisoformat(r['reported_date'])-dt.date.fromisoformat(date)).days<=120]
            if not eligible:continue
            r=min(eligible,key=lambda x:x['reported_date'])
            selected.append({'ticker':ticker,'period_end':r['period_end'],'reported_date':r['reported_date'],'actual_eps':r['issuer_actual_eps'], 'release_date_verified':r['release_date_verified'], 'eps_basis_verified':r['eps_basis_verified']})
        if selected:pairs.append({'date':date,'source_period_end':w['period_end'],'source_actual_eps':float(w['actual_eps']),'suppliers':selected})
    return pairs


def train_before_decision(development, decision):
    return [r for r in development if r['decision_date']<decision and r['outcome_date']<decision]


def paired_bootstrap(rows, left, right):
    groups=defaultdict(list)
    for r in rows:groups[r['decision_date']].append(abs(r[left]-r['target'])-abs(r[right]-r['target']))
    if not groups:return None
    values=[fmean(g) for g in groups.values()];rng=random.Random(17)
    draws=sorted(fmean(rng.choices(values,k=len(values))) for _ in range(5000))
    return {'estimate':fmean(values),'ci95':[draws[125],draws[4874]],'n_events':len(values),
            'note':'Whole-decision event bootstrap; a small number of events cannot support reliable uncertainty.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('lock','development','targets','wmt-actuals','revisions','fundamentals','wmt-features','previously-scored','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();verify_lock(a.lock)
    if a.output.exists():p.error('output must not exist')
    development=json.loads(a.development.read_text())['rows']
    if any(r['outcome_date']>='2026-01-01' for r in development):p.error('development includes holdout outcomes')
    previously_scored=json.loads(a.previously_scored.read_text())['source_to_target_pairs']
    previous={(s['ticker'],s['period_end']) for event in previously_scored for s in event['suppliers']}
    targets=read(a.targets);removed=[];unverified=[]
    temporal=[r for r in targets if '2026-01-01'<=r['reported_date']<='2026-11-17']
    source=read(a.wmt_actuals)
    # Find the first subsequent report before assessing label or feature coverage.
    all_pairs=make_pairs(source,temporal)
    pairs=[]
    for event in all_pairs:
        accepted=[]
        for r in event['suppliers']:
            if r['release_date_verified'].lower()!='true' or r['eps_basis_verified'].lower()!='true':
                unverified.append({'ticker':r['ticker'],'period_end':r['period_end'],'reason':'unverified_release_or_eps_basis'});continue
            if (r['ticker'],r['period_end'][:7]) in previous:
                removed.append((r['ticker'],r['period_end']));continue
            r['actual_eps']=float(r['actual_eps']);accepted.append(r)
        if accepted:pairs.append({**event,'suppliers':accepted})
    eligible=[r for r in temporal if r['release_date_verified'].lower()=='true' and r['eps_basis_verified'].lower()=='true' and (r['ticker'],r['period_end'][:7]) not in previous]
    rows,exclusions=build_records(pairs,read(a.revisions),read(a.fundamentals),read(a.wmt_features))
    predictions=[]
    for decision in sorted({r['decision_date'] for r in rows}):
        train=train_before_decision(development,decision)
        predictions.extend(predict(train,[r for r in rows if r['decision_date']==decision]))
    names=('zero','supplier_bias',*MODELS)
    result={'status':'locked_holdout','rows':rows,'predictions':predictions,'metrics':metrics(predictions),
      'paired_vs_consensus':{m:paired_bootstrap(predictions,'zero',m) for m in names if m!='zero'},
      'paired_vs_supplier_bias':{m:paired_bootstrap(predictions,'supplier_bias',m) for m in MODELS},
      'exclusions':exclusions,'previously_scored_exclusions':removed,'unverified_target_exclusions':unverified,
      'target_coverage':len(targets),'eligible_unseen_targets':len(eligible),
      'by_ticker':{ticker:metrics([r for r in predictions if r['ticker']==ticker]) for ticker in sorted({r['ticker'] for r in predictions})},
      'feature_coverage':{field:sum(r.get(field) is not None for r in rows) for field in ('revenue_growth_yoy','gross_margin','gross_margin_change_yoy','analyst_revision','wmt_eps_surprise','wmt_us_comp_growth','wmt_inventory_growth_yoy','wmt_gross_margin_change_yoy','wmt_guidance_revision')},
      'limitations':['Small sample; event bootstrap is descriptive.', 'Feature missingness and vintage matching require individual audit.', 'Later-decision consensus is a separate sensitivity and is not included.']}
    a.output.mkdir(parents=True);(a.output/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    paths=[a.lock,a.development,a.targets,a.wmt_actuals,a.revisions,a.fundamentals,a.wmt_features,a.previously_scored]
    (a.output/'input_hashes.json').write_text(json.dumps({str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},indent=2)+'\n')

if __name__=='__main__':main()
