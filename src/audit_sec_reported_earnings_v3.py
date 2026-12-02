"""Independent original-source reconstruction of every assembled SEC report."""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from sec_earnings_reference import CONCEPTS, compare_report_rows, reference_reports

ROOT = Path(__file__).resolve().parents[1]
CONCEPT_DIRS = (ROOT / 'data/acquired/sec_graph_earnings_20261126',
                ROOT / 'data/acquired/sec_earnings_industry_controls_20261126')
HISTORY = ROOT / 'data/acquired/sec_graph_submissions_resolved_20261126'
REPORTS = ROOT / 'output/sec_reported_earnings_v1'
DAILY = ROOT / 'data/acquired/wrds_customer_daily_recovery_20261125'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def records(path,key):
    raw = path.read_bytes()
    if raw and not raw.endswith(b'\n'):
        raise ValueError('Incomplete terminal audit input')
    rows = {}
    for line in raw.splitlines():
        item = json.loads(line); identity = key(item)
        if identity in rows:
            raise ValueError('Duplicate terminal audit key')
        rows[identity]=item
    return rows


def payload(path,row,limit):
    if (path.stat().st_size>limit or digest(path)!=row['sha256']
            or row['path']!=str(path.relative_to(ROOT))
            or ('bytes' in row and path.stat().st_size!=row['bytes'])):
        raise ValueError('Independent source path/size/hash mismatch')
    return json.loads(path.read_text())


class MetadataSources:
    # Parse one raw metadata response at a time, including for large archives.
    def __init__(self, records): self.records=records
    def __contains__(self, name): return self.records.get(name,{}).get('status')=='acquired'
    def get(self, name):
        row=self.records.get(name)
        return payload(HISTORY / 'raw' / name,row,32*1024**2) if row and row['status']=='acquired' else None
    def __getitem__(self, name): return self.get(name)


def rebuild_filings(cik,metadata,needed):
    """Independently enumerate archives and parallel arrays from raw responses.

    None denotes unsupported history. Hash/URL checks occur before this helper,
    so an integrity failure cannot be relabeled an ordinary missing history.
    """
    root_name='CIK'+cik+'.json'; needed.add(root_name)
    root=metadata.get(root_name)
    if root is None:
        return None
    try:
        if int(root['cik'])!=int(cik) or not isinstance(root['filings'],dict):
            return None
        files=root['filings'].get('files',[])
        if not isinstance(files,list):
            return None
        required=[]
        for archive in files:
            name=archive['name']
            if not re.fullmatch('CIK'+re.escape(cik)+r'-submissions-[0-9]{1,6}\.json',name):
                return None
            first=dt.date.fromisoformat(archive['filingFrom']); last=dt.date.fromisoformat(archive['filingTo'])
            if first>last:
                return None
            if first<=dt.date(2025,12,31) and last>=dt.date(2009,1,1):
                required.append(name)
        if len(required)>200 or len(set(required))!=len(required):
            return None
        recent=root['filings']['recent']
        needed.update(required)
        if any(name not in metadata for name in required):
            return None
        def blocks():
            yield recent
            for name in sorted(required): yield metadata[name]
        unique={}
        for block in blocks():
            columns=[block[name] for name in ('accessionNumber','filingDate','reportDate','form')]
            if any(not isinstance(column,list) for column in columns) or len({len(c) for c in columns})!=1:
                return None
            for accession,filed,end,form in zip(*columns):
                if form not in ('10-Q','10-Q/A'):
                    continue
                if not isinstance(accession,str) or not isinstance(filed,str):
                    return None
                when=dt.date.fromisoformat(filed)
                if not dt.date(2009,1,1)<=when<=dt.date(2025,12,31):
                    continue
                row=dict(accession=accession,filed=filed,report_date=end or '',form=form)
                if accession in unique and unique[accession]!=row:
                    return None
                unique[accession]=row
        return sorted(unique.values(),key=lambda r:(r['filed'],r['accession']))
    except (KeyError,TypeError,ValueError):
        return None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    ready=(REPORTS / 'manifest.json').exists()
    if args.dry_run:
        print(json.dumps({'report_artifact_exists':ready,'full_historical_audit_run':False,'payoffs_scored':False}));return
    if not ready:
        raise ValueError('Completed full report artifact required')
    output=REPORTS / 'independent_report_audit.json'
    if output.exists():
        raise ValueError('Preserve completed independent report audit')
    for file in ('reference_implementation_pre_audit_freeze.json','report_auditor_implementation_pre_audit_freeze.json','concept_schema_quarantine_pre_feature_freeze.json'):
        frozen=json.loads((CONCEPT_DIRS[0] / file).read_text())
        for name,value in frozen['hashes'].items():
            if digest(ROOT / name)!=value:
                raise ValueError('Independent auditor implementation/input freeze changed')
    merge_implementation = ROOT / 'data/acquired/sec_graph_submissions_20261126/metadata_merge_implementation_pre_feature_freeze.json'
    for name, value in json.loads(merge_implementation.read_text())['hashes'].items():
        if digest(ROOT / name) != value: raise ValueError('Expanded metadata reader implementation changed')
    merged = json.loads((HISTORY / 'merge_manifest.json').read_text())
    for name, value in merged['hashes'].items():
        if digest(HISTORY / name) != value: raise ValueError('Merged metadata source inventory changed')
    for name, value in json.loads((HISTORY / 'acquisition_freeze.json').read_text())['hashes'].items():
        if digest(ROOT / name) != value: raise ValueError('Merged metadata origin/provenance changed')
    metadata_audit=json.loads((HISTORY / 'independent_metadata_audit.json').read_text())
    if metadata_audit.get('passed') is not True: raise ValueError('Independent canonical metadata audit required')
    for name,value in metadata_audit['hashes'].items():
        if digest(ROOT / name)!=value: raise ValueError('Audited canonical metadata dependency changed')
    manifest=json.loads((REPORTS / 'manifest.json').read_text())
    if (digest(REPORTS / 'reports.jsonl.gz')!=manifest['reports_sha256']
            or digest(REPORTS / 'issuers.jsonl')!=manifest['issuers_sha256']):
        raise ValueError('Report artifact integrity mismatch')
    issuers=records(REPORTS / 'issuers.jsonl',lambda r:r['cik'])
    union=set((CONCEPT_DIRS[1] / 'combined_issuer_ciks.txt').read_text().splitlines())
    if set(issuers)!=union or len(union)!=4182:
        raise ValueError('Independent audit requires all fixed issuers')
    concept_rows={}; locations={}; raw_counts=Counter(); source_payloads=0
    for directory in CONCEPT_DIRS:
        status=json.loads((directory / 'acquisition_status.json').read_text())
        if status['state'] not in ('completed','completed_with_source_errors'):
            raise ValueError('Concept acquisition not terminal')
        ids=set((directory / 'historical_graph_ciks.txt').read_text().splitlines())
        rows=records(directory / 'acquisition_journal.jsonl',lambda r:(r['cik'],r['tag']))
        if set(rows)!={(c,tag) for c in ids for tag in CONCEPTS} or ids & set(locations):
            raise ValueError('Incomplete or overlapping concept request plans')
        for (cik,tag),row in rows.items():
            if row['url']!=f'https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json':
                raise ValueError('Unexpected concept source URL')
        concept_rows.update(rows);locations.update({c:directory for c in ids})
    if set(locations)!=union:
        raise ValueError('Concept union differs from fixed issuer universe')
    status=json.loads((HISTORY / 'acquisition_status.json').read_text())
    if status['state'] not in ('completed','completed_with_history_exceptions'):
        raise ValueError('Filing-history acquisition not terminal')
    histories=records(HISTORY / 'issuer_journal.jsonl',lambda r:r['cik'])
    if set(histories)!=union:
        raise ValueError('Incomplete intended issuer-history jobs')
    metadata_rows=records(HISTORY / 'source_journal.jsonl',lambda r:r['name']); metadata=MetadataSources(metadata_rows)
    for name,row in metadata_rows.items():
        match=re.fullmatch(r'CIK([0-9]{10})(?:-submissions-[0-9]{1,6})?\.json',name)
        if not match or match[1] not in union or row['url']!='https://data.sec.gov/submissions/'+name:
            raise ValueError('Unexpected metadata source identity/URL')
        raw_counts['metadata_'+row['status']]+=1
        if row['status']=='acquired':
            document=payload(HISTORY / 'raw' / name,row,32*1024**2)
            if not isinstance(document,dict): raise ValueError('Acquired metadata is not an object')
            del document
            source_payloads+=1
        elif row['status'] in ('source_absent','source_error'):
            if row['status']=='source_absent' and row.get('http_status')!=404:
                raise ValueError('Metadata absence lacks explicit 404')
            pass  # Retained explicit missing/error state in the lazy source map.
        else:
            raise ValueError('Unresolved metadata source state')
    if digest(DAILY / 'daily_ciz.csv.gz')!='87c4266ba607d27df45be55d4f628023abf789abd2d8610d3e73965b90c0f0ba':
        raise ValueError('Independent calendar source hash mismatch')
    sessions=set(); source_rows=0
    with gzip.open(DAILY / 'daily_ciz.csv.gz','rt',newline='',encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            source_rows+=1
            if row['PERMNO']=='84398':sessions.add(dt.date.fromisoformat(row['DlyCalDt']).isoformat())
    if source_rows!=151830 or len(sessions)!=5787 or min(sessions)!='2003-01-02' or max(sessions)!='2025-12-31':
        raise ValueError('Independent trading calendar coverage mismatch')
    sessions=sorted(sessions);actual=defaultdict(list)
    with gzip.open(REPORTS / 'reports.jsonl.gz','rt',encoding='utf-8') as stream:
        for line in stream:
            row=json.loads(line)
            if row['cik'] not in union:raise ValueError('Unplanned issuer in reports')
            actual[row['cik']].append(row)
    needed=set(); report_count=usable=0; states=Counter()
    for cik in sorted(union):
        documents={}; first_concept_issue=None
        for tag in CONCEPTS:
            row=concept_rows[cik,tag];raw_counts['concept_'+row['status']]+=1
            if row['status']=='acquired':
                document=payload(locations[cik] / 'concepts' / f'CIK{cik}_{tag}.json',row,2*1024**2)
                if (int(document['cik'])!=int(cik) or document['tag']!=tag or document['taxonomy']!='us-gaap'):
                    raise ValueError('Independent concept identity/schema mismatch')
                units=document.get('units')
                if (not isinstance(units,dict) or any(not isinstance(value,list) for value in units.values())) and first_concept_issue is None:
                    first_concept_issue='unverified_concept_schema'
                documents[tag]=document;source_payloads+=1
            elif row['status']=='concept_absent' and row.get('http_status')==404:
                documents[tag]=None
            elif row['status'] in ('source_error','access_denied_or_rate_limited'):
                if first_concept_issue is None: first_concept_issue='unverified_concept_source'
            else:
                raise ValueError('Unresolved concept acquisition state')
        filings=rebuild_filings(cik,metadata,needed)
        history=histories[cik]
        if (filings is None)!=(history['status']=='unverified_history') or history['status'] not in ('complete','unverified_history'):
            raise ValueError('Independent filing-history completeness disagrees')
        if filings is not None:
            extracted=payload(HISTORY / f'CIK{cik}_filings.json',history,8*1024**2)
            if extracted['cik']!=cik or extracted['filings']!=filings:
                raise ValueError('Extracted intended filings disagree with original source arrays')
        state='unverified_filing_history' if filings is None else (first_concept_issue or 'resolved')
        states[state]+=1
        expected=reference_reports(cik,documents,filings,sessions) if state=='resolved' else []
        if issuers[cik]['source_status']!=state or issuers[cik]['reports']!=len(expected):
            raise ValueError('Independent issuer source state/report count disagrees')
        compare_report_rows(expected,actual[cik]);report_count+=len(expected);usable+=sum(r['usable'] for r in expected)
    if needed!=set(metadata_rows) or report_count!=manifest['report_count'] or dict(states)!=manifest['issuer_source_states']:
        raise ValueError('Independent source plan or full panel totals disagree')
    inputs=[HISTORY / 'independent_metadata_audit.json',merge_implementation,HISTORY / 'merge_manifest.json',REPORTS / 'manifest.json',HISTORY / 'source_journal.jsonl',HISTORY / 'issuer_journal.jsonl',
            *[d / 'acquisition_journal.jsonl' for d in CONCEPT_DIRS],CONCEPT_DIRS[0] / 'concept_schema_quarantine_pre_feature_freeze.json',Path(__file__),ROOT / 'src/sec_earnings_reference.py']
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,'issuer_count':len(union),
            'original_reports_verified':report_count,'usable_pairs_verified':usable,'issuer_source_states':dict(states),
            'source_states':dict(raw_counts),'raw_payloads_verified':source_payloads,'calendar_sessions_verified':len(sessions),
            'hashes':{str(p.relative_to(ROOT)):digest(p) for p in inputs},'strategy_payoffs_scored':False,
            'scope':'Independent raw source bytes/URLs, complete intended filing arrays/archives, original report selection, availability, semantic usability, periods and EPS values/growth. Stock-level identity/as-of features, graph formation and cash accounts require separate audits.'}
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
