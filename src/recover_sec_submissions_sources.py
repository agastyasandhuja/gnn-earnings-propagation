"""One source-only recovery pass after the original metadata job is terminal."""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from sec_filing_history_large import historical_archives, merge_filing_rows

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL=ROOT / 'data/acquired/sec_graph_submissions_20261126'
OUT=ROOT / 'data/acquired/sec_graph_submissions_recovery_20261126'
BASE='https://data.sec.gov/submissions/'
AGENT='gnn-earnings-propagation/1.0 academic research source-quality pilot'
LIMIT=32*1024**2
BUDGET=4*1024**3


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def journal(path,key):
    rows={}
    if not path.exists():return rows
    raw=path.read_bytes()
    if raw and not raw.endswith(b'\n'):raise ValueError('Incomplete terminal/recovery journal')
    for line in raw.splitlines():
        row=json.loads(line);identity=key(row)
        if identity in rows:raise ValueError('Duplicate source/recovery journal record')
        rows[identity]=row
    return rows


def retryable(record):
    if record.get('status')!='source_error':return False
    code=record.get('http_status')
    if code is not None:return 500<=code<=599
    return (record.get('error_type') in ('URLError','TimeoutError')
            or (record.get('error_type')=='ValueError' and record.get('detail')=='Metadata exceeds response bound'))


def source_json(directory,name,record,limit):
    path=directory / 'raw' / name
    if (record['path']!=str(path.relative_to(ROOT)) or path.stat().st_size>limit
            or sha(path)!=record['sha256'] or path.stat().st_size!=record['bytes']):
        raise ValueError('Original/recovery raw source integrity mismatch')
    document=json.loads(path.read_text())
    if not isinstance(document,dict):raise ValueError('Unexpected metadata payload object')
    return document


def select_issuers(sources,issuers,load_root):
    selected=set()
    for name,record in sources.items():
        match=re.fullmatch(r'CIK([0-9]{10})(?:-submissions-[0-9]{1,6})?\.json',name)
        if not match:raise ValueError('Unexpected original metadata source name')
        cik=match[1]
        if cik not in issuers:raise ValueError('Source record missing completed issuer state')
        if issuers[cik]['status']=='unverified_history' and retryable(record):selected.add(cik)
    for cik,record in issuers.items():
        if record.get('reason')!='Excessive or duplicate overlapping archive list':continue
        name='CIK'+cik+'.json';source=sources.get(name)
        if not source or source['status']!='acquired':continue
        try:
            archives=historical_archives(cik,load_root(name,source))
        except (KeyError,TypeError,ValueError):
            continue
        if len(archives)>20:selected.add(cik)
    return sorted(selected)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true');parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    status=json.loads((ORIGINAL / 'acquisition_status.json').read_text())
    attestation_path=ORIGINAL / 'terminal_execution_verification.json'
    ready=status['state'] in ('completed','completed_with_history_exceptions') and attestation_path.exists()
    if args.dry_run:
        print(json.dumps({'original_metadata_state':status['state'],'original_execution_attestation_exists':attestation_path.exists(),
                          'recovery_stage_ready':ready,'network_requests_made':0,'maximum_response_bytes':LIMIT}));return
    if not ready:raise ValueError('Confirm the original metadata execution is terminal before source recovery')
    implementation_path=ORIGINAL / 'metadata_source_recovery_implementation_freeze.json'
    for name,value in json.loads(implementation_path.read_text())['hashes'].items():
        if sha(ROOT / name)!=value:raise ValueError('Pre-recovery implementation context changed')
    attestation=json.loads(attestation_path.read_text())
    if (attestation.get('actual_execution_terminal_verified') is not True or attestation.get('observed_execution_exit_code')!=0
            or attestation['acquisition_status_sha256']!=sha(ORIGINAL / 'acquisition_status.json')
            or attestation['source_journal_sha256']!=sha(ORIGINAL / 'source_journal.jsonl')
            or attestation['issuer_journal_sha256']!=sha(ORIGINAL / 'issuer_journal.jsonl')):
        raise ValueError('Original terminal/source attestation disagrees')
    sources=journal(ORIGINAL / 'source_journal.jsonl',lambda r:r['name'])
    issuers=journal(ORIGINAL / 'issuer_journal.jsonl',lambda r:r['cik'])
    ciks=select_issuers(sources,issuers,lambda name,row:source_json(ORIGINAL,name,row,4*1024**2))
    if len(ciks)>6000 or any(not re.fullmatch(r'[0-9]{10}',c) or int(c)<=0 for c in ciks):
        raise ValueError('Invalid/excessive source recovery plan')
    if OUT.exists() and not args.resume:raise ValueError('Preserve first recovery; confirm its handle terminal before explicit resume')
    if not OUT.exists() and args.resume:raise ValueError('No source recovery to resume')
    OUT.mkdir(exist_ok=True);raw_dir=OUT / 'raw';raw_dir.mkdir(exist_ok=True)
    freeze_path=OUT / 'recovery_freeze.json'
    context=[Path(__file__),ROOT / 'src/sec_filing_history_large.py',ROOT / 'docs/protocol-sec-metadata-source-recovery.md',
             ORIGINAL / 'acquisition_freeze.json',ORIGINAL / 'source_journal.jsonl',ORIGINAL / 'issuer_journal.jsonl',
             attestation_path,implementation_path,ROOT / 'data/acquired/sec_earnings_industry_controls_20261126/combined_issuer_ciks.txt']
    if freeze_path.exists():
        frozen=json.loads(freeze_path.read_text())
        if frozen['selected_ciks']!=ciks:raise ValueError('Recovery source selection changed')
        for name,value in frozen['hashes'].items():
            if sha(ROOT / name)!=value:raise ValueError('Frozen recovery implementation/input changed')
    else:
        frozen={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'selected_ciks':ciks,'new_payoffs_scored':False,
                'maximum_response_bytes':LIMIT,'maximum_overlapping_archives_per_issuer':200,'maximum_requests_per_second':2,
                'hashes':{str(p.relative_to(ROOT)):sha(p) for p in context}}
        freeze_path.write_text(json.dumps(frozen,indent=2)+'\n')
    known=journal(OUT / 'source_journal.jsonl',lambda r:r['name'])
    done=journal(OUT / 'issuer_journal.jsonl',lambda r:r['cik'])
    for name,record in known.items():
        if record['status']=='acquired':source_json(OUT,name,record,LIMIT)
    stored=sum(p.stat().st_size for p in raw_dir.iterdir() if p.is_file())
    state='running';stop=None;requests=0;last=0.;consecutive=0

    def save():
        (OUT / 'acquisition_status.json').write_text(json.dumps(dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
            pid=os.getpid(),state=state,issuers_scheduled=len(ciks),issuers_completed=len(done),
            source_files_attempted=len(known),requests_this_run=requests,stored_bytes=stored,
            issuer_history_exceptions=sum(r['status']!='complete' for r in done.values()),stop_detail=stop,
            strategy_payoffs_scored=False),indent=2)+'\n')

    with (OUT / 'source_journal.jsonl').open('a') as source_log,(OUT / 'issuer_journal.jsonl').open('a') as issuer_log:
        def get(name):
            nonlocal state,stop,requests,last,consecutive,stored
            if name in known:
                record=known[name]
                return source_json(OUT,name,record,LIMIT) if record['status']=='acquired' else None
            match=re.fullmatch(r'CIK([0-9]{10})(?:-submissions-[0-9]{1,6})?\.json',name)
            if not match or match[1] not in ciks:raise ValueError('Unplanned recovery source identity')
            record=dict(name=name,url=BASE+name,at_utc=dt.datetime.now(dt.timezone.utc).isoformat())
            original=sources.get(name);path=raw_dir / name;document=None
            try:
                if stored>=BUDGET or shutil.disk_usage(OUT).free<1024**3+LIMIT:
                    state='stopped_storage_bound';stop='Recovery storage/free-space bound';return None
                if path.exists():
                    if path.stat().st_size>LIMIT:raise ValueError('Existing recovery file exceeds bound')
                    raw=path.read_bytes();record['provenance']='validated_existing_recovery_response'
                elif original and original['status']=='acquired':
                    source_json(ORIGINAL,name,original,4*1024**2)
                    raw=(ORIGINAL / 'raw' / name).read_bytes();record['provenance']='byte_verified_original_response'
                    record['original_source_sha256']=original['sha256']
                elif original and not retryable(original):
                    if original.get('http_status') in (403,429):
                        state='stopped_access_denial';stop='Prior access denial is not retried';return None
                    record.update(status=original['status'],provenance='retained_original_unretryable_source_state')
                    for key in ('http_status','error_type','detail'):
                        if key in original:record[key]=original[key]
                    source_log.write(json.dumps(record,sort_keys=True)+'\n');source_log.flush();os.fsync(source_log.fileno())
                    known[name]=record;return None
                else:
                    time.sleep(max(0,last+.5-time.monotonic()));last=time.monotonic();requests+=1
                    with urlopen(Request(BASE+name,headers={'User-Agent':AGENT,'Accept':'application/json'}),timeout=30) as response:
                        parsed=urlparse(response.url)
                        if parsed.scheme!='https' or parsed.hostname!='data.sec.gov':raise ValueError('Unexpected source destination')
                        if 'json' not in response.headers.get('Content-Type',''):raise ValueError('Unexpected metadata media type')
                        raw=response.read(LIMIT+1)
                    record['provenance']='official_SEC_source_only_recovery'
                if len(raw)>LIMIT:raise ValueError('Recovery metadata exceeds 32 MiB bound')
                document=json.loads(raw)
                if not isinstance(document,dict):raise ValueError('Invalid metadata response object')
                if not path.exists():
                    if stored+len(raw)>BUDGET:
                        state='stopped_storage_bound';stop='Recovery storage-byte bound';return None
                    with path.open('xb') as stream:stream.write(raw)
                    stored+=len(raw)
                record.update(status='acquired',path=str(path.relative_to(ROOT)),bytes=len(raw),sha256=sha(path));consecutive=0
            except HTTPError as error:
                record.update(status='source_absent' if error.code==404 else 'source_error',http_status=error.code)
                if error.code in (403,429):state='stopped_access_denial';stop='HTTP '+str(error.code)+'; no workaround'
                consecutive=0 if error.code==404 else consecutive+1
            except (ValueError,URLError,TimeoutError) as error:
                record.update(status='source_error',error_type=type(error).__name__,detail=str(error));consecutive+=1
            if consecutive>=10:state='stopped_repeated_source_errors';stop='Ten consecutive source failures'
            source_log.write(json.dumps(record,sort_keys=True)+'\n');source_log.flush();os.fsync(source_log.fileno());known[name]=record
            return document if record['status']=='acquired' else None

        save();print(json.dumps({'selected_issuers':len(ciks),'state':state}),flush=True)
        try:
            for cik in ciks:
                if cik in done:continue
                record=dict(cik=cik,at_utc=dt.datetime.now(dt.timezone.utc).isoformat());root_name='CIK'+cik+'.json'
                document=get(root_name)
                if state!='running':break
                if document is None:record.update(status='unverified_history',reason='missing_or_failed_recovery_root')
                else:
                    try:
                        archives=historical_archives(cik,document);recent=document['filings']['recent'];complete=True
                        for archive in archives:
                            if get(archive['name']) is None:complete=False
                            if state!='running':break
                        if state!='running':break
                        if not complete:record.update(status='unverified_history',reason='missing_or_failed_recovery_archive')
                        else:
                            def blocks():
                                yield recent
                                for archive in archives:yield get(archive['name'])
                            filings=merge_filing_rows(blocks());target=OUT / f'CIK{cik}_filings.json'
                            content=dict(cik=cik,filings=filings,root_source=root_name,required_archives=archives)
                            if target.exists():
                                if json.loads(target.read_text())!=content:raise ValueError('Existing recovery extraction differs')
                            else:target.write_text(json.dumps(content,indent=2)+'\n')
                            record.update(status='complete',path=str(target.relative_to(ROOT)),sha256=sha(target),
                                original_10q_rows=sum(r['form']=='10-Q' for r in filings),amendment_rows=sum(r['form']=='10-Q/A' for r in filings))
                    except (KeyError,TypeError,ValueError) as error:record.update(status='unverified_history',reason=str(error))
                issuer_log.write(json.dumps(record,sort_keys=True)+'\n');issuer_log.flush();os.fsync(issuer_log.fileno());done[cik]=record
                save()
            if state=='running':state='completed_with_history_exceptions' if any(r['status']!='complete' for r in done.values()) else 'completed'
        except KeyboardInterrupt:
            state='interrupted';stop='Confirm terminal execution before explicit resume'
        finally:
            save();print(json.dumps({'state':state,'issuers':len(done),'total':len(ciks),'requests':requests,'stop':stop}),flush=True)


if __name__=='__main__':main()
