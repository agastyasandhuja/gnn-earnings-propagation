"""Local complete-universe metadata snapshot after both source jobs exit."""
import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
from collections import Counter
from pathlib import Path

from sec_filing_history_large import historical_archives, merge_filing_rows

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL=ROOT / 'data/acquired/sec_graph_submissions_20261126'
RECOVERY=ROOT / 'data/acquired/sec_graph_submissions_recovery_20261126'
OUT=ROOT / 'data/acquired/sec_graph_submissions_resolved_20261126'
UNIVERSE=ROOT / 'data/acquired/sec_earnings_industry_controls_20261126/combined_issuer_ciks.txt'
LIMIT=32*1024**2


class SourceIntegrityError(RuntimeError):
    pass


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def rows(path,key):
    raw=path.read_bytes();result={}
    if raw and not raw.endswith(b'\n'):raise SourceIntegrityError('Incomplete source journal')
    for line in raw.splitlines():
        record=json.loads(line);identity=key(record)
        if identity in result:raise SourceIntegrityError('Duplicate source key')
        result[identity]=record
    return result


def source_cik(name):
    match=re.fullmatch(r'CIK([0-9]{10})(?:-submissions-[0-9]{1,6})?\.json',name)
    if not match:raise SourceIntegrityError('Unexpected metadata filename')
    return match[1]


def overlay_by_cik(original,recovered,selected,source_records):
    identify=source_cik if source_records else lambda value:value
    result={key:('original',value) for key,value in original.items() if identify(key) not in selected}
    for key,value in recovered.items():
        if identify(key) not in selected:raise SourceIntegrityError('Recovery includes an unselected issuer')
        if key in result:raise SourceIntegrityError('Overlapping canonical source key')
        result[key]=('recovery',value)
    return result


def filing_snapshot(cik,sources,load,needed):
    name='CIK'+cik+'.json';needed.add(name)
    root=load(name)
    if root is None:return None
    try:
        archives=historical_archives(cik,root);recent=root['filings']['recent']
        needed.update(item['name'] for item in archives)
        if any(sources.get(item['name'],{}).get('status')!='acquired' for item in archives):return None
        def blocks():
            yield recent
            for item in archives:yield load(item['name'])
        return merge_filing_rows(blocks())
    except (KeyError,TypeError,ValueError):
        return None


def terminal(directory):
    if not (directory / 'acquisition_status.json').exists() or not (directory / 'terminal_execution_verification.json').exists():return False
    status=json.loads((directory / 'acquisition_status.json').read_text())
    attestation=json.loads((directory / 'terminal_execution_verification.json').read_text())
    return (status['state'] in ('completed','completed_with_history_exceptions')
            and attestation.get('actual_execution_terminal_verified') is True and attestation.get('observed_execution_exit_code')==0
            and attestation.get('acquisition_status_sha256')==sha(directory / 'acquisition_status.json')
            and attestation.get('source_journal_sha256')==sha(directory / 'source_journal.jsonl')
            and attestation.get('issuer_journal_sha256')==sha(directory / 'issuer_journal.jsonl'))


def copy_verified(source,destination,digest,limit):
    if source.stat().st_size>limit or sha(source)!=digest:raise SourceIntegrityError('Original/recovery payload changed')
    if destination.exists():
        if sha(destination)!=digest:raise SourceIntegrityError('Existing canonical payload differs')
    else:
        with source.open('rb') as incoming,destination.open('xb') as target:shutil.copyfileobj(incoming,target,1024**2)
        if sha(destination)!=digest:raise SourceIntegrityError('Copied canonical payload differs')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args();ready=terminal(ORIGINAL) and terminal(RECOVERY)
    if args.dry_run:
        print(json.dumps({'original_metadata_terminal_attested':terminal(ORIGINAL),'recovery_terminal_attested':terminal(RECOVERY),
                          'merge_ready':ready,'metadata_snapshot_built':False,'network_requests_made':0}));return
    if not ready:raise ValueError('Actual terminal attestations for both metadata source jobs required')
    if OUT.exists():raise ValueError('Preserve existing canonical metadata snapshot')
    implementation=ORIGINAL / 'metadata_merge_implementation_pre_feature_freeze.json'
    for name,value in json.loads(implementation.read_text())['hashes'].items():
        if sha(ROOT / name)!=value:raise SourceIntegrityError('Frozen canonical merge implementation/input changed')
    recovery_freeze=json.loads((RECOVERY / 'recovery_freeze.json').read_text())
    for name,value in recovery_freeze['hashes'].items():
        if sha(ROOT / name)!=value:raise SourceIntegrityError('Frozen recovery context changed')
    ciks=UNIVERSE.read_text().splitlines();selected=set(recovery_freeze['selected_ciks'])
    if ciks!=sorted(set(ciks)) or len(ciks)!=4182 or not selected<=set(ciks):raise SourceIntegrityError('Canonical issuer universe changed')
    original_issuers=rows(ORIGINAL / 'issuer_journal.jsonl',lambda r:r['cik'])
    recovered_issuers=rows(RECOVERY / 'issuer_journal.jsonl',lambda r:r['cik'])
    if set(original_issuers)!=set(ciks) or set(recovered_issuers)!=selected:raise SourceIntegrityError('Incomplete original or selected recovery issuer inventory')
    original_sources=rows(ORIGINAL / 'source_journal.jsonl',lambda r:r['name'])
    recovered_sources=rows(RECOVERY / 'source_journal.jsonl',lambda r:r['name'])
    canonical_sources=overlay_by_cik(original_sources,recovered_sources,selected,True)
    canonical_issuers=overlay_by_cik(original_issuers,recovered_issuers,selected,False)
    if set(canonical_issuers)!=set(ciks):raise SourceIntegrityError('Local merge lost an original issuer')
    OUT.mkdir();raw_dir=OUT / 'raw';raw_dir.mkdir()
    inputs=[Path(__file__),ROOT / 'src/sec_filing_history_large.py',implementation,UNIVERSE,
        ORIGINAL / 'acquisition_freeze.json',ORIGINAL / 'source_journal.jsonl',ORIGINAL / 'issuer_journal.jsonl',
        ORIGINAL / 'terminal_execution_verification.json',RECOVERY / 'recovery_freeze.json',RECOVERY / 'source_journal.jsonl',
        RECOVERY / 'issuer_journal.jsonl',RECOVERY / 'terminal_execution_verification.json']
    (OUT / 'acquisition_freeze.json').write_text(json.dumps(dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        kind='local_completed_source_merge',selected_recovery_ciks=sorted(selected),new_payoffs_scored=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in inputs}),indent=2)+'\n')
    origins={'original':ORIGINAL,'recovery':RECOVERY}
    origin_journal_hashes={origin:sha(directory / 'source_journal.jsonl') for origin,directory in origins.items()}
    source_rows={};source_counts=Counter();bytes_copied=0
    with (OUT / 'source_journal.jsonl').open('x') as target:
        for name,(origin,record) in sorted(canonical_sources.items()):
            if source_cik(name) not in canonical_issuers or record['url']!='https://data.sec.gov/submissions/'+name:
                raise SourceIntegrityError('Unexpected canonical source identity/URL')
            row=dict(record,canonical_origin=origin,origin_source_journal_sha256=origin_journal_hashes[origin])
            if record['status']=='acquired':
                source=origins[origin] / 'raw' / name
                if record['path']!=str(source.relative_to(ROOT)):raise SourceIntegrityError('Unexpected origin raw path')
                copy_verified(source,raw_dir / name,record['sha256'],LIMIT if origin=='recovery' else 4*1024**2)
                row['path']=str((raw_dir / name).relative_to(ROOT));bytes_copied+=record['bytes']
            elif record['status']=='source_absent':
                if record.get('http_status')!=404:raise SourceIntegrityError('Unproved canonical source absence')
            elif record['status']!='source_error':raise SourceIntegrityError('Unresolved canonical source state')
            target.write(json.dumps(row,sort_keys=True)+'\n');source_rows[name]=row;source_counts[row['status']]+=1

    def load(name):
        row=source_rows.get(name)
        if not row or row['status']!='acquired':return None
        path=raw_dir / name
        if path.stat().st_size>LIMIT or sha(path)!=row['sha256']:raise SourceIntegrityError('Canonical source integrity mismatch')
        try:document=json.loads(path.read_text())
        except ValueError as error:raise SourceIntegrityError('Canonical acquired JSON is invalid') from error
        if not isinstance(document,dict):raise SourceIntegrityError('Canonical acquired metadata is not an object')
        return document

    needed=set();history_states=Counter();history_origins=Counter();recovered=0
    with (OUT / 'issuer_journal.jsonl').open('x') as target:
        for cik,(origin,record) in sorted(canonical_issuers.items()):
            filings=filing_snapshot(cik,source_rows,load,needed)
            if ((filings is None)!=(record['status']=='unverified_history')
                    or record['status'] not in ('complete','unverified_history')):
                raise SourceIntegrityError('Canonical issuer completeness differs from raw sources')
            row=dict(record,canonical_origin=origin,original_history_status=original_issuers[cik]['status'])
            if filings is not None:
                source=origins[origin] / f'CIK{cik}_filings.json'
                if record['path']!=str(source.relative_to(ROOT)) or sha(source)!=record['sha256']:
                    raise SourceIntegrityError('Extracted origin history changed')
                extracted=json.loads(source.read_text())
                if extracted['cik']!=cik or extracted['filings']!=filings:raise SourceIntegrityError('Canonical intended filing arrays differ')
                destination=OUT / source.name;copy_verified(source,destination,record['sha256'],8*1024**2)
                row['path']=str(destination.relative_to(ROOT))
                recovered+=origin=='recovery' and original_issuers[cik]['status']!='complete'
            target.write(json.dumps(row,sort_keys=True)+'\n');history_states[row['status']]+=1;history_origins[origin]+=1
    if needed!=set(source_rows):raise SourceIntegrityError('Canonical source inventory differs from intended archive plan')
    state='completed_with_history_exceptions' if history_states['unverified_history'] else 'completed'
    status=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),state=state,issuers_scheduled=len(ciks),
        issuers_completed=len(ciks),source_files_attempted=len(source_rows),issuer_history_exceptions=history_states['unverified_history'],
        strategy_payoffs_scored=False,kind='local_completed_source_merge')
    (OUT / 'acquisition_status.json').write_text(json.dumps(status,indent=2)+'\n')
    manifest=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),original_universe_issuers=len(ciks),
        source_history_origins=dict(history_origins),history_states=dict(history_states),source_states=dict(source_counts),
        histories_recovered_before_feature_scoring=recovered,raw_payload_bytes_copied=bytes_copied,
        all_original_attempt_journals_preserved=True,new_strategy_payoffs_scored=False,
        independent_merged_source_audit_passed=False,maximum_response_bytes=LIMIT,maximum_overlapping_archives=200,
        hashes={name:sha(OUT / name) for name in ('acquisition_freeze.json','source_journal.jsonl','issuer_journal.jsonl','acquisition_status.json')})
    (OUT / 'merge_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest,indent=2))


if __name__=='__main__':main()
