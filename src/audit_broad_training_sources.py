"""Independent local source-cache, actual-value and snapshot checks; no scoring."""
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'data/acquired/broad_forecast_history_20261119'
SOURCE=ROOT/'data/acquired/broad_earnings_20261119'


def read(path):
    return json.loads(path.read_text())


def cached(query):
    value=read(DEST/'responses'/(hashlib.sha256(query.encode()).hexdigest()+'.json'))
    assert value['sql_query']==query
    assert value['response']['query_execution_status']=='Success'
    return value['response']['rows']


def audit():
    manifest=read(DEST/'primary_source_manifest.json')
    for name,digest in manifest['cache_sha256'].items():
        assert hashlib.sha256((DEST/name).read_bytes()).hexdigest()==digest
    forms={};exhibits={}
    for row in manifest['rows']:
        content=read(DEST/row['cached_file'])['records']
        found=[r for r in content if r['ticker']==row['ticker'] and r['period_end']==row['period_end']]
        assert len(found)==1
        result=found[0];body=result.get('response','')
        assert hashlib.sha256(body.encode()).hexdigest()==row['response_sha256']
        assert len(body)==row['response_characters']
        failure=bool(result.get('error') or re.search(r'Failed to fetch|Internal Error',body))
        assert (row['status']=='failed')==failure
        key=(row['ticker'],row['period_end'])
        target=forms if row['kind']=='forms' else exhibits
        assert key not in target;target[key]=result
        if not failure:
            match=re.search(r'\((https://[^)]+)\)',body)
            assert match and match[1]==row['source_url']
    queue=read(DEST/'training_document_queue.json')['rows']
    eligible={(r['ticker'],r['period_end']) for r in queue if len(r['filing_candidates'])==1 and not r['quarter_release_collision']}
    assert set(forms)==eligible and len(forms)==111 and len(exhibits)==110
    assert set(forms)-set(exhibits)=={('NBIX','2022-12-31')}
    assert '(429)' in forms[('NBIX','2022-12-31')]['response']
    for key,exhibit in exhibits.items():
        form=forms[key]
        assert exhibit['form_url']==form['url']
        assert exhibit['form_ref'] in form['response']
        assert f"【{exhibit['link_id']}†" in form['response']
        url=re.search(r'\((https://[^)]+)\)',exhibit['response'])[1]
        assert url.startswith(form['url'].rsplit('/',1)[0]+'/')
    actuals=read(DEST/'first_two_actual_review.json')['rows']
    assert Counter(r['ticker'] for r in actuals)=={'NBIX':7,'TT':8}
    vendor={}
    for r in read(SOURCE/'baseline_history.json')['rows']+read(SOURCE/'first_seen_quarters.json')['rows']:
        vendor.setdefault((r['act_symbol'],r['period_end_date']),r)
    for row in actuals:
        key=(row['ticker'],row['period_end']);body=re.sub(r'\s+',' ',exhibits[key]['response'])
        assert row['dateline_evidence'] in body and row['actual_evidence'] in body
        evidence=row['actual_evidence']
        if row['ticker']=='NBIX':
            assert row['actual_metric']=='GAAP diluted EPS' and 'non-gaap' not in evidence.lower()
            value=re.search(r'(\()?\s*(\d+\.\d+)\s*(\))?',re.sub(r'^L\d+:','',evidence))
            parsed=float(value[2])*(-1 if value[1] and value[3] else 1)
        else:
            assert row['actual_metric']=='Adjusted continuing EPS'
            value=re.search(r'adjusted continuing EPS.*?\$(\d+\.\d+)',evidence,re.I)
            parsed=float(value[1])
        assert abs(parsed-row['actual_eps'])<1e-12
        assert abs(float(vendor[key]['reported'])-parsed)<1e-12
        assert hashlib.sha256((DEST/row['cache_file']).read_bytes()).hexdigest()==row['cache_sha256']
        assert row['consensus_accounting_basis_verified'] is False
        assert row['first_public_release_exhaustively_verified'] is False
        assert row['usable_for_forecast_training'] is False
    additional=read(DEST/'additional_actual_numeric_review.json')['rows']
    assert Counter(r['ticker'] for r in additional)=={'MA':8,'MKC':8}
    for row in additional:
        key=(row['ticker'],row['period_end']);body=re.sub(r'\s+',' ',exhibits[key]['response'])
        assert row['actual_evidence'] in body
        assert hashlib.sha256((DEST/row['cache_file']).read_bytes()).hexdigest()==row['cache_sha256']
        label=r'adjusted diluted EPS' if row['ticker']=='MA' else r'adjusted earnings per share'
        match=re.search(label+r'[^$]*\$([0-9.]+)',row['actual_evidence'],re.I)
        assert match and abs(float(match[1])-row['actual_eps'])<1e-12
        assert abs(float(vendor[key]['reported'])-row['actual_eps'])<1e-12
        month=int(row['period_end'][5:7]);q=(month-1)//3 if row['ticker']=='MA' else month//3
        assert ['first','second','third','fourth'][q]+' quarter' in row['actual_evidence'].lower()
        assert row['consensus_accounting_basis_verified'] is False and row['usable_for_forecast_training'] is False
    freeze=read(DEST/'first_two_training_snapshot_freeze.json')
    assert freeze['review_sha256']==hashlib.sha256((DEST/'first_two_actual_review.json').read_bytes()).hexdigest()
    assert freeze['known_commits_sha256']==hashlib.sha256((DEST/'known_forecast_commit_union.json').read_bytes()).hexdigest()
    final=read(DEST/'first_two_training_snapshots_exact_fallback.json')
    assert final['source_sha256']==hashlib.sha256((DEST/'first_two_training_snapshots.json').read_bytes()).hexdigest()
    assert [(r['ticker'],r['period_end']) for r in final['rows']]==[(r['ticker'],r['period_end']) for r in actuals]
    log={r['commit_hash']:r for r in read(DEST/'known_forecast_commit_union.json')['rows']}
    ages=[]
    for row in final['rows']:
        assert row['snapshot_status']=='matched'
        release=dt.date.fromisoformat(row['release_date'])
        stamp=dt.datetime.fromisoformat(row['commit_at']).replace(tzinfo=dt.timezone.utc)
        assert stamp < dt.datetime.combine(release,dt.time.min,ZoneInfo('America/New_York'))
        assert log[row['forecast_commit']]['date']==row['commit_at']
        if 'exact_date_queries' in row:
            candidates=[]
            for age,request in enumerate(row['exact_date_queries'],1):
                assert request['status']=='complete'
                query=request['query']
                assert f"date='{release-dt.timedelta(days=age)}'" in query
                assert cached(query)==request['rows'] and len(request['rows'])<200
                matched=[r for r in request['rows'] if r['period_end_date']==row['period_end']]
                if age<len(row['exact_date_queries']):
                    assert not matched
                candidates.extend(request['rows'])
        else:
            query=row['source_query']
            assert f"date>='{release-dt.timedelta(days=14)}'" in query and f"date<'{release}'" in query
            candidates=cached(query+' LIMIT 200 OFFSET 0')
            assert len(candidates)<200 and candidates==row['quarter_rows']
        queries=[r['query'] for r in row.get('exact_date_queries',[])] or [row['source_query']]
        assert all(f"AS OF '{row['forecast_commit']}'" in q and f"act_symbol='{row['ticker']}'" in q for q in queries)
        matching=[r for r in candidates if r['period_end_date']==row['period_end'] and r['act_symbol']==row['ticker']
                  and r['period'] in ('Current Quarter','Next Quarter') and 1 <= (release-dt.date.fromisoformat(r['date'])).days <= 14]
        newest=max(r['date'] for r in matching)
        chosen=[r for r in matching if r['date']==newest]
        assert len(chosen)==1 and chosen==row['exact_matches']
        assert chosen[0]['consensus'] is not None
        age=(release-dt.date.fromisoformat(newest)).days
        assert newest==row['snapshot_date'] and age==row['snapshot_age_days']
        assert row['usable_for_forecast_training'] is False
        ages.append(age)
    result={'status':'passed','readable_forms':110,'readable_exhibits':110,'exhibit_companies':18,
            'retained_form_rate_limit_failures':1,'first_two_actual_numeric_matches':15,
            'additional_actual_numeric_matches':len(additional),'primary_actual_numeric_matches':len(actuals)+len(additional),'fresh_prior_snapshots':len(ages),
            'snapshot_age_range':[min(ages),max(ages)],'original_range_query_errors':sum(r['snapshot_status']=='query_error' for r in read(DEST/'first_two_training_snapshots.json')['rows']),
            'unresolved_snapshot_query_errors':0,'verified_model_training_records':0,
            'note':'Source/numeric/timing checks do not prove consensus equivalence, exhaustive first release, old latest-commit coverage, or forecast/trading performance.',
            'sha256':{name:hashlib.sha256((DEST/name).read_bytes()).hexdigest() for name in
                      ['primary_source_manifest.json','first_two_actual_review.json','additional_actual_numeric_review.json','known_forecast_commit_union.json','first_two_training_snapshot_freeze.json','first_two_training_snapshots.json','first_two_training_snapshots_exact_fallback.json']}}
    (DEST/'primary_training_source_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    audit()
