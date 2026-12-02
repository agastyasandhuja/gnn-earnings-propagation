"""Bounded, resumable public SEC concept acquisition for a fixed historical list."""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import time
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/acquired/sec_graph_earnings_20261126'
TAGS = ('EarningsPerShareDiluted', 'EarningsPerShareBasicAndDiluted')
BASE = 'https://data.sec.gov/api/xbrl/companyconcept/'
AGENT = 'gnn-earnings-propagation/1.0 academic research source-quality pilot'
LIMIT = 2 * 1024**2


def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def checked_document(raw, cik, tag):
    if len(raw)>LIMIT: raise ValueError('Source exceeds 2 MiB bound')
    doc = json.loads(raw)
    if int(doc.get('cik',-1)) != int(cik) or doc.get('taxonomy') != 'us-gaap' or doc.get('tag') != tag:
        raise ValueError('Source identity or concept mismatch')
    if not isinstance(doc.get('units'),dict): raise ValueError('Missing concept units')
    return {unit:len(facts) for unit,facts in doc['units'].items() if isinstance(facts,list)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume',action='store_true');parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    ciks=(OUT/'historical_graph_ciks.txt').read_text().splitlines()
    if ciks!=sorted(set(ciks)) or not 0<len(ciks)<=6000 or not all(re.fullmatch(r'[0-9]{10}',c) and int(c)>0 for c in ciks):
        raise ValueError('Invalid or oversized fixed historical universe')
    protocol=json.loads((OUT/'protocol_freeze.json').read_text())
    for name,digest in protocol['hashes'].items():
        if sha(ROOT/name)!=digest: raise ValueError('Frozen acquisition context changed: '+name)
    if args.dry_run:
        print(json.dumps({'ciks':len(ciks),'scheduled_concept_requests':len(ciks)*2,'maximum_requests_per_second':2,'network_requests_made':0}));return
    freeze_path=OUT/'acquisition_freeze.json';journal_path=OUT/'acquisition_journal.jsonl'
    status_path=OUT/'acquisition_status.json';source_dir=OUT/'concepts';source_dir.mkdir(exist_ok=True)
    if freeze_path.exists():
        if not args.resume: raise ValueError('Existing acquisition: inspect its live handle before resuming')
        frozen=json.loads(freeze_path.read_text())
        assert frozen['implementation_sha256']==sha(Path(__file__))
        assert frozen['protocol_freeze_sha256']==sha(OUT/'protocol_freeze.json')
    else:
        if args.resume: raise ValueError('No acquisition to resume')
        frozen={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'implementation_sha256':sha(Path(__file__)),
          'protocol_freeze_sha256':sha(OUT/'protocol_freeze.json'),'cik_list_sha256':sha(OUT/'historical_graph_ciks.txt'),
          'cik_count':len(ciks),'request_count':len(ciks)*2,'maximum_requests_per_second':2,'strategy_payoffs_scored':False}
        freeze_path.write_text(json.dumps(frozen,indent=2)+'\n')
    assert sha(OUT/'historical_graph_ciks.txt')==frozen['cik_list_sha256']
    completed={};counts=Counter()
    if journal_path.exists():
        for line in journal_path.read_text().splitlines():
            r=json.loads(line);key=r['cik'],r['tag'];assert key not in completed
            if r.get('path'):
                path=ROOT/r['path'];assert sha(path)==r['sha256']
            completed[key]=r;counts[r['status']]+=1
    pilot_dir=ROOT/'data/acquired/sec_eps_vintage_preflight_20261126_network_retry'
    pilot=json.loads((pilot_dir/'preflight_results.json').read_text());cache={}
    for ticker,r in pilot['issuers'].items():
        if ticker not in ('PG','KO','WMT','KHC') or r['status']!='acquired':continue
        path=pilot_dir/(ticker+'_EarningsPerShareDiluted.json')
        assert sha(path)==r['sha256'];cache[str(r['cik']).zfill(10)]=path
    last_start=0.;consecutive_errors=0;state='running';stopped_detail=None;attempted=len(completed)
    def save_status():
        status_path.write_text(json.dumps({'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'pid':os.getpid(),
          'state':state,'completed_job_records':len(completed),'scheduled_jobs':len(ciks)*2,'counts':dict(counts),
          'stop_detail':stopped_detail,'strategy_payoffs_scored':False,
          'note':'State files are not proof of liveness; inspect the execution session/process before resuming.'},indent=2)+'\n')
    save_status()
    try:
        with journal_path.open('a',encoding='utf-8') as journal:
            for cik in ciks:
                for tag in TAGS:
                    if (cik,tag) in completed:continue
                    url=BASE+f'CIK{cik}/us-gaap/{tag}.json';path=source_dir/f'CIK{cik}_{tag}.json'
                    r={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'cik':cik,'tag':tag,'url':url}
                    try:
                        cached=cache.get(cik) if tag==TAGS[0] else None
                        if path.exists():
                            raw=path.read_bytes();r['provenance']='validated_existing_file_after_interrupted_write'
                        elif cached:
                            raw=cached.read_bytes();checked_document(raw,cik,tag)
                            with path.open('xb') as dest:dest.write(raw)
                            r['provenance']='byte_verified_fixed_pilot_cache';r['cache_path']=str(cached.relative_to(ROOT))
                        else:
                            time.sleep(max(0,last_start+.5-time.monotonic()));last_start=time.monotonic()
                            request=Request(url,headers={'User-Agent':AGENT,'Accept':'application/json'})
                            with urlopen(request,timeout=30) as response:
                                parsed=urlparse(response.url)
                                if parsed.scheme!='https' or parsed.hostname!='data.sec.gov':raise ValueError('Unexpected source destination')
                                if 'json' not in response.headers.get('Content-Type',''):raise ValueError('Unexpected source media type')
                                raw=response.read(LIMIT+1)
                            checked_document(raw,cik,tag)
                            with path.open('xb') as dest:dest.write(raw)
                            r['provenance']='official_SEC_concept_API'
                        units=checked_document(raw,cik,tag)
                        r.update(status='acquired',path=str(path.relative_to(ROOT)),bytes=len(raw),sha256=sha(path),unit_fact_counts=units)
                        consecutive_errors=0
                    except HTTPError as error:
                        if error.code==404:r.update(status='concept_absent',http_status=404);consecutive_errors=0
                        elif error.code in (403,429):
                            r.update(status='access_denied_or_rate_limited',http_status=error.code)
                            state='stopped_access_denial';stopped_detail=f'HTTP {error.code}; no identity, endpoint or rate workaround'
                        else:r.update(status='source_error',http_status=error.code);consecutive_errors+=1
                    except (URLError,TimeoutError,ValueError) as error:
                        r.update(status='source_error',error_type=type(error).__name__,detail=str(error));consecutive_errors+=1
                    journal.write(json.dumps(r,sort_keys=True,allow_nan=False)+'\n');journal.flush();os.fsync(journal.fileno())
                    completed[cik,tag]=r;counts[r['status']]+=1;attempted+=1
                    if consecutive_errors>=10:state='stopped_repeated_source_errors';stopped_detail='Ten consecutive source/network failures'
                    if attempted%50==0 or state!='running':
                        save_status();print(json.dumps({'state':state,'completed':len(completed),'total':len(ciks)*2,'counts':dict(counts)}),flush=True)
                    if state!='running':break
                if state!='running':break
            if state=='running':state='completed_with_source_errors' if counts['source_error'] else 'completed'
    except KeyboardInterrupt:
        state='interrupted';stopped_detail='Interrupted; verify execution is terminal before an explicit resume'
    finally:
        save_status();print(json.dumps({'state':state,'completed':len(completed),'total':len(ciks)*2,'counts':dict(counts),'stop_detail':stopped_detail}),flush=True)


if __name__=='__main__':main()
