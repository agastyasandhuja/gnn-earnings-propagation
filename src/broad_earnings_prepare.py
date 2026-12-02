#!/usr/bin/env python3
"""Freeze broad earnings threshold and first-observed event keys before price access."""
import argparse,csv,datetime as dt,hashlib,json,math
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

NY=ZoneInfo('America/New_York')
BASELINE_COMMIT='k7i0cal9skus0sm7fc4gg4618jgi01tu'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def num(value):
    try:x=float(value)
    except (TypeError,ValueError):return None
    return x if math.isfinite(x) else None


def eps_surprise(row):
    actual=num(row.get('reported'));expected=num(row.get('estimate'))
    if actual is None or expected is None or abs(expected)<.10:return None
    return (actual-expected)/abs(expected)


def threshold_and_exposure(rows,universe):
    values=[];seen=set()
    for row in rows:
        if row['act_symbol'] not in universe or not ('2021-01-01'<=row['period_end_date']<='2024-06-30'):continue
        key=(row['act_symbol'],row['period_end_date'])
        if key in seen:raise ValueError(f'duplicate baseline key {key}')
        seen.add(key);x=eps_surprise(row)
        if x is not None:values.append(x)
    if not values:raise ValueError('no complete baseline EPS rows')
    values.sort();threshold=values[math.ceil(.8*len(values))-1]
    exposure=sum(x>0 and x>threshold for x in values)/len(values)
    return {'n_baseline':len(values),'threshold':threshold,'quantile':'nearest-rank 80th percentile',
            'historical_positive_signal_fraction':exposure,'floor_abs_estimate':.10}


def first_session_after_observation(observed_utc,dates):
    stamp=dt.datetime.fromisoformat(observed_utc.replace('Z','+00:00'))
    if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=dt.timezone.utc)
    for date in dates:
        day=dt.date.fromisoformat(date)
        if dt.datetime.combine(day,dt.time(9,30),NY)>stamp:return date
    return None


def build_events(rows,universe,dates,threshold,baseline_rows,identity_ends=None,excluded_details=None):
    identity_ends=identity_ends or {}
    if excluded_details is None:excluded_details=[]
    exclusions=Counter();seen={(r['act_symbol'],r['period_end_date']) for r in baseline_rows if r.get('reported') is not None and r.get('estimate') is not None}
    accepted=[]
    for r in sorted(rows,key=lambda x:(x['observed_utc'],x['commit'],x['act_symbol'],x['period_end_date'])):
        ticker=r['act_symbol'];key=(ticker,r['period_end_date'])
        if ticker not in universe:exclusions['outside_frozen_universe']+=1;continue
        if key in seen:exclusions['already_complete_or_later_revision']+=1;continue
        # Mark first complete vendor record even when the value fails eligibility;
        # a later revision cannot replace the first observation.
        if r.get('reported') is None or r.get('estimate') is None:
            exclusions['incomplete_row']+=1;continue
        seen.add(key)
        value=eps_surprise(r)
        if value is None:exclusions['nonfinite_or_small_estimate']+=1;continue
        observed=dt.datetime.fromisoformat(r['observed_utc'].replace('Z','+00:00'))
        if observed.tzinfo is None:observed=observed.replace(tzinfo=dt.timezone.utc)
        period=dt.date.fromisoformat(r['period_end_date']);age=(observed.date()-period).days
        if not 0<=age<=120:exclusions['period_future_or_older_than_120d']+=1;continue
        entry=first_session_after_observation(r['observed_utc'],dates)
        if entry is None:exclusions['pending_no_future_session']+=1
        if entry and ticker in identity_ends and entry>=identity_ends[ticker]:
            exclusions['identity_cutoff_no_new_entry']+=1
            excluded_details.append({'ticker':ticker,'period_end':r['period_end_date'],'observed_utc':observed.isoformat(),'entry_date':entry,'identity_cutoff':identity_ends[ticker],'reason':'no_new_entry_after_identity_cutoff'})
            continue
        accepted.append({'ticker':ticker,'period_end':r['period_end_date'],'observed_utc':observed.isoformat(),
           'commit':r['commit'],'reported':float(r['reported']),'estimate':float(r['estimate']),
           'surprise':value,'buy':value>0 and value>threshold,'entry_date':entry,'period_age_days':age})
    return accepted,dict(exclusions)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('universe','baseline','first-seen','calendar','protocol','source-freeze','identity-end-dates','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():p.error('output directory must be new')
    locked=json.loads(a.source_freeze.read_text())
    for path,digest in locked['sha256'].items():
        if sha(Path(path))!=digest:raise ValueError(f'pre-return universe/protocol input changed: {path}')
    u=json.loads(a.universe.read_text());universe={r['act_symbol'] for r in u['rows']}
    if len(universe)!=100 or u.get('baseline_commit')!=BASELINE_COMMIT:raise ValueError('expected frozen 100-company baseline universe')
    base=json.loads(a.baseline.read_text())['rows'];rows=json.loads(a.first_seen.read_text())['rows']
    with a.calendar.open(newline='',encoding='utf-8-sig') as f:dates=[r['date'] for r in csv.DictReader(f)]
    if dates!=sorted(set(dates)):raise ValueError('calendar sessions must be unique/sorted')
    boundaries=json.loads(a.identity_end_dates.read_text())['rows'];identity_ends={}
    for row in boundaries:
        ticker=row['baseline_symbol'];end=row['no_new_stock_entry_on_or_after']
        if ticker not in universe:raise ValueError(f'identity cutoff outside universe: {ticker}')
        dt.date.fromisoformat(end)
        identity_ends[ticker]=min(identity_ends.get(ticker,end),end)
    details=[];info=threshold_and_exposure(base,universe);events,excluded=build_events(rows,universe,dates,info['threshold'],base,identity_ends,details)
    event_keys=[(e['ticker'],e['entry_date']) for e in events if e['entry_date']]
    if len(event_keys)!=len(set(event_keys)):raise ValueError('multiple first-observed quarters for one issuer at the same entry close; resolve without using returns before freezing')
    out={'threshold':info,'universe':sorted(universe),'events':events,'exclusions':excluded,'identity_ends':identity_ends,'identity_excluded_events':details,
      'counts':{'first_complete_input':len(rows),'eligible':len(events),'signals':sum(r['buy'] for r in events),
       'pending':sum(r['entry_date'] is None for r in events)},
      'warning':'Timestamp is an archive commit, not independent proof of public push/release time. Vendor metric and issuer basis remain subject to audit.'}
    a.output.mkdir(parents=True);(a.output/'prepared.json').write_text(json.dumps(out,indent=2)+'\n')
    inputs=[a.universe,a.baseline,a.first_seen,a.calendar,a.protocol,a.source_freeze,a.identity_end_dates,Path('src/broad_earnings_prepare.py'),Path('src/broad_earnings_engine.py'),Path('src/broad_earnings_evaluate.py')]
    (a.output/'freeze.json').write_text(json.dumps({'created_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'sha256':{str(x):sha(x) for x in inputs},'prepared_sha256':sha(a.output/'prepared.json'),'note':'Threshold, exposure comparator, eligibility and event keys frozen before later stock-return price access.'},indent=2)+'\n')
    print(json.dumps(out['counts']))

if __name__=='__main__':main()
