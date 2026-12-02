"""Read-only audit of a complete-line prefix while the source writer runs."""
import datetime as dt
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/sec_graph_earnings_20261126'
TAGS = {'EarningsPerShareDiluted', 'EarningsPerShareBasicAndDiluted'}


def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    quality_path = ROOT / 'data/acquired/sec_graph_earnings_20261126/concept_schema_quarantine_pre_feature_freeze.json'
    for name, digest in json.loads(quality_path.read_text())['hashes'].items():
        assert sha(ROOT / name) == digest
    frozen = json.loads((DATA / 'acquisition_freeze.json').read_text())
    assert sha(ROOT / 'src/acquire_sec_graph_earnings.py') == frozen['implementation_sha256']
    ids = set((DATA / 'historical_graph_ciks.txt').read_text().splitlines())
    assert sha(DATA / 'historical_graph_ciks.txt') == frozen['cik_list_sha256']
    snapshot = (DATA / 'acquisition_journal.jsonl').read_bytes()
    # An unflushed partial last line is not treated as a failed record.
    prefix = snapshot[:snapshot.rfind(b'\n')+1]
    rows = [json.loads(line) for line in prefix.splitlines()]
    output = DATA / f'source_prefix_audit_{len(rows):06}_schema_v2.json'
    if output.exists(): raise ValueError('Preserve the audit of this exact prefix')
    unique = set(); states = Counter(); per_issuer = defaultdict(list); unit_counts = Counter(); payloads = total_bytes = 0; schema_exceptions = []
    for r in rows:
        cik, tag = r['cik'], r['tag']; assert cik in ids and tag in TAGS
        assert (cik, tag) not in unique; unique.add((cik, tag)); states[r['status']] += 1
        assert r['url'] == f'https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json'
        dt.datetime.fromisoformat(r['at_utc'])
        if r['status'] == 'acquired':
            path = DATA / 'concepts' / f'CIK{cik}_{tag}.json'
            assert r['path'] == str(path.relative_to(ROOT))
            assert path.stat().st_size == r['bytes'] <= 2*1024**2 and sha(path) == r['sha256']
            doc = json.loads(path.read_text())
            assert int(doc['cik']) == int(cik) and doc['taxonomy'] == 'us-gaap' and doc['tag'] == tag
            assert isinstance(doc['units'], dict)
            invalid = {unit:type(facts).__name__ for unit,facts in doc['units'].items() if not isinstance(facts,list)}
            if invalid: schema_exceptions.append({'cik':cik,'tag':tag,'non_list_units':invalid,'sha256':r['sha256'],'status':'unverified_concept_schema'})
            counts = {unit:len(facts) for unit,facts in doc['units'].items() if isinstance(facts,list)}
            assert counts == r['unit_fact_counts']
            unit_counts.update(counts.keys()); payloads += 1; total_bytes += r['bytes']
            per_issuer[cik].append((tag, None if invalid else 'USD/shares' in counts))
        elif r['status'] == 'concept_absent':
            assert r['http_status'] == 404 and 'path' not in r
            per_issuer[cik].append((tag, False))
        else:
            assert r['status'] in ('source_error', 'access_denied_or_rate_limited')
            per_issuer[cik].append((tag, None))
    complete_pairs = {c:rs for c,rs in per_issuer.items() if len(rs)==2}
    ready = sum(any(has_usd is True for _,has_usd in rs) and all(flag is not None for _,flag in rs)
                for rs in complete_pairs.values())
    report = {'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,
              'partial_source_audit_only':True,'source_schema_exceptions':schema_exceptions,'source_quality_context_sha256':sha(quality_path),'journal_prefix_bytes':len(prefix),
              'journal_prefix_sha256':hashlib.sha256(prefix).hexdigest(),'job_records_verified':len(rows),
              'source_payloads_verified':payloads,'payload_bytes_verified':total_bytes,'source_states':dict(states),
              'complete_two_concept_issuer_pairs_in_prefix':len(complete_pairs),
              'pairs_with_at_least_one_usd_series':ready,'unit_presence_across_payloads':dict(unit_counts),
              'scheduled_total_jobs':frozen['request_count'],'strategy_payoffs_scored':False,
              'scope':'All completed-line journal records in one immutable prefix, unique planned issuer/concept jobs, exact official URLs, response bytes/hashes, JSON identities and units. A prefix does not prove acquisition completion, full report coverage, filing timing, earnings features or an edge.'}
    output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
