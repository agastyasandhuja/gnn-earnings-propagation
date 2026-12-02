"""Assemble reports only after all fixed source jobs have reached terminal states.

No return data, portfolio selection or performance scoring is read here.
"""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from sec_filing_history_large import historical_archives, merge_filing_rows
from sec_reported_earnings import TAGS, build_reports

ROOT = Path(__file__).resolve().parents[1]
CONCEPTS = ROOT / 'data/acquired/sec_graph_earnings_20261126'
CONTROLS = ROOT / 'data/acquired/sec_earnings_industry_controls_20261126'
HISTORY = ROOT / 'data/acquired/sec_graph_submissions_resolved_20261126'
DAILY = ROOT / 'data/acquired/wrds_customer_daily_recovery_20261125'
OUT = ROOT / 'output/sec_reported_earnings_v1'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def checked_json(path, record, limit):
    if path.stat().st_size > limit or sha(path) != record['sha256']:
        raise ValueError('Source payload size/hash mismatch: ' + path.name)
    return json.loads(path.read_text())


def journal(path, key):
    """Terminal journals must contain complete lines and unique planned keys."""
    raw = path.read_bytes()
    if raw and not raw.endswith(b'\n'):
        raise ValueError('Incomplete terminal journal')
    result = {}
    for line in raw.splitlines():
        row = json.loads(line)
        identity = key(row)
        if identity in result:
            raise ValueError('Duplicate source job')
        result[identity] = row
    return result


def concept_documents(cik, records, directory):
    documents = {}
    for tag in TAGS:
        record = records[(cik, tag)]
        if record['status'] == 'concept_absent':
            if record.get('http_status') != 404:
                raise ValueError('Absent concept lacks explicit 404')
            documents[tag] = None
        elif record['status'] == 'acquired':
            path = directory / 'concepts' / f'CIK{cik}_{tag}.json'
            if record['path'] != str(path.relative_to(ROOT)):
                raise ValueError('Unexpected concept source path')
            document = checked_json(path, record, 2 * 1024**2)
            if int(document.get('cik',-1)) != int(cik) or document.get('tag') != tag or document.get('taxonomy') != 'us-gaap':
                raise ValueError('Concept payload identity mismatch')
            units = document.get('units')
            if not isinstance(units,dict) or any(not isinstance(value,list) for value in units.values()):
                return None, 'unverified_concept_schema'
            documents[tag] = document
        elif record['status'] in ('source_error', 'access_denied_or_rate_limited'):
            return None, 'unverified_concept_source'
        else:
            raise ValueError('Unresolved concept state')
    return documents, 'resolved'


def reconstructed_history(cik, issuer, sources):
    if issuer['status'] == 'unverified_history':
        return None
    if issuer['status'] != 'complete':
        raise ValueError('Unresolved filing-history state')
    name = f'CIK{cik}.json'

    def read(name):
        record = sources[name]
        if record['status'] != 'acquired':
            raise ValueError('Complete issuer references unavailable metadata')
        path = HISTORY / 'raw' / name
        if record['path'] != str(path.relative_to(ROOT)):
            raise ValueError('Unexpected filing source path')
        return checked_json(path, record, 32 * 1024**2)

    root = read(name)
    archives = historical_archives(cik, root)
    def blocks():
        yield root['filings']['recent']
        for archive in archives: yield read(archive['name'])
    rows = merge_filing_rows(blocks())
    extracted = HISTORY / f'CIK{cik}_filings.json'
    if issuer['path'] != str(extracted.relative_to(ROOT)):
        raise ValueError('Unexpected extracted history path')
    saved = checked_json(extracted, issuer, 8 * 1024**2)
    if saved != dict(cik=cik, filings=rows, root_source=name, required_archives=archives):
        raise ValueError('Extracted history differs from original response reconstruction')
    return rows


def readiness():
    expected = ((CONCEPTS, {'completed', 'completed_with_source_errors'}),
                (CONTROLS, {'completed', 'completed_with_source_errors'}),
                (HISTORY, {'completed', 'completed_with_history_exceptions'}))
    stages = []
    for directory, terminal in expected:
        path = directory / 'acquisition_status.json'
        state = json.loads(path.read_text())['state'] if path.exists() else 'not_started'
        stages.append({'stage': directory.name, 'state': state, 'terminal': state in terminal})
    return stages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    stages = readiness()
    if args.dry_run:
        print(json.dumps({'source_stages': stages, 'assembly_ready': all(s['terminal'] for s in stages),
                          'reports_assembled': False, 'payoffs_scored': False})); return
    if not all(s['terminal'] for s in stages):
        raise ValueError('Wait for all fixed source jobs; partial panels are not evaluated')
    quality_path = ROOT / 'data/acquired/sec_graph_earnings_20261126/concept_schema_quarantine_pre_feature_freeze.json'
    for name, digest in json.loads(quality_path.read_text())['hashes'].items():
        if sha(ROOT / name) != digest: raise ValueError('Source-quality correction freeze changed')
    merge_implementation = ROOT / 'data/acquired/sec_graph_submissions_20261126/metadata_merge_implementation_pre_feature_freeze.json'
    for name, digest in json.loads(merge_implementation.read_text())['hashes'].items():
        if sha(ROOT / name) != digest: raise ValueError('Expanded metadata reader implementation changed')
    merged = json.loads((HISTORY / 'merge_manifest.json').read_text())
    for name, digest in merged['hashes'].items():
        if sha(HISTORY / name) != digest: raise ValueError('Merged metadata source inventory changed')
    for name, digest in json.loads((HISTORY / 'acquisition_freeze.json').read_text())['hashes'].items():
        if sha(ROOT / name) != digest: raise ValueError('Merged metadata origin/provenance changed')
    metadata_audit = json.loads((HISTORY / 'independent_metadata_audit.json').read_text())
    if metadata_audit.get('passed') is not True: raise ValueError('Independent canonical metadata audit required')
    for name, digest in metadata_audit['hashes'].items():
        if sha(ROOT / name) != digest: raise ValueError('Audited canonical metadata dependency changed')
    # The operator must also verify the source execution handles are terminal.
    if OUT.exists():
        raise ValueError('Preserve existing report panel')
    implementation = json.loads((CONCEPTS / 'feature_implementation_pre_payoff_freeze.json').read_text())
    for name, digest in implementation['hashes'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Pre-payoff implementation freeze changed')
    ciks = (CONTROLS / 'combined_issuer_ciks.txt').read_text().splitlines()
    if ciks != sorted(set(ciks)) or len(ciks) != 4182:
        raise ValueError('Fixed source universe changed')
    records = {}; directories = {}; inputs = []
    for directory in (CONCEPTS, CONTROLS):
        ids = (directory / 'historical_graph_ciks.txt').read_text().splitlines()
        rows = journal(directory / 'acquisition_journal.jsonl', lambda r: (r['cik'], r['tag']))
        if set(rows) != {(c, tag) for c in ids for tag in TAGS} or set(ids) & set(directories):
            raise ValueError('Concept source plan incomplete or overlapping')
        records.update(rows); directories.update({c: directory for c in ids})
        inputs += [directory / 'acquisition_journal.jsonl', directory / 'acquisition_freeze.json']
    if set(directories) != set(ciks):
        raise ValueError('Concept source universe differs from fixed union')
    issuers = journal(HISTORY / 'issuer_journal.jsonl', lambda r: r['cik'])
    if set(issuers) != set(ciks):
        raise ValueError('Incomplete issuer metadata jobs')
    sources = journal(HISTORY / 'source_journal.jsonl', lambda r: r['name'])
    acquisition = json.loads((DAILY / 'acquisition.json').read_text())
    if sha(DAILY / 'daily_ciz.csv.gz') != acquisition['sha256']:
        raise ValueError('Unverified trading calendar source')
    sessions = set(); source_rows = 0
    with gzip.open(DAILY / 'daily_ciz.csv.gz', 'rt', newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            source_rows += 1
            if row['PERMNO'] == '84398':
                sessions.add(dt.date.fromisoformat(row['DlyCalDt']).isoformat())
    if (source_rows != acquisition['rows'] or len(sessions) != 5787
            or min(sessions) != '2003-01-02' or max(sessions) != '2025-12-31'):
        raise ValueError('Unexpected complete SPY calendar coverage')
    sessions = sorted(sessions)
    inputs += [HISTORY / 'independent_metadata_audit.json', merge_implementation, HISTORY / 'source_journal.jsonl', HISTORY / 'issuer_journal.jsonl',
               HISTORY / 'acquisition_freeze.json', CONTROLS / 'combined_issuer_ciks.txt',
               CONCEPTS / 'feature_implementation_pre_payoff_freeze.json', DAILY / 'acquisition.json',
               Path(__file__)]
    OUT.mkdir()
    (OUT / 'pre_assembly_freeze.json').write_text(json.dumps({
        'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'payoffs_scored': False,
        'hashes': {str(p.relative_to(ROOT)): sha(p) for p in inputs}}, indent=2) + '\n')
    counts = Counter(); issuer_counts = Counter(); total = 0
    with gzip.open(OUT / 'reports.jsonl.gz', 'wt', encoding='utf-8') as target, (OUT / 'issuers.jsonl').open('w') as states:
        for cik in ciks:
            documents, state = concept_documents(cik, records, directories[cik])
            filings = reconstructed_history(cik, issuers[cik], sources)
            if filings is None:
                state = 'unverified_filing_history'
            reports = build_reports(cik, documents, filings, sessions) if state == 'resolved' else []
            issuer_counts[state] += 1
            states.write(json.dumps({'cik': cik, 'source_status': state, 'reports': len(reports)}) + '\n')
            for report in reports:
                target.write(json.dumps(report, sort_keys=True) + '\n')
                counts[report['status']] += 1; total += 1
    result = {'assembly_implementation':'v3_source_recovery','source_quality_context_sha256':sha(quality_path),'issuer_count': len(ciks), 'issuer_source_states': dict(issuer_counts),
              'report_count': total, 'report_states': dict(counts), 'payoffs_scored': False,
              'calendar_sessions': len(sessions), 'calendar_sha256': hashlib.sha256('\n'.join(sessions).encode()).hexdigest(),
              'reports_sha256': sha(OUT / 'reports.jsonl.gz'), 'issuers_sha256': sha(OUT / 'issuers.jsonl'),
              'scope': 'Dated original reported-EPS growth only. Not analyst surprise, predictions, portfolio returns or proof of an edge.'}
    (OUT / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
