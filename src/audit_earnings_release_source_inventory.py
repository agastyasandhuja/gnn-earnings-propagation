"""Separate raw-source reconstruction of the metadata inventory and fixed pilot.

Does not certify the manual first-disclosure interpretation of public documents.
"""
import datetime as dt
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data/acquired/sec_graph_submissions_resolved_20261126'
OUT=ROOT/'output/earnings_release_source_inventory_v1'
CONTROL=ROOT/'data/acquired/earnings_release_source_feasibility_20261127'


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    manifest=json.loads((OUT/'manifest.json').read_text())
    for name,value in manifest['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Inventory dependency changed')
    for name,value in manifest['payload_sha256'].items():
        if sha(OUT/name)!=value:raise ValueError('Inventory payload changed')
    with gzip.open(OUT/'candidates.jsonl.gz','rt') as stream:actual=list(map(json.loads,stream))
    recorded={(r['cik'],r['accessionNumber']):r for r in actual}
    if len(recorded)!=len(actual):raise ValueError('Duplicate inventory accession')
    expected={};provenance={};counts=Counter();sources=0;rawbytes=0
    for line in (SOURCE/'source_journal.jsonl').read_text().splitlines():
        source=json.loads(line);path=ROOT/source['path']
        if source['status']!='acquired' or sha(path)!=source['sha256']:raise ValueError('Source integrity')
        sources+=1;rawbytes+=path.stat().st_size;document=json.loads(path.read_text());cik=source['name'][3:13]
        block=document['filings']['recent'] if 'filings' in document else document
        forms=block['form'];fields=('accessionNumber','filingDate','reportDate','acceptanceDateTime','items','primaryDocument')
        for i,form in enumerate(forms):
            if form not in ('8-K','8-K/A'):continue
            filed=block['filingDate'][i]
            if not dt.date(2009,1,1)<=dt.date.fromisoformat(filed)<=dt.date(2025,12,31):continue
            original=form=='8-K'
            counts['original_8k_source_rows' if original else 'amended_8k_source_rows']+=1
            item=block.get('items',[None]*len(forms))[i]
            if not item:counts['original_8k_missing_item_source_rows' if original else 'amended_8k_missing_item_source_rows']+=1
            if not original or not item or '2.02' not in set(s.strip() for s in item.split(',')):continue
            values={f:block.get(f,[None]*len(forms))[i] for f in fields}
            key=(cik,values['accessionNumber'])
            if key in expected and values!=expected[key]:raise ValueError('Conflicting source metadata')
            expected[key]=values;provenance.setdefault(key,[]).append(dict(path=source['path'],sha256=source['sha256']))
    if set(expected)!=set(recorded) or counts!=Counter(manifest['source_row_counts']):raise ValueError('Candidate/source coverage')
    clockstates=Counter()
    for key,fields in expected.items():
        row=recorded[key]
        for name,value in fields.items():
            if row[name]!=value:raise ValueError('Candidate fields')
        if row['source_payloads']!=provenance[key] or row['form']!='8-K':raise ValueError('Provenance')
        stamp=fields['acceptanceDateTime']
        if stamp:
            try:
                parsed=dt.datetime.fromisoformat(stamp[:-1]+'+00:00' if stamp.endswith('Z') else stamp)
                state='offset_aware' if parsed.utcoffset() is not None else 'invalid_or_naive'
            except ValueError:state='invalid_or_naive'
        else:state='missing'
        clockstates[state]+=1
        if row['acceptance_state']!=state or row['verified_earnings_release_date'] is not None or row['verified_earnings_release_timestamp'] is not None:raise ValueError('Unverified date promoted')
        url='https://www.sec.gov/Archives/edgar/data/'+str(int(key[0]))+'/'+key[1].replace('-','')+'/'+fields['primaryDocument']
        if row['primary_document_url']!=url:raise ValueError('Source URL')
    if dict(clockstates)!=manifest['candidate_acceptance_states'] or sources!=manifest['raw_files'] or rawbytes!=manifest['raw_bytes_verified']:raise ValueError('Inventory aggregate counts')
    ordered=sorted([k for k,v in expected.items() if v['filingDate']>='2019-01-01'],key=lambda k:hashlib.sha256(('earnings-release-source-pilot-v1:'+k[0]+':'+k[1]).encode()).digest())
    selected=[];issuers=set()
    for key in ordered:
        if key[0] not in issuers:selected.append(key);issuers.add(key[0])
        if len(selected)==12:break
    pilot=json.loads((OUT/'fixed_pilot.json').read_text())
    if selected!=[(r['cik'],r['accessionNumber']) for r in pilot] or any(r!=recorded[k] for k,r in zip(selected,pilot)):raise ValueError('Fixed sample differs')
    review=json.loads((CONTROL/'fixed_pilot_content_review.json').read_text())
    if selected!=[(r['cik'],r['accession']) for r in review['rows']]:raise ValueError('Content review sample replaced')
    for p,r in zip(pilot,review['rows']):
        if (r['primary_url']!=p['primary_document_url'] or r['acceptance_timestamp']!=p['acceptanceDateTime'] or
            r['filing_date']!=p['filingDate'] or r['metadata_report_date']!=p['reportDate'] or
            not r['fiscal_period_end']<r['issuer_stated_release_date']<=r['filing_date'] or
            r['first_public_release_timestamp_verified'] or r['first_public_release_timestamp'] is not None):raise ValueError('Review chronology/provenance')
    paths=[Path(__file__),OUT/'manifest.json',OUT/'fixed_pilot.json',CONTROL/'fixed_pilot_content_review.json']
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,raw_files_verified=sources,
        raw_bytes_verified=rawbytes,candidate_filings_verified=len(expected),fixed_source_only_sample_reproduced=True,
        pilot_review_population_and_metadata_chronology_verified=True,public_document_content_independently_retrieved=False,
        first_public_release_clocks_verified=False,payoffs_or_predictions_computed=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in paths},
        scope='Separate full raw metadata reconstruction of all candidates, exact field/provenance checks and independent fixed sample reconstruction. Manual public-page release/period readings are preserved but not independently re-retrieved/certified by this audit.')
    (OUT/'independent_metadata_inventory_audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
