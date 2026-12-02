#!/usr/bin/env python3
"""Freeze auditable prospective EPS forecasts and score issuer-verified outcomes."""
import argparse,csv,datetime as dt,fcntl,hashlib,json,math,os
from pathlib import Path
from statistics import median,fmean
from zoneinfo import ZoneInfo
from fresh_consensus_bias import known_before_release,normalized

NY=ZoneInfo('America/New_York')
ALLOWED={'BALL','CCK','CL','COST','HSY','KDP','KO','KR','MDLZ','PEP','TGT','SJM'}


def stamp(text):
    value=dt.datetime.fromisoformat(text.replace('Z','+00:00'))
    return value.replace(tzinfo=dt.timezone.utc) if value.tzinfo is None else value


def read_csv(path):
    with path.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def file_hash(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def append_unique(path,records,key_field, conflict_fields, unique_natural=False):
    """Serialize concurrent writes and never replace previously frozen records."""
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a+',encoding='utf-8') as f:
        fcntl.flock(f.fileno(),fcntl.LOCK_EX);f.seek(0)
        existing={}
        for line in f:
            if line.strip():
                r=json.loads(line);existing[r[key_field]]=r
        new=[]
        natural={(r['ticker'],r['period_end']):r[key_field] for r in existing.values()} if unique_natural else {}
        for r in records:
            if unique_natural:
                natural_key=(r['ticker'],r['period_end'])
                if natural_key in natural and natural[natural_key]!=r[key_field]:raise ValueError(f'forecast already frozen for {natural_key}; a new snapshot cannot overwrite or reissue it')
                natural[natural_key]=r[key_field]
            previous=existing.get(r[key_field])
            if previous:
                if any(previous.get(k)!=r.get(k) for k in conflict_fields):raise ValueError(f'conflicting immutable record {r[key_field]}')
                continue
            existing[r[key_field]]=r;new.append(r)
        f.seek(0,os.SEEK_END)
        for r in new:f.write(json.dumps(r,sort_keys=True)+'\n')
        f.flush();os.fsync(f.fileno());fcntl.flock(f.fileno(),fcntl.LOCK_UN)
    return new


def anchor_path(path):
    return path.with_name(path.name+'.anchors.jsonl')


def verify_ledger(path, *, allow_unanchored=False):
    anchor=anchor_path(path)
    data=path.read_bytes() if path.exists() else b''
    if not anchor.exists():
        if data and not allow_unanchored:raise ValueError(f'existing ledger is unanchored: {path}')
        return
    anchors=[json.loads(line) for line in anchor.read_text().splitlines() if line.strip()]
    if not anchors:raise ValueError('empty ledger attestation file')
    for record in anchors:
        length=record['length_bytes']
        if length>len(data) or hashlib.sha256(data[:length]).hexdigest()!=record['sha256']:
            raise ValueError(f'ledger integrity check failed: {path}')
    if anchors[-1]['length_bytes']!=len(data):raise ValueError(f'ledger has unanchored appended content: {path}')


def verify_forecast_math(records):
    for r in records:
        identity='|'.join([r['ticker'],r['period_end'],r['commit_hash']])
        if hashlib.sha256(identity.encode()).hexdigest()!=r['forecast_id']:raise ValueError('forecast identifier mismatch')
        commit=stamp(r['commit_at']);issued=stamp(r['issued_at']); commit_date=commit.astimezone(NY).date().isoformat()
        if commit>issued or any(x['reported_date']>=commit_date for x in r['prior_periods']):raise ValueError('forecast contains unavailable history')
        correction=median(x['relative_error'] for x in r['prior_periods'])
        expected=r['consensus_eps']+abs(r['consensus_eps'])*correction
        if len(r['prior_periods'])<4 or not math.isclose(correction,r['correction_relative'],rel_tol=1e-12,abs_tol=1e-12) or not math.isclose(expected,r['forecast_eps'],rel_tol=1e-12,abs_tol=1e-12):
            raise ValueError('forecast calculation failed integrity check')


def anchor_ledger(path):
    data=path.read_bytes();anchor=anchor_path(path)
    record={'attested_at':dt.datetime.now(dt.timezone.utc).isoformat(),'length_bytes':len(data),
            'sha256':hashlib.sha256(data).hexdigest(),
            'note':'Attestation time is when this hash was recorded; it does not backdate issuance.'}
    if anchor.exists():
        prior=[json.loads(line) for line in anchor.read_text().splitlines() if line.strip()]
        if prior and prior[-1]['length_bytes']==len(data) and prior[-1]['sha256']==record['sha256']:return
    with anchor.open('a',encoding='utf-8') as f:
        f.write(json.dumps(record,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())


def build_forecasts(candidates,history,as_of,hashes):
    if as_of.tzinfo is None:raise ValueError('as_of must be timezone-aware')
    local_date=as_of.astimezone(NY).date(); prior={};results=[];skipped=[];seen_history=set()
    for r in history:
        if r['ticker'] not in ALLOWED or r.get('cutoff_days')!='1' or r.get('status')!='matched':continue
        # Test the public release date before accessing actual EPS; future outcomes are ignored.
        if dt.date.fromisoformat(r['reported_date'])>=local_date:continue
        if r.get('release_date_verified','').lower()!='true' or r.get('eps_basis_verified','').lower()!='true':continue
        if not known_before_release(r,14):continue
        value=normalized(r.get('actual_eps'),r.get('consensus'))
        if value is None:continue
        history_key=(r['ticker'],r['period_end'][:7])
        if history_key in seen_history:raise ValueError(f'duplicate verified historical period {history_key}')
        seen_history.add(history_key)
        prior.setdefault(r['ticker'],[]).append((r['reported_date'],r['period_end'],value,r.get('actual_source_url','')))
    for ticker in prior:prior[ticker].sort()
    for r in candidates:
        ticker=r['ticker']; key=f"{ticker}:{r['period_end']}"
        if ticker not in ALLOWED:skipped.append({'key':key,'reason':'outside_fixed_universe'});continue
        try:
            report=dt.date.fromisoformat(r['scheduled_date']);snapshot=dt.date.fromisoformat(r['snapshot_date'])
            commit=stamp(r['commit_at']);schedule_known=stamp(r['schedule_known_at']);consensus=float(r['consensus'])
        except (ValueError,KeyError,TypeError):skipped.append({'key':key,'reason':'invalid_candidate_fields'});continue
        if report<=local_date:skipped.append({'key':key,'reason':'release_not_strictly_future'});continue
        if commit>as_of or schedule_known>as_of or snapshot>local_date:
            skipped.append({'key':key,'reason':'input_not_yet_public'});continue
        if not 0<(report-snapshot).days<=14:
            skipped.append({'key':key,'reason':'snapshot_outside_14_day_window'});continue
        if not math.isfinite(consensus) or abs(consensus)<.01:
            skipped.append({'key':key,'reason':'invalid_or_nearzero_consensus'});continue
        if not r.get('source_url') or not r.get('schedule_source_url') or not r.get('commit_hash') or not r.get('share_basis'):
            skipped.append({'key':key,'reason':'missing_source_provenance'});continue
        # Match the research protocol: historical labels must predate this snapshot's commit.
        commit_local_date=commit.astimezone(NY).date().isoformat()
        observations=[v for v in prior.get(ticker,[]) if v[0]<commit_local_date]
        if len(observations)<4:skipped.append({'key':key,'reason':'insufficient_prior_verified_reports'});continue
        selected=observations[-8:]; correction=median(x[2] for x in selected)
        identity='|'.join([ticker,r['period_end'],r['commit_hash']]);forecast_id=hashlib.sha256(identity.encode()).hexdigest()
        results.append({'forecast_id':forecast_id,'ticker':ticker,'period_end':r['period_end'],'scheduled_date':report.isoformat(),
          'issued_at':as_of.astimezone(dt.timezone.utc).isoformat(),'snapshot_date':snapshot.isoformat(),'commit_at':commit.isoformat(),
          'commit_hash':r['commit_hash'],'consensus_eps':consensus,'correction_relative':correction,
          'forecast_eps':consensus+abs(consensus)*correction,'prior_count':len(observations),
          'prior_periods':[{'reported_date':x[0],'period_end':x[1],'relative_error':x[2],'actual_source_url':x[3]} for x in selected],
          'source_url':r['source_url'],'share_basis':r['share_basis'],'schedule_source_url':r['schedule_source_url'],'schedule_known_at':schedule_known.isoformat(),
          'model':'trailing8_median_min4','historical_input_sha256':hashes['history'],'candidate_input_sha256':hashes['candidates'],'schedule_input_sha256':hashes.get('schedule',''),
          'note':'Paper EPS forecast, not a return forecast or order. Later source changes do not overwrite this record.'})
    return results,skipped


def build_scores(forecasts,actuals,as_of):
    bykey={}
    for r in actuals:
        key=(r['ticker'],r['period_end'][:7])
        if key in bykey:raise ValueError(f'duplicate actual fiscal period {key}')
        bykey[key]=r
    scores=[];skipped=[]
    for f in forecasts:
        a=bykey.get((f['ticker'],f['period_end'][:7]))
        if not a:continue
        if a.get('release_date_verified','').lower()!='true' or a.get('eps_basis_verified','').lower()!='true' or not a.get('source_url'):
            skipped.append({'forecast_id':f['forecast_id'],'reason':'actual_basis_or_release_unverified'});continue
        issued=stamp(f['issued_at']); report=dt.date.fromisoformat(a['reported_date'])
        if a.get('release_at'):
            release=dt.datetime.fromisoformat(a['release_at'].replace('Z','+00:00'))
            if release.tzinfo is None:
                skipped.append({'forecast_id':f['forecast_id'],'reason':'release_timestamp_missing_timezone'});continue
            if not issued<release<=as_of:
                skipped.append({'forecast_id':f['forecast_id'],'reason':'actual_not_confirmed_after_forecast'});continue
        else:
            if not (issued.astimezone(NY).date()<report<as_of.astimezone(NY).date()):
                skipped.append({'forecast_id':f['forecast_id'],'reason':'date_only_cannot_confirm_order'});continue
        try: actual=float(a.get('actual_eps') or a.get('issuer_actual_eps'))
        except (ValueError,KeyError,TypeError):continue
        if not math.isfinite(actual):continue
        scores.append({'forecast_id':f['forecast_id'],'ticker':f['ticker'],'period_end':f['period_end'],
          'reported_date':a['reported_date'],'scored_at':as_of.astimezone(dt.timezone.utc).isoformat(),
          'actual_eps':actual,'consensus_eps':f['consensus_eps'],'forecast_eps':f['forecast_eps'],
          'consensus_absolute_error':abs(actual-f['consensus_eps']),'model_absolute_error':abs(actual-f['forecast_eps']),
          'actual_source_url':a['source_url'],'schedule_changed':report.isoformat()!=f['scheduled_date'],'in_protocol':0<(report-dt.date.fromisoformat(f['snapshot_date'])).days<=14,'note':'One report; a few observations cannot establish predictive superiority.'})
    return scores,skipped


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    f=sub.add_parser('freeze');f.add_argument('--forecasts',type=Path,required=True);f.add_argument('--schedule',type=Path,required=True);f.add_argument('--history',type=Path,required=True);f.add_argument('--ledger',type=Path,required=True);f.add_argument('--model-record',type=Path,default=Path('output/bias_confirmation_protocol/model_record.json'));f.add_argument('--adopt-existing',action='store_true',help='Attest an existing unanchored ledger now; does not backdate its attestation')
    s=sub.add_parser('score');s.add_argument('--ledger',type=Path,required=True);s.add_argument('--actuals',type=Path,required=True);s.add_argument('--scores',type=Path,required=True)
    r=sub.add_parser('report');r.add_argument('--ledger',type=Path,required=True);r.add_argument('--scores',type=Path,required=True)
    a=p.parse_args();now=dt.datetime.now(dt.timezone.utc)
    if a.command=='freeze':
        model=json.loads(a.model_record.read_text())
        if file_hash(Path(model['model_source']))!=model['sha256']:raise ValueError('frozen model source differs from its recorded hash')
        schedules={r['ticker']:r for r in read_csv(a.schedule)};candidates=[]
        for r in read_csv(a.forecasts):
            if r['period_type']!='Current Quarter' or r['ticker'] not in schedules:continue
            schedule=schedules[r['ticker']]
            candidates.append({**r,'scheduled_date':schedule['scheduled_date'],'schedule_known_at':schedule['retrieved_at_utc'],
              'schedule_source_url':schedule['issuer_schedule_url']})
        records,skipped=build_forecasts(candidates,read_csv(a.history),now,{'history':file_hash(a.history),'candidates':file_hash(a.forecasts),'schedule':file_hash(a.schedule)})
        verify_ledger(a.ledger,allow_unanchored=a.adopt_existing)
        if a.ledger.exists():
            with a.ledger.open(encoding='utf-8') as old:verify_forecast_math([json.loads(line) for line in old if line.strip()])
        new=append_unique(a.ledger,records,'forecast_id',('ticker','period_end','commit_hash','consensus_eps','forecast_eps'),unique_natural=True)
        anchor_ledger(a.ledger)
        print(json.dumps({'new_forecasts':new,'skipped':skipped,'ledger_attestation':str(anchor_path(a.ledger))},indent=2))
    elif a.command=='score':
        verify_ledger(a.ledger);verify_ledger(a.scores)
        with a.ledger.open(encoding='utf-8') as f:forecasts=[json.loads(line) for line in f if line.strip()]
        verify_forecast_math(forecasts)
        records,skipped=build_scores(forecasts,read_csv(a.actuals),now)
        new=append_unique(a.scores,records,'forecast_id',('ticker','period_end','actual_eps','consensus_eps','forecast_eps'))
        anchor_ledger(a.scores)
        print(json.dumps({'new_scores':new,'skipped':skipped},indent=2))
    else:
        verify_ledger(a.ledger);verify_ledger(a.scores)
        with a.ledger.open(encoding='utf-8') as f:forecasts=[json.loads(line) for line in f if line.strip()]
        scores=[]
        if a.scores.exists():
            with a.scores.open(encoding='utf-8') as f:scores=[json.loads(line) for line in f if line.strip()]
        verify_forecast_math(forecasts)
        scored={r['forecast_id'] for r in scores}; valid=[r for r in scores if r['in_protocol']]
        summary={'n_in_protocol':len(valid),'consensus_dollar_mae':fmean(r['consensus_absolute_error'] for r in valid) if valid else None,'forecast_dollar_mae':fmean(r['model_absolute_error'] for r in valid) if valid else None,'consensus_relative_mae':fmean(r['consensus_absolute_error']/abs(r['consensus_eps']) for r in valid) if valid else None,'forecast_relative_mae':fmean(r['model_absolute_error']/abs(r['consensus_eps']) for r in valid) if valid else None}
        print(json.dumps({'frozen_forecasts':forecasts,'scores':scores,'in_protocol_summary':summary,'out_of_protocol_scores':sum(not r['in_protocol'] for r in scores),'unscored_forecast_ids':[r['forecast_id'] for r in forecasts if r['forecast_id'] not in scored], 'warning':'Paper EPS outcomes, not stock returns; small samples do not establish superiority.'},indent=2))

if __name__=='__main__':main()
