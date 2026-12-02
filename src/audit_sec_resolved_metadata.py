"""Independent full-source audit of the canonical metadata snapshot only."""
import argparse
import datetime as dt
import json
import re
from collections import Counter

from audit_sec_reported_earnings_v3 import ROOT, HISTORY, MetadataSources, digest, payload, records, rebuild_filings

ORIGINAL=ROOT / 'data/acquired/sec_graph_submissions_20261126'
RECOVERY=ROOT / 'data/acquired/sec_graph_submissions_recovery_20261126'


def expected_selection(sources,issuers,load_root):
    selected=set()
    for name,row in sources.items():
        cik=name[3:13]
        if row['status']!='source_error' or issuers[cik]['status']!='unverified_history':continue
        code=row.get('http_status')
        allowed=(500<=code<=599) if code is not None else (
            row.get('error_type') in ('URLError','TimeoutError') or
            (row.get('error_type')=='ValueError' and row.get('detail')=='Metadata exceeds response bound'))
        if allowed:selected.add(cik)
    for cik,row in issuers.items():
        if row.get('reason')!='Excessive or duplicate overlapping archive list':continue
        name='CIK'+cik+'.json';record=sources.get(name)
        if not record or record['status']!='acquired':continue
        try:
            document=load_root(name,record)
            if int(document['cik'])!=int(cik):continue
            catalog=document['filings'].get('files',[])
            if not isinstance(catalog,list):continue
            relevant=[];valid=True
            for item in catalog:
                if not re.fullmatch('CIK'+re.escape(cik)+r'-submissions-[0-9]{1,6}\.json',item['name']):valid=False;break
                begin=dt.date.fromisoformat(item['filingFrom']);end=dt.date.fromisoformat(item['filingTo'])
                if begin>end:valid=False;break
                if begin<=dt.date(2025,12,31) and end>=dt.date(2009,1,1):relevant.append(item['name'])
            if valid and 20<len(relevant)<=200 and len(set(relevant))==len(relevant):selected.add(cik)
        except (KeyError,TypeError,ValueError):continue
    return selected


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args();ready=(HISTORY / 'merge_manifest.json').exists()
    if args.dry_run:
        print(json.dumps({'canonical_metadata_snapshot_exists':ready,'independent_full_metadata_audit_run':False,'payoffs_scored':False}));return
    if not ready:raise ValueError('Completed canonical metadata snapshot required')
    output=HISTORY / 'independent_metadata_audit.json'
    if output.exists():raise ValueError('Preserve independent canonical metadata audit')
    implementation=ORIGINAL / 'metadata_merge_implementation_pre_feature_freeze.json'
    for name,value in json.loads(implementation.read_text())['hashes'].items():
        if digest(ROOT / name)!=value:raise ValueError('Canonical metadata audit implementation/input changed')
    merged=json.loads((HISTORY / 'merge_manifest.json').read_text())
    for name,value in merged['hashes'].items():
        if digest(HISTORY / name)!=value:raise ValueError('Canonical metadata inventory changed')
    for name,value in json.loads((HISTORY / 'acquisition_freeze.json').read_text())['hashes'].items():
        if digest(ROOT / name)!=value:raise ValueError('Original/recovery merged provenance changed')
    for directory in (ORIGINAL,RECOVERY):
        status=json.loads((directory / 'acquisition_status.json').read_text())
        attestation=json.loads((directory / 'terminal_execution_verification.json').read_text())
        if (status['state'] not in ('completed','completed_with_history_exceptions')
                or attestation.get('actual_execution_terminal_verified') is not True
                or attestation.get('observed_execution_exit_code')!=0):raise ValueError('Unattested source execution')
        for filename,key in (('acquisition_status.json','acquisition_status_sha256'),('source_journal.jsonl','source_journal_sha256'),('issuer_journal.jsonl','issuer_journal_sha256')):
            if digest(directory / filename)!=attestation.get(key):raise ValueError('Terminal/source inventory attestation differs')
    original_sources=records(ORIGINAL / 'source_journal.jsonl',lambda r:r['name'])
    original_issuers=records(ORIGINAL / 'issuer_journal.jsonl',lambda r:r['cik'])
    recovery_sources=records(RECOVERY / 'source_journal.jsonl',lambda r:r['name'])
    recovery_issuers=records(RECOVERY / 'issuer_journal.jsonl',lambda r:r['cik'])
    recovery_freeze=json.loads((RECOVERY / 'recovery_freeze.json').read_text())
    selected=expected_selection(original_sources,original_issuers,
        lambda name,row:payload(ORIGINAL / 'raw' / name,row,4*1024**2))
    if selected!=set(recovery_freeze['selected_ciks']) or selected!=set(recovery_issuers):
        raise ValueError('Independent source-only recovery eligibility differs')
    ciks=set((ROOT / 'data/acquired/sec_earnings_industry_controls_20261126/combined_issuer_ciks.txt').read_text().splitlines())
    issuers=records(HISTORY / 'issuer_journal.jsonl',lambda r:r['cik'])
    source_rows=records(HISTORY / 'source_journal.jsonl',lambda r:r['name'])
    if len(ciks)!=4182 or set(issuers)!=ciks or set(original_issuers)!=ciks:raise ValueError('Canonical original universe differs')
    origins={'original':(ORIGINAL,original_sources,original_issuers),'recovery':(RECOVERY,recovery_sources,recovery_issuers)}
    expected_names={name for name in original_sources if name[3:13] not in selected}|set(recovery_sources)
    if set(source_rows)!=expected_names or any(name[3:13] not in selected for name in recovery_sources):
        raise ValueError('Independent canonical source overlay differs')
    origin_hashes={key:digest(values[0] / 'source_journal.jsonl') for key,values in origins.items()}
    source_states=Counter();raw_bytes=0
    for name,row in source_rows.items():
        match=re.fullmatch(r'CIK([0-9]{10})(?:-submissions-[0-9]{1,6})?\.json',name)
        if not match or match[1] not in ciks or row['url']!='https://data.sec.gov/submissions/'+name:
            raise ValueError('Canonical raw issuer/URL differs')
        origin='recovery' if match[1] in selected else 'original';directory,source,_=origins[origin];prior=source[name]
        if row['canonical_origin']!=origin or row['origin_source_journal_sha256']!=origin_hashes[origin]:
            raise ValueError('Canonical response provenance differs')
        for field,value in prior.items():
            expected=str((HISTORY / 'raw' / name).relative_to(ROOT)) if field=='path' else value
            if row.get(field)!=expected:raise ValueError('Canonical response differs from selected original/recovery attempt')
        if row.get('provenance')=='byte_verified_original_response':
            cached=original_sources.get(name,{})
            if (cached.get('status')!='acquired' or row.get('original_source_sha256')!=cached.get('sha256')
                    or row.get('sha256')!=cached.get('sha256')):raise ValueError('Recovered cache differs from original response')
        source_states[row['status']]+=1
        if row['status']=='acquired':
            document=payload(HISTORY / 'raw' / name,row,32*1024**2)
            if not isinstance(document,dict):raise ValueError('Canonical acquired JSON is not an object')
            raw_bytes+=row['bytes'];del document
        elif row['status']=='source_absent':
            if row.get('http_status')!=404:raise ValueError('Canonical absence lacks explicit 404')
        elif row['status']!='source_error':raise ValueError('Unresolved canonical source state')
    metadata=MetadataSources(source_rows);needed=set();states=Counter();origin_counts=Counter();reports=amendments=recovered=0
    for cik,row in issuers.items():
        origin='recovery' if cik in selected else 'original';prior=origins[origin][2][cik]
        if row['canonical_origin']!=origin or row['original_history_status']!=original_issuers[cik]['status']:
            raise ValueError('Canonical history provenance differs')
        for field,value in prior.items():
            expected=str((HISTORY / f'CIK{cik}_filings.json').relative_to(ROOT)) if field=='path' else value
            if row.get(field)!=expected:raise ValueError('Canonical history differs from selected source attempt')
        filings=rebuild_filings(cik,metadata,needed)
        if ((filings is None)!=(row['status']=='unverified_history') or row['status'] not in ('complete','unverified_history')):
            raise ValueError('Independent canonical history completeness differs')
        states[row['status']]+=1;origin_counts[origin]+=1
        if filings is not None:
            extracted=payload(HISTORY / f'CIK{cik}_filings.json',row,8*1024**2)
            if extracted['cik']!=cik or extracted['filings']!=filings:raise ValueError('Canonical filing arrays differ from raw original sources')
            q=sum(r['form']=='10-Q' for r in filings);a=sum(r['form']=='10-Q/A' for r in filings)
            if row['original_10q_rows']!=q or row['amendment_rows']!=a:raise ValueError('Canonical filing counts differ')
            reports+=q;amendments+=a;recovered+=origin=='recovery'
    if (needed!=set(source_rows) or dict(states)!=merged['history_states'] or dict(origin_counts)!=merged['source_history_origins']
            or dict(source_states)!=merged['source_states'] or recovered!=merged['histories_recovered_before_feature_scoring']):
        raise ValueError('Independent canonical complete source totals differ')
    inputs=[ROOT / 'src/audit_sec_resolved_metadata.py',ROOT / 'src/audit_sec_reported_earnings_v3.py',implementation,
        HISTORY / 'merge_manifest.json',ORIGINAL / 'terminal_execution_verification.json',RECOVERY / 'terminal_execution_verification.json']
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,original_universe_issuers_verified=len(ciks),
        source_selected_recovery_issuers_verified=len(selected),source_payload_bytes_verified=raw_bytes,
        source_states=dict(source_states),history_states=dict(states),original_10q_rows_verified=reports,amendment_rows_verified=amendments,
        canonical_raw_overlay_and_attempt_provenance_verified=True,payoffs_scored=False,
        hashes={str(p.relative_to(ROOT)):digest(p) for p in inputs},
        scope='Independent source-only eligibility, complete original universe, selected original/recovery response overlay, every raw source hash/URL, intended archive/filing arrays and explicit remaining unknown histories. No production merge/recovery/extraction helper import or earnings-value/performance evaluation.')
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
