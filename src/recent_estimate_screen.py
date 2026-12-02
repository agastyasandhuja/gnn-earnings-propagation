"""Frozen literal recent-column forecast comparison; provisional, without fitting."""
import argparse
from collections import defaultdict,Counter
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import fmean

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/acquired/recent_estimate_screen_20261120'
OUT=ROOT/'output/recent_estimate_screen'
PARENT=ROOT/'output/broad_archive_calibration/predictions.json'
MODELS=('recent','consensus','own_median','pooled_median')


def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,value):
    payload=json.dumps(value,indent=2)+'\n'
    if path.exists() and path.read_text()!=payload:raise ValueError('Frozen artifact differs: '+str(path))
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(payload)


def select(rows):
    eligible=[];excluded=[]
    for row in rows:
        try:value=float(row['snapshot']['recent'])
        except (ValueError,TypeError):value=float('nan')
        if not math.isfinite(value):
            excluded.append({'ticker':row['ticker'],'period_end':row['period_end'],'reason':'missing_or_nonfinite_recent'});continue
        consensus=row['consensus']
        if abs(consensus)<.01:raise ValueError('Parent denominator guard violated')
        forecasts={name:consensus+abs(consensus)*row['corrections'][name] for name in MODELS if name!='recent'}
        forecasts['recent']=value
        eligible.append({'ticker':row['ticker'],'period_end':row['period_end'],'filing_date':row['filing_date'],
                         'commit_at':row['commit_at'],'forecast_commit':row['forecast_commit'],
                         'forecast_cutoff_date':row['forecast_cutoff_date'],'actual_eps':float(row['actual_eps']),
                         'snapshot':row['snapshot'],'forecasts':forecasts,'normalizer':abs(consensus),
                         'certified_training_eligible':False})
    return eligible,excluded


def prepare():
    parent=read(PARENT);primary,excluded=select(parent['primary']);strict,strict_excluded=select(parent['same_report_filing_date'])
    frozen={'purpose':'Literal archive-field diagnostic; vendor mapping unverified and no model fitting',
            'protocol_sha256':sha(ROOT/'docs/protocol-recent-estimate-screen.md'),
            'implementation_sha256':sha(Path(__file__)),'parent_sha256':sha(PARENT),
            'publisher_documentation_sha256':sha(DATA/'publisher_documentation.json'),
            'parent_reports':len(parent['primary']),'primary':primary,'excluded':excluded,
            'same_report_filing_date':strict,'same_report_filing_date_excluded':strict_excluded}
    save(OUT/'frozen_predictions.json',frozen)
    print(json.dumps({'parent_reports':len(parent['primary']),'primary_reports':len(primary),
                      'primary_companies':len({r['ticker'] for r in primary}),'excluded':len(excluded),'sensitivity_reports':len(strict)},indent=2))


def equal_company(values):
    grouped=defaultdict(list)
    for ticker,value in values:grouped[ticker].append(value)
    return fmean(fmean(v) for v in grouped.values())


def quarter(row):
    date=dt.date.fromisoformat(row['filing_date']);return (date.year,(date.month-1)//3+1)


def panel(rows):
    if not rows:return {'n_reports':0,'screen_pass':False}
    losses={};metrics={}
    for name in MODELS:
        error=[(r['forecasts'][name]-r['actual_eps'])/r['normalizer'] for r in rows]
        losses[name]=[abs(e) for e in error]
        metrics[name]={'equal_issuer_mae':equal_company([(r['ticker'],abs(e)) for r,e in zip(rows,error)]),
                       'pooled_relative_mae':fmean(abs(e) for e in error),
                       'dollar_eps_mae':fmean(abs(e)*r['normalizer'] for r,e in zip(rows,error)),
                       'relative_rmse':math.sqrt(fmean(e*e for e in error)),
                       'surprise_sign_accuracy':fmean(((r['forecasts'][name]>r['forecasts']['consensus'])-(r['forecasts'][name]<r['forecasts']['consensus']))==((r['actual_eps']>r['forecasts']['consensus'])-(r['actual_eps']<r['forecasts']['consensus'])) for r in rows)}
    comparisons={};detail={}
    for baseline in MODELS[1:]:
        groups=defaultdict(list);firms=defaultdict(list)
        for i,row in enumerate(rows):
            value=losses[baseline][i]-losses['recent'][i]
            groups[quarter(row)].append((row['ticker'],value));firms[row['ticker']].append(value)
        blocks=[groups[k] for k in sorted(groups)];rng=random.Random(17);draws=[]
        for _ in range(5000):
            sample=[v for b in rng.choices(blocks,k=len(blocks)) for v in b];draws.append(equal_company(sample))
        draws.sort()
        comparisons[baseline]={'improvement':equal_company([v for b in blocks for v in b]),
                               'family_adjusted_one_sided_lower_bound':draws[83],'quarter_blocks':len(blocks),
                               'seed':17,'resamples':5000,'lower_quantile_index':83}
        detail[baseline]={'issuer_improvement':{t:fmean(v) for t,v in sorted(firms.items())},
                          'quarter_improvement':{f'{k[0]}-Q{k[1]}':equal_company(v) for k,v in sorted(groups.items())}}
    enough=len(rows)>=100 and len({r['ticker'] for r in rows})>=20 and len({quarter(r) for r in rows})>=4
    return {'n_reports':len(rows),'n_companies':len({r['ticker'] for r in rows}),'n_quarters':len({quarter(r) for r in rows}),
            'models':metrics,'comparisons':comparisons,'details':detail,'coverage_gate':enough,
            'always_positive_sign_accuracy':fmean(r['actual_eps']>r['forecasts']['consensus'] for r in rows),
            'screen_pass':enough and all(v['improvement']>0 and v['family_adjusted_one_sided_lower_bound']>0 for v in comparisons.values()),
            'verified_forecasting_or_trading_success':False}


def score():
    frozen=read(OUT/'frozen_predictions.json')
    if frozen['implementation_sha256']!=sha(Path(__file__)):raise ValueError('Implementation changed after freeze')
    if frozen['parent_sha256']!=sha(PARENT):raise ValueError('Parent predictions changed')
    if frozen['protocol_sha256']!=sha(ROOT/'docs/protocol-recent-estimate-screen.md'):raise ValueError('Protocol changed')
    result={'purpose':'Post-hoc literal-field diagnostic; unverified mapping, source dates and accounting',
            'frozen_sha256':sha(OUT/'frozen_predictions.json'),'primary':panel(frozen['primary']),
            'same_report_filing_date':panel(frozen['same_report_filing_date']),
            'limitations':['Exact archive-to-publisher field mapping and analyst timestamps unverified.',
                           'Parent filing-proxy, accounting, older-commit and inspected-outcome limitations remain.',
                           'Missing recent coverage is selective; no imputation or company replacement.',
                           'A new post-hoc alternative-field test is not independent replication or trading performance.']}
    save(OUT/'results.json',result)
    print(json.dumps({k:v for k,v in result['primary'].items() if k!='details'},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['prepare','score']);args=parser.parse_args()
    prepare() if args.stage=='prepare' else score()
