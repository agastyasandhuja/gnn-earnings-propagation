"""Hash-verified source-only inventory of original Item 2.02 filing candidates."""
import datetime as dt
import gzip
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data/acquired/sec_graph_submissions_resolved_20261126'
CONTROL=ROOT/'data/acquired/earnings_release_source_feasibility_20261127'
OUT=ROOT/'output/earnings_release_source_inventory_v1'
FIELDS=('accessionNumber','filingDate','reportDate','acceptanceDateTime','items','primaryDocument')


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def has_earnings_item(value):
    if value is None or value=='':return False
    if not isinstance(value,str):raise ValueError('Unexpected item metadata type')
    return '2.02' in [part.strip() for part in value.split(',')]


def acceptance_state(value):
    if not value:return 'missing'
    if not isinstance(value,str):return 'invalid_or_naive'
    try: stamp=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError:return 'invalid_or_naive'
    return 'offset_aware' if stamp.tzinfo is not None else 'invalid_or_naive'


def extract(block,cik):
    forms=block.get('form')
    if not isinstance(forms,list):raise ValueError('Missing forms array')
    for field in FIELDS:
        if field in block and (not isinstance(block[field],list) or len(block[field])!=len(forms)):raise ValueError('Misaligned metadata arrays')
    counts=Counter();rows=[]
    for index,form in enumerate(forms):
        if form not in ('8-K','8-K/A'):continue
        filed=block.get('filingDate',[])[index]
        day=dt.date.fromisoformat(filed)
        if not '2009-01-01'<=day.isoformat()<='2025-12-31':continue
        counts['original_8k_source_rows' if form=='8-K' else 'amended_8k_source_rows']+=1
        items=block.get('items',[None]*len(forms))[index]
        if items is None or items=='':counts['original_8k_missing_item_source_rows' if form=='8-K' else 'amended_8k_missing_item_source_rows']+=1
        if form!='8-K' or not has_earnings_item(items):continue
        row={field:block.get(field,[None]*len(forms))[index] for field in FIELDS}
        if not re.fullmatch(r'\d{10}-\d{2}-\d{6}',str(row['accessionNumber'])):raise ValueError('Invalid candidate accession')
        row['cik']=cik;row['form']=form;row['acceptance_state']=acceptance_state(row['acceptanceDateTime'])
        document=row['primaryDocument']
        row['primary_document_url']=('https://www.sec.gov/Archives/edgar/data/'+str(int(cik))+'/'+row['accessionNumber'].replace('-','')+'/'+document
            if isinstance(document,str) and re.fullmatch(r'[A-Za-z0-9_\-./]+',document) and '..' not in document and not document.startswith('/') else None)
        row['verified_earnings_release_date']=None;row['verified_earnings_release_timestamp']=None
        rows.append(row)
    return rows,counts


def main():
    freeze=json.loads((CONTROL/'implementation_pre_inventory_freeze.json').read_text())
    for name,expected in freeze['hashes'].items():
        if sha(ROOT/name)!=expected:raise ValueError('Changed frozen context')
    if not json.loads((SOURCE/'independent_metadata_audit.json').read_text())['passed']:raise ValueError('Original source audit required')
    records=[json.loads(line) for line in (SOURCE/'source_journal.jsonl').read_text().splitlines()]
    candidates={};origins={};counts=Counter();rawbytes=0
    for source in records:
        if source['status']!='acquired':raise ValueError('Incomplete canonical source')
        path=ROOT/source['path']
        if not path.is_relative_to(SOURCE/'raw') or sha(path)!=source['sha256']:raise ValueError('Raw source integrity')
        rawbytes+=path.stat().st_size;document=json.loads(path.read_text());cik=source['name'][3:13]
        if not re.fullmatch(r'\d{10}',cik):raise ValueError('Issuer source name')
        block=document.get('filings',{}).get('recent',document)
        rows,sourcecounts=extract(block,cik);counts.update(sourcecounts)
        for row in rows:
            key=cik,row['accessionNumber']
            if key in candidates and row!=candidates[key]:raise ValueError('Conflicting duplicate filing metadata')
            candidates[key]=row;origins.setdefault(key,[]).append(dict(path=source['path'],sha256=source['sha256']))
    rows=[]
    for key,row in sorted(candidates.items()):rows.append(dict(row,source_payloads=origins[key]))
    ordered=sorted((r for r in rows if r['filingDate']>='2019-01-01'),key=lambda r:hashlib.sha256(('earnings-release-source-pilot-v1:'+r['cik']+':'+r['accessionNumber']).encode()).hexdigest())
    pilot=[];seen=set()
    for row in ordered:
        if row['cik'] in seen:continue
        pilot.append(row);seen.add(row['cik'])
        if len(pilot)==12:break
    if len(pilot)!=12:raise ValueError('Pilot sample insufficient')
    OUT.mkdir(exist_ok=False)
    with gzip.open(OUT/'candidates.jsonl.gz','wt') as stream:
        for row in rows:stream.write(json.dumps(row,sort_keys=True)+'\n')
    (OUT/'fixed_pilot.json').write_text(json.dumps(pilot,indent=2)+'\n')
    report=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),raw_files=len(records),raw_bytes_verified=rawbytes,
        source_row_counts=dict(counts),unique_candidate_filings=len(rows),unique_candidate_issuers=len({r['cik'] for r in rows}),
        candidate_filing_year_counts=dict(sorted(Counter(r['filingDate'][:4] for r in rows).items())),
        candidate_acceptance_states=dict(Counter(r['acceptance_state'] for r in rows)),
        candidate_primary_url_missing=sum(r['primary_document_url'] is None for r in rows),fixed_pilot_size=12,
        actual_release_dates_verified=0,payoffs_or_predictions_computed=False,
        payload_sha256={n:sha(OUT/n) for n in ('candidates.jsonl.gz','fixed_pilot.json')},
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),CONTROL/'implementation_pre_inventory_freeze.json',SOURCE/'source_journal.jsonl',SOURCE/'independent_metadata_audit.json']},
        scope='Original explicitly marked Item2.02 filing candidates in existing fixed historical issuer sources. Acceptance/report/filing dates are not verified first public earnings-release dates or clocks. No price/earnings values read.')
    (OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
