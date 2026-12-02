"""Independent checks of the provisional screen's inputs, chronology and losses."""
import argparse
from collections import Counter,defaultdict
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import fmean,median
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/acquired/broad_archive_calibration_20261119'
OUT=ROOT/'output/broad_archive_calibration'
NY=ZoneInfo('America/New_York')


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(value):
    result=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
    return result.replace(tzinfo=dt.timezone.utc) if result.tzinfo is None else result.astimezone(dt.timezone.utc)


def verify_plan():
    p=read(DATA/'prepared.json')
    assert sha(ROOT/'docs/protocol-broad-archive-calibration-screen.md')==p['protocol_sha256']
    for name,digest in p['source_sha256'].items():
        assert sha(ROOT/name)==digest
    for name,digest in p['metadata_sha256'].items():
        assert sha(ROOT/name)==digest
    companies={r['act_symbol'] for r in read(ROOT/'data/acquired/broad_earnings_20261119/universe.json')['rows']}
    assert len(companies)==100 and {r['ticker'] for r in p['rows']}==companies
    keys=[(r['ticker'],r['period_end']) for r in p['rows']]
    assert len(keys)==len(set(keys))
    plans={q['id']:q for q in p['queries']}
    assert len(plans)==len(p['queries'])
    covered=[]
    for q in p['queries']:
        assert len(q['symbols'])<=10 and set(q['symbols'])<=companies
        assert 1<=(dt.date.fromisoformat(q['end'])-dt.date.fromisoformat(q['start'])).days<=14
        assert f"AS OF '{q['commit']}'" in q['query']
        assert f"date>='{q['start']}'" in q['query'] and f"date<'{q['end']}'" in q['query']
        expected_symbols=sorted({p['rows'][i]['ticker'] for i in q['record_indices']})
        assert expected_symbols==q['symbols']
        covered.extend(q['record_indices'])
        for i in q['record_indices']:
            row=p['rows'][i]
            assert row['status']=='planned' and row['query_id']==q['id'] and row['forecast_commit']==q['commit']
    assert len(covered)==len(set(covered))==sum(r['status']=='planned' for r in p['rows'])
    logs=read(ROOT/'data/acquired/broad_forecast_history_20261119/known_forecast_commit_union.json')['rows']
    source=ROOT/'data/acquired/broad_earnings_20261119'
    known={};baseline=read(source/'acquisition_plan.json')['baseline_commit_utc']
    for r in read(source/'baseline_history.json')['rows']:
        if r['reported'] is not None:
            known.setdefault((r['act_symbol'],r['period_end_date']),(r['reported'],baseline,'baseline'))
    for r in read(source/'first_seen_quarters.json')['rows']:
        known.setdefault((r['act_symbol'],r['period_end_date']),(r['reported'],r['observed_utc'],'first_complete'))
    for row in p['rows']:
        assert row['certified_training_eligible'] is False
        value=known.get((row['ticker'],row['period_end']))
        if value is None:
            assert row['status']=='actual_unavailable'
        else:
            assert (row['actual_eps'],row['actual_known_at'],row['actual_vintage'])==value
        if row['status']!='planned':
            continue
        cutoff=dt.date.fromisoformat(row['forecast_cutoff_date'])
        assert (dt.date.fromisoformat(row['filing_date'])-cutoff).days==10
        assert utc(row['commit_at'])<dt.datetime.combine(cutoff,dt.time.min,NY)
        choices=[]
        for log in logs:
            if not log['message'].startswith('eps_estimate ') or not log['message'].endswith(' update'):
                continue
            date=log['message'].split()[1]
            if 1<=(cutoff-dt.date.fromisoformat(date)).days<=14 and utc(log['date'])<dt.datetime.combine(cutoff,dt.time.min,NY):
                choices.append(log)
        newest=max(choices,key=lambda r:(r['date'],r['commit_hash']))
        assert newest['commit_hash']==row['forecast_commit'] and newest['date']==row['commit_at']
        assert 1<=(cutoff-dt.date.fromisoformat(newest['message'].split()[1])).days<=7
        metadata=read(ROOT/'data/acquired/broad_earnings_20261119/issuer_identity'/f"{row['ticker']}_submissions.json")['filings']['recent']
        period=dt.date.fromisoformat(row['period_end'])
        candidates=[metadata['filingDate'][i] for i,f in enumerate(metadata['form']) if f=='8-K'
                    and '2.02' in metadata['items'][i].split(',') and 1<=(dt.date.fromisoformat(metadata['filingDate'][i])-period).days<=150]
        assert min(candidates)==row['filing_date']
    result={'status':'passed','records':len(p['rows']),'universe_companies':100,'planned_queries':len(plans),
            'planned_records':len(covered),'planned_companies':len({p['rows'][i]['ticker'] for i in covered}),
            'prepared_sha256':sha(DATA/'prepared.json'),'not_a_performance_result':True}
    (DATA/'independent_plan_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def close(a,b):
    assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-11),(a,b)


def query_pages(query):
    rows=[]
    for offset in range(0,100000,200):
        sql=query+f' LIMIT 200 OFFSET {offset}'
        record=read(DATA/'responses'/(hashlib.sha256(sql.encode()).hexdigest()+'.json'))
        assert record['sql_query']==sql and record['response']['sql_query']==sql
        assert record['response']['query_execution_status']=='Success'
        page=record['response']['rows'];assert len(page)<=200
        rows.extend(page)
        if len(page)<200:
            return rows
    raise ValueError('Missing complete final page')


def verify_resolved_sources():
    prepared=read(DATA/'prepared.json');resolved=read(DATA/'resolved_queries.json')
    assert resolved['prepared_sha256']==sha(DATA/'prepared.json')
    plans={q['id']:q for q in prepared['queries']}
    assert len(resolved['rows'])==len(plans)
    seen=set()
    for result in resolved['rows']:
        plan=result['plan'];assert plan==plans[plan['id']] and plan['id'] not in seen
        seen.add(plan['id'])
        original=read(DATA/'requests'/(plan['id']+'.json'))
        if original['status']=='complete':
            assert result==original and query_pages(plan['query'])==result['rows']
        else:
            assert result==read(DATA/'fallback'/(plan['id']+'.json'))
            assert result['status']=='complete' and result['original_sha256']==sha(DATA/'requests'/(plan['id']+'.json'))
            start=dt.date.fromisoformat(plan['start']);end=dt.date.fromisoformat(plan['end']);recovered=[]
            assert len(result['steps'])==(end-start).days
            for offset,step in enumerate(result['steps']):
                assert step['status']=='complete' and f"date='{start+dt.timedelta(days=offset)}'" in step['query']
                assert f"AS OF '{plan['commit']}'" in step['query']
                assert query_pages(step['query'])==step['rows']
                recovered.extend(step['rows'])
            assert recovered==result['rows']
        assert all(r['act_symbol'] in plan['symbols'] and plan['start']<=r['date']<plan['end'] for r in result['rows'])
    assert seen==set(plans)


def issuer_mean(pairs):
    groups=defaultdict(list)
    for ticker,value in pairs:
        groups[ticker].append(value)
    return fmean(fmean(v) for v in groups.values())


def check_panel(predictions,eligible,strict,score):
    available=sorted([r for r in eligible if not strict or r['report_date_equals_filing_date']],key=lambda r:(r['filing_date'],r['ticker'],r['period_end']))
    reconstructed=[]
    for target in available:
        if not '2025-01-01'<=target['filing_date']<='2026-11-19':
            continue
        decision=utc(target['commit_at']);day=decision.astimezone(NY).date().isoformat()
        history=[r for r in available if r['filing_date']<day and utc(r['actual_known_at'])<decision]
        own=[r for r in history if r['ticker']==target['ticker']][-8:]
        if len(own)<4 or len(history)<4:
            continue
        reconstructed.append((target,own,history))
    assert [(r['ticker'],r['period_end']) for r in predictions]==[(r['ticker'],r['period_end']) for r,_,_ in reconstructed]
    for actual,(target,own,history) in zip(predictions,reconstructed):
        assert actual['own_training_keys']==[[r['ticker'],r['period_end']] for r in own]
        keys=[[r['ticker'],r['period_end']] for r in history]
        assert actual['pooled_training_keys_sha256']==hashlib.sha256(json.dumps(keys,separators=(',',':')).encode()).hexdigest()
        assert actual['n_prior_pooled']==len(history)
        close(actual['corrections']['own_median'],median(r['target'] for r in own))
        close(actual['corrections']['pooled_median'],median(r['target'] for r in history))
    if not predictions:
        assert score['n_reports']==0 and score['screen_pass'] is False
        return
    losses={}
    for model in ['consensus','own_median','pooled_median']:
        # Reconstruct dollar EPS predictions, then normalize errors independently.
        values=[]
        for r in predictions:
            forecast=r['consensus']+abs(r['consensus'])*r['corrections'][model]
            values.append(abs(float(r['actual_eps'])-forecast)/abs(r['consensus']))
        losses[model]=values
        close(issuer_mean([(r['ticker'],v) for r,v in zip(predictions,values)]),score['models'][model]['equal_issuer_mae'])
        close(fmean(values),score['models'][model]['pooled_mae'])
        close(fmean(v*abs(r['consensus']) for r,v in zip(predictions,values)),score['models'][model]['dollar_eps_mae'])
    for model in ['consensus','pooled_median']:
        blocks=defaultdict(list)
        for i,r in enumerate(predictions):
            d=dt.date.fromisoformat(r['filing_date']);key=(d.year,(d.month-1)//3+1)
            blocks[key].append((r['ticker'],losses[model][i]-losses['own_median'][i]))
        blocks=[blocks[k] for k in sorted(blocks)]
        close(issuer_mean([v for b in blocks for v in b]),score['paired'][model]['improvement'])
        rng=random.Random(17);draws=[]
        for _ in range(5000):
            chosen=rng.choices(range(len(blocks)),k=len(blocks))
            draws.append(issuer_mean([v for i in chosen for v in blocks[i]]))
        draws.sort();close(draws[125],score['paired'][model]['family_adjusted_one_sided_lower_bound'])
    enough=len(predictions)>=100 and len({r['ticker'] for r in predictions})>=20 and score['n_quarters']>=4
    assert score['screen_pass']==(enough and all(r['improvement']>0 and r['family_adjusted_one_sided_lower_bound']>0 for r in score['paired'].values()))
    assert score['verified_forecasting_or_trading_success'] is False


def audit_result():
    result=verify_plan();frozen=read(OUT/'predictions.json');scores=read(OUT/'results.json')
    verify_resolved_sources()
    assert scores['predictions_sha256']==sha(OUT/'predictions.json')
    assert frozen['implementation_sha256']==sha(ROOT/'src/broad_archive_calibration.py')
    assert frozen['prepared_sha256']==sha(DATA/'prepared.json') and frozen['resolved_sha256']==sha(DATA/'resolved_queries.json')
    resolved=read(DATA/'resolved_queries.json')['rows'];by_query={r['plan']['id']:r['rows'] for r in resolved}
    assert len(by_query)==len(read(DATA/'prepared.json')['queries'])
    for row in frozen['eligible']:
        assert row['certified_training_eligible'] is False
        cutoff=dt.date.fromisoformat(row['forecast_cutoff_date'])
        candidates=[r for r in by_query[row['query_id']] if r['act_symbol']==row['ticker'] and r['period_end_date']==row['period_end']
                    and r['period'] in ['Current Quarter','Next Quarter'] and 1<=(cutoff-dt.date.fromisoformat(r['date'])).days<=7]
        latest=max(r['date'] for r in candidates);chosen=[r for r in candidates if r['date']==latest]
        assert len(chosen)==1 and chosen[0]==row['snapshot']
        assert utc(row['actual_known_at'])>utc(row['commit_at'])
        close((float(row['actual_eps'])-float(chosen[0]['consensus']))/abs(float(chosen[0]['consensus'])),row['target'])
    check_panel(frozen['primary'],frozen['eligible'],False,scores['primary'])
    check_panel(frozen['same_report_filing_date'],frozen['eligible'],True,scores['same_report_filing_date'])
    result.update(prediction_chronology_and_losses='passed',primary_reports=len(frozen['primary']),
                  sensitivity_reports=len(frozen['same_report_filing_date']),results_sha256=sha(OUT/'results.json'),
                  verified_strategy_success=False)
    (OUT/'independent_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['plan','result']);args=parser.parse_args()
    print(json.dumps(verify_plan() if args.stage=='plan' else audit_result(),indent=2))
