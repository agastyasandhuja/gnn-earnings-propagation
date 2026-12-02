"""Metadata-only primary-document leads for every frozen source-gap case."""
import datetime as dt
import gzip
import hashlib
import json
import re
from collections import Counter,defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'output/filing_customer_reaction_v1/corporate_source_recovery_v1'
CONTROL=ROOT/'data/acquired/filing_customer_reaction_20261127'
SOURCE=ROOT/'data/acquired/sec_graph_submissions_resolved_20261126'


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    freeze=json.loads((CONTROL/'case_source_queue_pre_lookup_freeze.json').read_text())
    for name,value in freeze['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Case-source queue context changed')
    with gzip.open(BASE/'all_source_cases.jsonl.gz','rt') as stream:cases=list(map(json.loads,stream))
    by_cik=defaultdict(list)
    for index,case in enumerate(cases):
        for cik in sorted({r['cik'] for r in case['affected_planned_trades']}):by_cik[cik].append(index)
    documents={};sources_verified=0
    for line in (SOURCE/'source_journal.jsonl').read_text().splitlines():
        source=json.loads(line);cik=source['name'][3:13]
        if cik not in by_cik:continue
        if source['status']!='acquired' or sha(ROOT/source['path'])!=source['sha256']:raise ValueError('Case raw metadata integrity')
        data=json.loads((ROOT/source['path']).read_text());block=data.get('filings',{}).get('recent',data);sources_verified+=1
        forms=block['form']
        for field in ('accessionNumber','filingDate','reportDate','acceptanceDateTime','items','primaryDocument'):
            if len(block[field])!=len(forms):raise ValueError('Unaligned case filing arrays')
        for i,form in enumerate(forms):
            if form not in ('8-K','8-K/A','25','25-NSE','15-12B','15-12G'):continue
            filed=dt.date.fromisoformat(block['filingDate'][i]);acc=block['accessionNumber'][i]
            affected=[index for index in by_cik[cik] if abs((filed-dt.date.fromisoformat(cases[index]['date'])).days)<=30]
            if not affected:continue
            items=block['items'][i] or '';itemset={x.strip() for x in items.split(',')};document=block['primaryDocument'][i]
            priority=0 if form=='8-K' and '2.01' in itemset else 1 if form in ('25','25-NSE') else 2 if itemset&{'3.01','3.03','5.01'} else 3 if form=='8-K' else 4
            url=('https://www.sec.gov/Archives/edgar/data/'+str(int(cik))+'/'+acc.replace('-','')+'/'+document
                if isinstance(document,str) and re.fullmatch(r'[A-Za-z0-9_\-./]+',document) and '..' not in document and not document.startswith('/') else None)
            row=dict(cik=cik,accession=acc,form=form,filed=filed.isoformat(),report_date=block['reportDate'][i],
                acceptance_timestamp=block['acceptanceDateTime'][i],items=items,priority=priority,primary_document_url=url,
                affected_case_indices=affected,source_path=source['path'],source_sha256=source['sha256'])
            key=cik,acc
            if key in documents:
                previous=documents[key]
                if any(previous[k]!=row[k] for k in row if k not in ('source_path','source_sha256')):raise ValueError('Conflicting duplicate case filing metadata')
            else:documents[key]=row
    queue=[]
    for index,case in enumerate(cases):
        candidates=sorted([r for r in documents.values() if index in r['affected_case_indices']],key=lambda r:(r['priority'],abs((dt.date.fromisoformat(r['filed'])-dt.date.fromisoformat(case['date'])).days),r['filed'],r['cik'],r['accession']))
        queue.append(dict(case_index=index,permno=case['permno'],date=case['date'],reason=case['reason'],historical_names=case['dated_historical_names'],
            documents=candidates,source_content_reviewed=False,corporate_terms_or_cash_receipt_verified=False))
    with (BASE/'primary_document_source_queue.json').open('x') as stream:json.dump(queue,stream,indent=2)
    stops=json.loads((BASE/'first_scored_account_stops.json').read_text());first=[];seen=set()
    for record in stops:
        stop=record['stop'];key=stop['permno'],stop['date'],stop['reason']
        if key in seen:continue
        seen.add(key);match=next(q for q in queue if (q['permno'],q['date'],q['reason'])==key)
        first.append(match)
    with (BASE/'first_scored_stop_source_queue.json').open('x') as stream:json.dump(first,stream,indent=2)
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),all_cases_retained=len(queue),case_issuer_metadata_sources_verified=sources_verified,
        unique_candidate_documents=len(documents),cases_without_candidate_documents=sum(not r['documents'] for r in queue),
        fixed_calendar_search_radius_days=30,first_scored_distinct_stops=len(first),new_document_contents_retrieved=False,
        deal_terms_cash_or_successor_receipts_verified=False,targets_or_accounts_changed=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),CONTROL/'case_source_queue_pre_lookup_freeze.json']},
        payload_sha256={n:sha(BASE/n) for n in ('primary_document_source_queue.json','first_scored_stop_source_queue.json')},
        scope='Original SEC metadata leads for all fixed cases and affected historical CIKs, original/amended8-K and withdrawal forms within30 calendar days. Prioritize completion/ownership items without using stock returns. A candidate URL is not reviewed content or validated ownership/payment evidence; no case replacement.')
    with (BASE/'source_queue_manifest.json').open('x') as stream:json.dump(result,stream,indent=2)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
