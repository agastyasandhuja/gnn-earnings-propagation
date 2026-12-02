"""Independent stock/date/issuer audit after the original report source audit."""
import argparse
import calendar
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

import duckdb

ROOT=Path(__file__).resolve().parents[1]
FEATURES=ROOT / 'output/sec_stock_earnings_features_v1'
REPORTS=ROOT / 'output/sec_reported_earnings_v1'
IDENTITY=ROOT / 'output/wrds_sec_identity_preflight'
OLD=ROOT / 'output/wrds_customer_momentum_identity_v2'
FROZEN=ROOT / 'data/acquired/sec_graph_earnings_20261126'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def month_end(period):
    year,zero_month=divmod(period,12);month=zero_month+1
    return dt.date(year,month,calendar.monthrange(year,month)[1]).isoformat()


def reference_identity(rows,left,right):
    """Count coverage by interval boundary events, independently of the engine."""
    left,right=(dt.date.fromisoformat(value).toordinal() for value in (left,right))
    if left>right:
        raise ValueError('Inverted independent identity date range')
    labels=set();events=Counter()
    for start,end,cik,gvkey in rows:
        lo,hi=max(start,left),min(end,right)
        if lo<=hi:
            labels.add((cik,gvkey));events[lo]+=1;events[hi+1]-=1
    if not labels:
        return None,'missing_historical_identity'
    if len(labels)>1:
        return None,'competing_or_changed_historical_identity'
    active=covered=0;previous=left
    for boundary,change in sorted(events.items()):
        if active>0:covered+=boundary-previous
        active+=change;previous=boundary
    if active!=0 or covered!=right-left+1:
        return None,'historical_identity_gap'
    cik,gvkey=next(iter(labels))
    return {'cik':cik,'gvkey':gvkey},'verified_continuous_identity'


def reference_stock(permno,period,sector,rows,states,reports):
    signal=month_end(period);graph=month_end(period-1)
    out=dict(permno=permno,signal_period=period,holding_period=period+1,sector=sector,
             graph_date=graph,signal_date=signal)
    identity,status=reference_identity(rows,graph,signal)
    if identity is None:return dict(out,status=status)
    out.update(identity);cik=identity['cik']
    if states.get(cik)!='resolved':
        return dict(out,status=states.get(cik) or 'unqueried_historical_issuer')
    available=[r for r in reports[cik] if r['available_date'] is not None and r['available_date']<=signal]
    economic=sorted({r['period_end'] for r in available if r['period_end'] is not None},reverse=True)
    if not economic:return dict(out,status='no_available_report')
    intended=[r for r in available if r['period_end']==economic[0]]
    if len(intended)!=1:return dict(out,status='ambiguous_latest_report')
    report=intended[0]
    if any(r['period_end'] is None and r['filed']>=report['filed'] for r in available):
        return dict(out,status='newer_unverified_report_period')
    out.update(report_period_end=report['period_end'],filed=report['filed'],
               available_date=report['available_date'],accessions=report['accessions'])
    if (dt.date.fromisoformat(signal)-dt.date.fromisoformat(report['filed'])).days>180:
        return dict(out,status='stale_report')
    if report['status']!='usable':return dict(out,status=report['status'])
    identity,status=reference_identity(rows,min(report['filed'],graph),signal)
    if identity is None:return dict(out,status=status)
    if identity['cik']!=cik:return dict(out,status='reported_issuer_differs_from_security')
    current,prior=Decimal(report['current_eps']),Decimal(report['prior_eps'])
    denominator=abs(current)+abs(prior)
    if denominator<=0:raise ValueError('Audited usable report has undefined growth')
    growth=(current-prior)/denominator
    if (not isinstance(report['growth'],(int,float)) or isinstance(report['growth'],bool)
            or not math.isfinite(report['growth']) or Decimal(report['decimal_growth'])!=growth
            or abs(report['growth']-float(growth))>5e-16):
        raise ValueError('Report numeric growth differs from original EPS evidence')
    return dict(out,status='usable',growth=float(growth),decimal_growth=str(growth),concept=report['concept'])


def compare_stock_row(expected,produced):
    if set(expected)!=set(produced):raise ValueError('Independent stock evidence fields differ')
    for field in expected:
        if field=='growth':
            value=produced[field]
            if (not isinstance(value,(int,float)) or isinstance(value,bool) or not math.isfinite(value)
                    or not math.isfinite(expected[field]) or abs(expected[field]-value)>5e-16):
                raise ValueError('Independent stock growth differs')
        elif field=='decimal_growth':
            if Decimal(expected[field])!=Decimal(produced[field]):raise ValueError('Independent precise growth differs')
        elif expected[field]!=produced[field]:raise ValueError('Independent stock evidence/status differs: '+field)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args();ready=(FEATURES / 'manifest.json').exists()
    if args.dry_run:
        print(json.dumps({'stock_feature_artifact_exists':ready,'historical_stock_audit_run':False,'payoffs_scored':False}));return
    if not ready:raise ValueError('Complete historical stock earnings panel required')
    output=FEATURES / 'independent_stock_feature_audit.json'
    if output.exists():raise ValueError('Preserve independent stock earnings audit')
    frozen=json.loads((FROZEN / 'stock_auditor_implementation_pre_audit_freeze.json').read_text())
    for name,value in frozen['hashes'].items():
        if digest(ROOT / name)!=value:raise ValueError('Independent stock audit implementation/input changed')
    feature_manifest=json.loads((FEATURES / 'manifest.json').read_text())
    if digest(FEATURES / 'stock_features.jsonl.gz')!=feature_manifest['features_sha256']:
        raise ValueError('Stock feature integrity mismatch')
    report_audit=json.loads((REPORTS / 'independent_report_audit.json').read_text())
    if report_audit.get('passed') is not True:raise ValueError('Independent original report audit required')
    for name,value in report_audit['hashes'].items():
        if digest(ROOT / name)!=value:raise ValueError('Audited original report/source dependency changed')
    report_manifest=json.loads((REPORTS / 'manifest.json').read_text())
    if (digest(REPORTS / 'reports.jsonl.gz')!=report_manifest['reports_sha256']
            or digest(REPORTS / 'issuers.jsonl')!=report_manifest['issuers_sha256']):
        raise ValueError('Independently audited report artifacts changed')
    identity_audit=json.loads((IDENTITY / 'independent_audit.json').read_text())
    identity_manifest=json.loads((IDENTITY / 'manifest.json').read_text())
    if (identity_audit.get('passed') is not True or digest(IDENTITY / 'manifest.json')!=identity_audit['manifest_sha256']
            or digest(IDENTITY / 'historical_cik_intervals.csv.gz')!=identity_manifest['intervals_sha256']):
        raise ValueError('Independent historical identity audit/source changed')
    stock_audit=json.loads((OLD / 'formation_independent_audit.json').read_text())
    stock_freeze=json.loads((OLD / 'formation_freeze.json').read_text())
    if (stock_audit.get('passed') is not True or digest(OLD / 'formation_freeze.json')!=stock_audit['formation_freeze_sha256']
            or digest(OLD / 'panel.duckdb')!=stock_freeze['database_sha256']):
        raise ValueError('Independently audited dated stock eligibility source changed')
    intervals=defaultdict(list)
    with gzip.open(IDENTITY / 'historical_cik_intervals.csv.gz','rt',newline='',encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            if row['link_type'] in ('LC','LU') and row['primary_flag'] in ('P','C'):
                intervals[int(row['permno'])].append((dt.date.fromisoformat(row['start_date']).toordinal(),
                    dt.date.fromisoformat(row['end_date']).toordinal(),row['historical_cik'],row['gvkey']))
    states={};reports=defaultdict(list)
    for line in (REPORTS / 'issuers.jsonl').read_text().splitlines():
        row=json.loads(line)
        if row['cik'] in states:raise ValueError('Duplicate audited issuer source state')
        states[row['cik']]=row['source_status'];reports[row['cik']]=[]
    with gzip.open(REPORTS / 'reports.jsonl.gz','rt',encoding='utf-8') as stream:
        for line in stream:
            row=json.loads(line);reports[row['cik']].append(row)
    actual={}
    with gzip.open(FEATURES / 'stock_features.jsonl.gz','rt',encoding='utf-8') as stream:
        for line in stream:
            row=json.loads(line);key=row['permno'],row['signal_period']
            if key in actual:raise ValueError('Duplicate stock earnings feature key')
            actual[key]=row
    with duckdb.connect(str(OLD / 'panel.duckdb'),read_only=True) as db:
        keys=db.execute('''SELECT permno,period,month_end,sector FROM features
            WHERE period>=24119 AND period<=24310 ORDER BY permno,period''').fetchall()
    if set(actual)!={(p,h) for p,h,_,_ in keys} or len(actual)!=feature_manifest['stock_month_rows']:
        raise ValueError('Independent complete eligible stock/month universe differs')
    statuses=Counter();monthly=defaultdict(Counter);usable=0
    for permno,period,source_date,sector in keys:
        if source_date.isoformat()!=month_end(period):raise ValueError('Stock source calendar label differs')
        expected=reference_stock(permno,period,sector,intervals.get(permno,[]),states,reports)
        produced=actual[permno,period]
        compare_stock_row(expected,produced)
        statuses[expected['status']]+=1;monthly[period][expected['status']]+=1;usable+=expected['status']=='usable'
    if (dict(statuses)!=feature_manifest['status_counts']
            or {str(p):dict(c) for p,c in monthly.items()}!=feature_manifest['monthly_status_counts']):
        raise ValueError('Independent stock exclusion totals differ')
    inputs=[Path(__file__),FEATURES / 'manifest.json',REPORTS / 'independent_report_audit.json',
            IDENTITY / 'independent_audit.json',OLD / 'formation_independent_audit.json',
            FROZEN / 'stock_auditor_implementation_pre_audit_freeze.json']
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,'stock_month_rows_verified':len(keys),
            'usable_stock_months_verified':usable,'status_counts':dict(statuses),'historical_identity_rules':'LC/LU P/C, original historical CIK/GVKEY, inclusive full-span boundary coverage',
            'hashes':{str(p.relative_to(ROOT)):digest(p) for p in inputs},'payoffs_scored':False,
            'scope':'Every independently audited eligible stock/month key, economic report availability, stale/missing-report exclusions, source states, continuous historical issuer identity, original report evidence and EPS growth. No production identity/stock-feature/parser helper import. Graph signals and portfolio accounts require separate audits.'}
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
