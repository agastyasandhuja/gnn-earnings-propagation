"""Read-only independent QA of a stable completed-issuer metadata prefix."""
import datetime as dt
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from audit_sec_reported_earnings_v2 import HISTORY, ROOT, digest, payload, rebuild_filings


def prefix(path,key):
    raw=path.read_bytes();complete=raw[:raw.rfind(b'\n')+1];rows={}
    for line in complete.splitlines():
        row=json.loads(line);identity=key(row)
        if identity in rows:raise ValueError('Duplicate source prefix key')
        rows[identity]=row
    return rows,hashlib.sha256(complete).hexdigest(),len(complete)


def main():
    frozen=json.loads((HISTORY / 'acquisition_freeze.json').read_text())
    for name,value in frozen['hashes'].items():
        if digest(ROOT / name)!=value:raise ValueError('Active acquisition implementation/input changed')
    ciks=set((ROOT / 'data/acquired/sec_earnings_industry_controls_20261126/combined_issuer_ciks.txt').read_text().splitlines())
    # The source writer commits source rows before committing each issuer. Read
    # the issuer prefix first, then a source prefix containing its dependencies.
    issuers,issuer_sha,issuer_bytes=prefix(HISTORY / 'issuer_journal.jsonl',lambda r:r['cik'])
    sources,source_sha,source_bytes=prefix(HISTORY / 'source_journal.jsonl',lambda r:r['name'])
    output=HISTORY / f'metadata_prefix_audit_{len(issuers):06}_{len(sources):06}.json'
    if output.exists():raise ValueError('Preserve audit of this exact source prefix')
    metadata={};source_states=Counter();exceptions=[];raw_bytes=0
    for name,row in sources.items():
        match=re.fullmatch(r'CIK([0-9]{10})(?:-submissions-[0-9]{1,6})?\.json',name)
        if not match or match[1] not in ciks or row['url']!='https://data.sec.gov/submissions/'+name:
            raise ValueError('Unexpected source prefix issuer/URL')
        source_states[row['status']]+=1
        if row['status']=='acquired':
            metadata[name]=payload(HISTORY / 'raw' / name,row,4*1024**2);raw_bytes+=row['bytes']
        elif row['status'] in ('source_absent','source_error'):
            if row['status']=='source_absent' and row.get('http_status')!=404:raise ValueError('Unproved source absence')
            metadata[name]=None
            exceptions.append({k:row[k] for k in ('name','status','http_status','error_type','detail') if k in row})
        else:raise ValueError('Unresolved metadata source state')
    issuer_states=Counter();needed=set();originals=amendments=0
    for cik,row in issuers.items():
        if cik not in ciks:raise ValueError('Unplanned completed issuer')
        filings=rebuild_filings(cik,metadata,needed);issuer_states[row['status']]+=1
        if filings is None:
            if row['status']!='unverified_history':raise ValueError('Unsupported source falsely marked complete')
        else:
            if row['status']!='complete':raise ValueError('Independent source history completion disagrees')
            extracted=payload(HISTORY / f'CIK{cik}_filings.json',row,8*1024**2)
            if extracted['cik']!=cik or extracted['filings']!=filings:raise ValueError('Extracted filing arrays differ from originals')
            q=sum(r['form']=='10-Q' for r in filings);a=sum(r['form']=='10-Q/A' for r in filings)
            if row['original_10q_rows']!=q or row['amendment_rows']!=a:raise ValueError('Independent filing count differs')
            originals+=q;amendments+=a
    if not needed<=set(sources):raise ValueError('Committed issuer dependency absent from source prefix')
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,'partial_source_audit_only':True,
        'completed_issuer_records_verified':len(issuers),'issuer_source_states':dict(issuer_states),
        'source_records_verified':len(sources),'source_states':dict(source_states),'raw_payload_bytes_verified':raw_bytes,
        'original_10q_rows_verified':originals,'amendment_rows_verified':amendments,'explicit_source_exceptions':exceptions,
        'issuer_journal_prefix_sha256':issuer_sha,'issuer_journal_prefix_bytes':issuer_bytes,
        'source_journal_prefix_sha256':source_sha,'source_journal_prefix_bytes':source_bytes,
        'audit_implementation_sha256':digest(Path(__file__)),'independent_metadata_reconstruction_sha256':digest(ROOT / 'src/audit_sec_reported_earnings_v2.py'),
        'new_strategy_payoffs_scored':False,'scope':'Stable committed issuer prefix and later complete-line source prefix, exact raw hashes/URLs, independent required archives, full intended filing arrays, explicit unsupported histories and original/amendment counts. No broad earnings feature or performance evaluation.'}
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
