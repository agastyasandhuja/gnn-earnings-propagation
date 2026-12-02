"""Separate, provisional archive-target calibration screen; never places trades."""
import argparse
from collections import Counter, defaultdict
import concurrent.futures
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import fmean
from statistics import median
from zoneinfo import ZoneInfo

if __package__:
    from .acquire_broad_earnings import Archive,literal,write_new
    from .broad_forecast_provenance import choose_commit
else:
    from acquire_broad_earnings import Archive,literal,write_new
    from broad_forecast_provenance import choose_commit

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data/acquired/broad_earnings_20261119'
HISTORY=ROOT/'data/acquired/broad_forecast_history_20261119'
DEST=ROOT/'data/acquired/broad_archive_calibration_20261119'
OUTPUT=ROOT/'output/broad_archive_calibration'
NY=ZoneInfo('America/New_York')


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stamp(value):
    parsed=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
    return parsed.replace(tzinfo=dt.timezone.utc) if parsed.tzinfo is None else parsed.astimezone(dt.timezone.utc)


def prepare():
    DEST.mkdir(parents=True,exist_ok=True)
    protocol=ROOT/'docs/protocol-broad-archive-calibration-screen.md'
    files=[SOURCE/'universe.json',SOURCE/'acquisition_plan.json',SOURCE/'baseline_history.json',
           SOURCE/'first_seen_quarters.json',HISTORY/'known_forecast_commit_union.json']
    source_hashes={str(f.relative_to(ROOT)):sha(f) for f in files}
    actual={};baseline_time=read(SOURCE/'acquisition_plan.json')['baseline_commit_utc']
    for row in read(SOURCE/'baseline_history.json')['rows']:
        if row['reported'] is not None:
            actual.setdefault((row['act_symbol'],row['period_end_date']),{**row,'actual_known_at':baseline_time,'actual_vintage':'baseline'})
    for row in read(SOURCE/'first_seen_quarters.json')['rows']:
        actual.setdefault((row['act_symbol'],row['period_end_date']),{**row,'actual_known_at':row['observed_utc'],'actual_vintage':'first_complete'})
    universe={r['act_symbol'] for r in read(SOURCE/'universe.json')['rows']}
    # Inventory retains unavailable quarters instead of replacing them.
    inventory=HISTORY/'inventory.json';source_hashes[str(inventory.relative_to(ROOT))]=sha(inventory)
    logs=read(HISTORY/'known_forecast_commit_union.json')['rows']
    records=[];metadata_hashes={}
    for candidate in read(inventory)['rows']:
        ticker,period=candidate['ticker'],candidate['period_end']
        if ticker not in universe:
            raise ValueError('Issuer outside fixed universe')
        row={'ticker':ticker,'period_end':period,'status':'unprepared','certified_training_eligible':False}
        value=actual.get((ticker,period))
        if value is None:
            row['status']='actual_unavailable';records.append(row);continue
        row.update(actual_eps=value['reported'],actual_known_at=value['actual_known_at'],actual_vintage=value['actual_vintage'])
        file=SOURCE/'issuer_identity'/f'{ticker}_submissions.json'
        if not file.exists():
            row['status']='metadata_missing';records.append(row);continue
        metadata_hashes[str(file.relative_to(ROOT))]=sha(file)
        data=read(file);recent=data['filings']['recent'];end=dt.date.fromisoformat(period)
        candidates=[]
        for i,form in enumerate(recent['form']):
            if form!='8-K' or '2.02' not in recent['items'][i].split(','):
                continue
            age=(dt.date.fromisoformat(recent['filingDate'][i])-end).days
            if 1<=age<=150:
                candidates.append({k:recent[k][i] for k in ['filingDate','reportDate','accessionNumber','primaryDocument']})
        if not candidates:
            row['status']='no_filing_proxy';records.append(row);continue
        date=min(r['filingDate'] for r in candidates)
        filings=[r for r in candidates if r['filingDate']==date]
        row.update(filing_date=date,filing_candidates=filings)
        if len(filings)!=1:
            row['status']='ambiguous_same_date_filings';records.append(row);continue
        row['report_date_equals_filing_date']=filings[0]['reportDate']==date
        cutoff=dt.date.fromisoformat(date)-dt.timedelta(days=10)
        row['forecast_cutoff_date']=cutoff.isoformat()
        chosen=choose_commit(logs,cutoff.isoformat())
        if chosen is None or not 1<=(cutoff-dt.date.fromisoformat(chosen['snapshot_date'])).days<=7:
            row['status']='no_fresh_known_commit';records.append(row);continue
        row.update(status='planned',forecast_commit=chosen['commit_hash'],commit_at=chosen['date'],
                   commit_snapshot_date=chosen['snapshot_date'])
        records.append(row)
    collisions=Counter((r['ticker'],r['filing_date']) for r in records if r.get('filing_date'))
    months=Counter((r['ticker'],r['period_end'][:7]) for r in records)
    for row in records:
        if row.get('filing_date') and collisions[(row['ticker'],row['filing_date'])]>1:
            row['status']='quarter_filing_collision'
        if months[(row['ticker'],row['period_end'][:7])]>1:
            row['status']='duplicate_issuer_month'
    grouped=defaultdict(list)
    for index,row in enumerate(records):
        if row['status']=='planned':
            grouped[row['forecast_commit']].append(index)
    requests=[]
    for commit,indices in sorted(grouped.items()):
        for offset in range(0,len(indices),10):
            group=indices[offset:offset+10]
            symbols=sorted({records[i]['ticker'] for i in group})
            cutoffs=[dt.date.fromisoformat(records[i]['forecast_cutoff_date']) for i in group]
            start=(min(cutoffs)-dt.timedelta(days=7)).isoformat();end=max(cutoffs).isoformat()
            if (dt.date.fromisoformat(end)-dt.date.fromisoformat(start)).days>14:
                raise ValueError('Unexpected request date span')
            clause=','.join(literal(s,'[A-Z]{1,5}') for s in symbols)
            commit_sql=literal(commit,'[0-9a-v]{32}')
            query=f"SELECT * FROM eps_estimate AS OF {commit_sql} WHERE date>='{start}' AND date<'{end}' AND act_symbol IN ({clause}) AND period IN ('Current Quarter','Next Quarter') ORDER BY act_symbol,date DESC,period"
            request={'id':f'{len(requests):04d}','commit':commit,'symbols':symbols,'start':start,'end':end,'record_indices':group,'query':query}
            for i in group:
                records[i]['query_id']=request['id']
            requests.append(request)
    prepared={'purpose':'Unverified provider-target development screen, not analyst/trading validation',
              'protocol_sha256':sha(protocol),'source_sha256':source_hashes,'metadata_sha256':metadata_hashes,
              'rows':records,'queries':requests,'universe_companies':len(universe)}
    write_new(DEST/'prepared.json',prepared)
    print(json.dumps({'records':len(records),'requests':len(requests),'statuses':dict(Counter(r['status'] for r in records))},indent=2))


def acquire():
    prepared=read(DEST/'prepared.json');folder=DEST/'requests';folder.mkdir(exist_ok=True)
    def request(plan):
        file=folder/(plan['id']+'.json')
        if file.exists():
            old=read(file)
            if old['plan']!=plan:
                raise ValueError('Frozen query plan mismatch')
            return old
        try:
            rows=Archive(DEST/'responses').pages(plan['query'])
            result={'plan':plan,'status':'complete','rows':rows}
        except Exception as error:
            result={'plan':plan,'status':'query_error','error':f'{type(error).__name__}: {error}'}
        write_new(file,result)
        return result
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        pending=[pool.submit(request,p) for p in prepared['queries']]
        for future in concurrent.futures.as_completed(pending):
            result=future.result();results.append(result)
            if len(results)%10==0 or result['status']!='complete':
                print('Completed',len(results),'/',len(pending),'latest',result['plan']['id'],result['status'],flush=True)
    print('Query errors:',sum(r['status']!='complete' for r in results),flush=True)
    assemble()


def fallback():
    folder=DEST/'fallback';folder.mkdir(exist_ok=True)
    for plan in read(DEST/'prepared.json')['queries']:
        original=read(DEST/'requests'/(plan['id']+'.json'))
        if original['status']=='complete' or (folder/(plan['id']+'.json')).exists():
            continue
        steps=[];rows=[];day=dt.date.fromisoformat(plan['start']);end=dt.date.fromisoformat(plan['end'])
        while day<end:
            clause=','.join(literal(s,'[A-Z]{1,5}') for s in plan['symbols'])
            commit=literal(plan['commit'],'[0-9a-v]{32}')
            query=f"SELECT * FROM eps_estimate AS OF {commit} WHERE date='{day}' AND act_symbol IN ({clause}) AND period IN ('Current Quarter','Next Quarter') ORDER BY act_symbol,period"
            try:
                found=Archive(DEST/'responses').pages(query)
                steps.append({'query':query,'status':'complete','rows':found});rows.extend(found)
            except Exception as error:
                steps.append({'query':query,'status':'query_error','error':f'{type(error).__name__}: {error}'})
                break
            day+=dt.timedelta(days=1)
        result={'plan':plan,'status':'complete' if day==end else 'query_error','rows':rows,'steps':steps,
                'original_sha256':sha(DEST/'requests'/(plan['id']+'.json'))}
        write_new(folder/(plan['id']+'.json'),result)
        print('Fallback',plan['id'],result['status'],flush=True)
    assemble()


def assemble():
    resolved=[];unresolved=[]
    for plan in read(DEST/'prepared.json')['queries']:
        file=DEST/'requests'/(plan['id']+'.json')
        if not file.exists():
            unresolved.append(plan['id']);continue
        value=read(file)
        recovery=DEST/'fallback'/(plan['id']+'.json')
        if value['status']!='complete' and recovery.exists():
            value=read(recovery)
        if value['status']!='complete':
            unresolved.append(plan['id']);continue
        resolved.append(value)
    print('Resolved',len(resolved),'unresolved',len(unresolved),unresolved,flush=True)
    if not unresolved:
        write_new(DEST/'resolved_queries.json',{'prepared_sha256':sha(DEST/'prepared.json'),'rows':resolved})


def materialize(records,queries):
    eligible=[];excluded=[]
    for original in records:
        row=dict(original)
        if row['status']!='planned':
            excluded.append(row);continue
        cutoff=dt.date.fromisoformat(row['forecast_cutoff_date'])
        decision=stamp(row['commit_at'])
        if not decision<dt.datetime.combine(cutoff,dt.time.min,NY):
            raise ValueError('Commit violates frozen cutoff')
        candidates=[r for r in queries[row['query_id']] if r['act_symbol']==row['ticker']
                    and r['period_end_date']==row['period_end'] and r['period'] in ('Current Quarter','Next Quarter')
                    and 1<=(cutoff-dt.date.fromisoformat(r['date'])).days<=7]
        if candidates:
            newest=max(r['date'] for r in candidates)
            candidates=[r for r in candidates if r['date']==newest]
        if len(candidates)!=1:
            row['status']='ambiguous_snapshot' if candidates else 'snapshot_target_absent'
            excluded.append(row);continue
        chosen=candidates[0]
        try:
            actual=float(row['actual_eps']);consensus=float(chosen['consensus'])
        except (ValueError,TypeError):
            actual=consensus=float('nan')
        if not math.isfinite(actual) or not math.isfinite(consensus) or abs(consensus)<.01:
            row['status']='invalid_or_nearzero_value';excluded.append(row);continue
        if stamp(row['actual_known_at'])<=decision:
            row['status']='target_actual_already_available';excluded.append(row);continue
        row.update(status='archive_internal_eligible',consensus=consensus,snapshot=chosen,
                   snapshot_date=chosen['date'],snapshot_age_at_cutoff=(cutoff-dt.date.fromisoformat(chosen['date'])).days,
                   target=(actual-consensus)/abs(consensus))
        eligible.append(row)
    return eligible,excluded


def predict_panel(eligible,strict=False):
    available=sorted([r for r in eligible if not strict or r['report_date_equals_filing_date']],
                     key=lambda r:(r['filing_date'],r['ticker'],r['period_end']))
    predictions=[];excluded=Counter()
    for row in available:
        if not '2025-01-01'<=row['filing_date']<='2026-11-19':
            continue
        decision=stamp(row['commit_at']);decision_day=decision.astimezone(NY).date().isoformat()
        prior=[r for r in available if r['filing_date']<decision_day and stamp(r['actual_known_at'])<decision]
        own=[r for r in prior if r['ticker']==row['ticker']]
        if len(own)<4 or len(prior)<4:
            excluded['insufficient_prior_history']+=1;continue
        own=own[-8:]
        pooled_keys=[[r['ticker'],r['period_end']] for r in prior]
        predictions.append({**row,'corrections':{'consensus':0.,'own_median':median(r['target'] for r in own),
                                               'pooled_median':median(r['target'] for r in prior)},
                            'n_prior_own':len(own),'n_prior_pooled':len(prior),
                            'own_training_keys':[[r['ticker'],r['period_end']] for r in own],
                            'pooled_training_keys_sha256':hashlib.sha256(json.dumps(pooled_keys,separators=(',',':')).encode()).hexdigest()})
    return predictions,dict(excluded)


def predict():
    prepared=read(DEST/'prepared.json');resolved=read(DEST/'resolved_queries.json')
    if resolved['prepared_sha256']!=sha(DEST/'prepared.json'):
        raise ValueError('Resolved source plan changed')
    if prepared['protocol_sha256']!=sha(ROOT/'docs/protocol-broad-archive-calibration-screen.md'):
        raise ValueError('Frozen protocol changed')
    queries={r['plan']['id']:r['rows'] for r in resolved['rows']}
    if set(queries)!={r['id'] for r in prepared['queries']}:
        raise ValueError('Unresolved request plan')
    eligible,excluded=materialize(prepared['rows'],queries)
    primary,counts=predict_panel(eligible)
    sensitivity,counts_strict=predict_panel(eligible,True)
    result={'purpose':'Frozen archive-internal diagnostic predictions; no certified training eligibility or trading claim',
            'prepared_sha256':sha(DEST/'prepared.json'),'resolved_sha256':sha(DEST/'resolved_queries.json'),
            'implementation_sha256':sha(Path(__file__)),'eligible':eligible,'excluded':excluded,
            'primary':primary,'primary_exclusions':counts,'same_report_filing_date':sensitivity,
            'same_report_filing_date_exclusions':counts_strict}
    OUTPUT.mkdir(parents=True,exist_ok=True)
    write_new(OUTPUT/'predictions.json',result)
    print(json.dumps({'eligible_records':len(eligible),'exclusions':dict(Counter(r['status'] for r in excluded)),
                      'primary_reports':len(primary),'primary_companies':len({r['ticker'] for r in primary}),
                      'primary_history_exclusions':counts,'sensitivity_reports':len(sensitivity)},indent=2))


def equal_issuer(values):
    by_issuer=defaultdict(list)
    for ticker,value in values:
        by_issuer[ticker].append(value)
    return fmean(fmean(v) for v in by_issuer.values()) if by_issuer else None


def quarter(row):
    day=dt.date.fromisoformat(row['filing_date'])
    return f'{day.year}-Q{(day.month-1)//3+1}'


def score_panel(rows):
    if not rows:
        return {'n_reports':0,'screen_pass':False}
    models={}
    for name in ('consensus','own_median','pooled_median'):
        errors=[r['corrections'][name]-r['target'] for r in rows]
        quarters=defaultdict(list)
        for row,error in zip(rows,errors):
            quarters[quarter(row)].append(abs(error))
        models[name]={'equal_issuer_mae':equal_issuer([(r['ticker'],abs(e)) for r,e in zip(rows,errors)]),
                      'pooled_mae':fmean(abs(e) for e in errors),'quarter_equal_mae':fmean(fmean(v) for v in quarters.values()),
                      'relative_rmse':math.sqrt(fmean(e*e for e in errors)),
                      'dollar_eps_mae':fmean(abs(e)*abs(r['consensus']) for r,e in zip(rows,errors)),
                      'sign_accuracy':fmean(((r['corrections'][name]>0)-(r['corrections'][name]<0))==((r['target']>0)-(r['target']<0)) for r in rows)}
    paired={};diagnostics={}
    for baseline in ('consensus','pooled_median'):
        blocks=defaultdict(list);firms=defaultdict(list)
        for row in rows:
            improvement=abs(row['corrections'][baseline]-row['target'])-abs(row['corrections']['own_median']-row['target'])
            blocks[quarter(row)].append((row['ticker'],improvement));firms[row['ticker']].append(improvement)
        values=list(blocks.values());rng=random.Random(17);draws=[]
        for _ in range(5000):
            sample=[item for block in rng.choices(values,k=len(values)) for item in block]
            draws.append(equal_issuer(sample))
        draws.sort()
        paired[baseline]={'improvement':equal_issuer([item for b in values for item in b]),
                          'family_adjusted_one_sided_lower_bound':draws[125],'bootstrap_seed':17,'resamples':5000,
                          'quarter_blocks':len(values)}
        diagnostics[baseline]={'per_issuer_improvement':{t:fmean(v) for t,v in sorted(firms.items())},
                               'per_quarter_improvement':{q:equal_issuer(v) for q,v in sorted(blocks.items())}}
    broad_counts=len({r['ticker'] for r in rows})>=20 and len(rows)>=100 and len({quarter(r) for r in rows})>=4
    return {'n_reports':len(rows),'n_companies':len({r['ticker'] for r in rows}),
            'n_quarters':len({quarter(r) for r in rows}),'models':models,'paired':paired,'diagnostics':diagnostics,
            'always_positive_sign_accuracy':fmean(r['target']>0 for r in rows),'broad_coverage_gate':broad_counts,
            'screen_pass':broad_counts and all(v['improvement']>0 and v['family_adjusted_one_sided_lower_bound']>0 for v in paired.values()),
            'verified_forecasting_or_trading_success':False}


def score():
    path=OUTPUT/'predictions.json';predictions=read(path)
    if predictions['implementation_sha256']!=sha(Path(__file__)):
        raise ValueError('Implementation changed after prediction freeze')
    result={'purpose':'Provisional archive-target development screen, not validated EPS accuracy or trading edge',
            'predictions_sha256':sha(path),'primary':score_panel(predictions['primary']),
            'same_report_filing_date':score_panel(predictions['same_report_filing_date']),
            'limitations':['Inspected historical outcomes and project-wide research search.',
                           'Provider EPS accounting target and first public release incompletely verified.',
                           'Filing-date proxy and a different, earlier horizon than original EPS protocol.',
                           'Older latest-commit coverage and public push times incompletely verified.',
                           'Missing source coverage may be selective; fixed universe is never replaced.']}
    write_new(OUTPUT/'results.json',result)
    print(json.dumps({k:v for k,v in result['primary'].items() if k!='diagnostics'},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['prepare','acquire','fallback','assemble','predict','score'])
    args=parser.parse_args()
    {'prepare':prepare,'acquire':acquire,'fallback':fallback,'assemble':assemble,'predict':predict,'score':score}[args.stage]()
