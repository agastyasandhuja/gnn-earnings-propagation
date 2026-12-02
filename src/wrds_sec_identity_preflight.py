"""Historical CIK/security intersections and coverage QA; no payoff evaluation."""
import csv
import datetime as dt
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/wrds_sec_identity_20261126'
OUT = ROOT / 'output/wrds_sec_identity_preflight'
FIELDS = ('gvkey', 'permno', 'permco', 'issue_id', 'link_type', 'primary_flag',
          'historical_cik', 'current_cik', 'start_date', 'end_date', 'historical_name',
          'historical_status', 'fiscal_year_end_month')


def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def cik(value):
    value = (value or '').strip()
    return value.zfill(10) if re.fullmatch(r'[0-9]{1,10}', value) and int(value) > 0 else ''


def positive_integer(value):
    value = (value or '').strip()
    return str(int(value)) if re.fullmatch(r'[0-9]+', value) and int(value) > 0 else ''


@lru_cache(maxsize=100000)
def endpoint(value, start):
    # The export preserves SAS .B/.E as literal B/E. Blank remains unknown.
    if value in ('B', '.B') and start: return dt.date.min.isoformat()
    if value in ('E', '.E') and not start: return dt.date.max.isoformat()
    try: return dt.date.fromisoformat(value).isoformat()
    except (ValueError, TypeError): return None


def normalize(row):
    permno = positive_integer(row['lpermno'])
    if not permno: return None, 'no_positive_linked_permno'
    historical = cik(row['hcik'])
    if not historical: return None, 'missing_or_invalid_historical_cik'
    dates = (endpoint(row['linkdt'], True), endpoint(row['linkenddt'], False),
             endpoint(row['hchgdt'], True), endpoint(row['hchgenddt'], False))
    if any(x is None for x in dates): return None, 'unknown_or_invalid_date_endpoint'
    if dates[0] > dates[1] or dates[2] > dates[3]: return None, 'inverted_source_interval'
    first, last = max(dates[0], dates[2]), min(dates[1], dates[3])
    if first > last: return None, 'nonoverlapping_link_and_company_history'
    # CCM's first/last effective dates are inclusive; a one-day interval is valid.
    return (row['gvkey'], permno, positive_integer(row['lpermco']), row['liid'],
            row['linktype'], row['linkprim'], historical, cik(row['cik']), first, last,
            row['hconm'], row['hcostat'], row['hfyrc']), None


def main():
    OUT.mkdir(exist_ok=True)
    manifest_path = OUT / 'manifest.json'; interval_path = OUT / 'historical_cik_intervals.csv.gz'
    if manifest_path.exists() or interval_path.exists(): raise ValueError('Preserve first mapping QA')
    acquisition = json.loads((DATA / 'acquisition.json').read_text())
    source = DATA / 'ccm_identity.csv.gz'
    if source.stat().st_size > 128 * 1024**2 or sha(source) != acquisition['sha256']: raise ValueError('Unverified source')
    freeze = json.loads((DATA / 'protocol_freeze.json').read_text())
    for path, digest in freeze['hashes'].items(): assert sha(ROOT / path) == digest
    raw_hashes = set(); intervals = set(); rejected = Counter(); types = Counter(); flags = Counter(); raw_endpoints = defaultdict(Counter)
    rows = decompressed = mismatches = 0
    csv.field_size_limit(65536)
    with gzip.open(source, 'rb') as stream:
        def lines():
            nonlocal decompressed
            while True:
                line = stream.readline(65537)
                if not line: return
                decompressed += len(line)
                if len(line)>65536 or decompressed>1024**3: raise ValueError('Mapping source exceeds bounds')
                yield line.decode('utf-8-sig' if decompressed == len(line) else 'utf-8')
        reader = csv.DictReader(lines()); header = reader.fieldnames
        assert len(header) == 16 and len({x.lower() for x in header}) == 16
        for record in reader:
            rows += 1
            row = {k.lower(): (v or '') for k, v in record.items()}
            raw_hashes.add(hashlib.sha256(json.dumps(record, separators=(',', ':')).encode()).digest())
            types[row['linktype']] += 1; flags[row['linkprim']] += 1
            for field in ('linkdt', 'linkenddt', 'hchgdt', 'hchgenddt'):
                if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', row[field]): raw_endpoints[field][row[field]] += 1
            if cik(row['hcik']) and cik(row['cik']) and cik(row['hcik']) != cik(row['cik']): mismatches += 1
            value, reason = normalize(row)
            if reason: rejected[reason] += 1
            else: intervals.add(value)
    assert rows == acquisition['rows'] == 1109904
    with gzip.open(interval_path, 'wt', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream); writer.writerow(FIELDS); writer.writerows(sorted(intervals))
    by_permno = defaultdict(list)
    for r in intervals: by_permno[int(r[1])].append(r)
    # Coverage uses only the previously fixed formation dates and securities.
    with duckdb.connect(str(ROOT / 'output/wrds_customer_first_close_v1/formation.duckdb'), read_only=True) as db:
        targets = db.execute('SELECT holding_period,permno,graph_date FROM formation_targets ORDER BY holding_period,permno').fetchall()
    coverage_path = OUT / 'formation_identity_coverage.csv.gz'; totals = Counter(); annual = defaultdict(Counter)
    coverage = []; matching_ciks = set(); overlaps = []; all_matched = set()
    for h, p, day in targets:
        date = day.isoformat(); active = [r for r in by_permno[p] if r[8] <= date <= r[9]]
        ids = sorted({r[6] for r in active}); gvkeys = sorted({r[0] for r in active})
        status = 'missing' if not ids else ('one_historical_cik' if len(ids) == 1 else 'competing_historical_ciks')
        totals[status] += 1; annual[h//12][status] += 1
        if len(gvkeys)>1: totals['multiple_gvkeys'] += 1
        if len(ids)==1: matching_ciks.add(ids[0]); all_matched.add((p, ids[0]))
        if len(ids)>1: overlaps.append({'holding_period': h, 'permno': p, 'graph_date': date, 'ciks': ids, 'gvkeys': gvkeys})
        coverage.append((h, p, date, status, '|'.join(ids), '|'.join(gvkeys), '|'.join(sorted({r[4] for r in active})), '|'.join(sorted({r[5] for r in active}))))
    with gzip.open(coverage_path, 'wt', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream); writer.writerow(('holding_period', 'permno', 'graph_date', 'status', 'historical_ciks', 'gvkeys', 'link_types', 'primary_flags')); writer.writerows(coverage)
    pilot_ciks = {'PG':'0000080424','KO':'0000021344','WMT':'0000104169','KHC':'0001637459'}
    pilots = {}
    for ticker, identity in pilot_ciks.items():
        rs = sorted(r for r in intervals if r[6] == identity)
        pilots[ticker] = {'cik':identity,'intervals':len(rs),'permnos':sorted({int(r[1]) for r in rs}),
                          'gvkeys':sorted({r[0] for r in rs}), 'earliest_intersection':min((r[8] for r in rs), default=None)}
    # CIKs with simultaneous multiple securities are not a unique stock identity.
    multi_security = []
    for date in sorted({d.isoformat() for _,_,d in targets}):
        at = defaultdict(set)
        for r in intervals:
            if r[8] <= date <= r[9]: at[r[6]].add(int(r[1]))
        for identity, securities in at.items():
            if len(securities)>1: multi_security.append({'date':date,'cik':identity,'permnos':sorted(securities)})
    (OUT/'competing_cik_cases.json').write_text(json.dumps(overlaps,indent=2)+'\n')
    (OUT/'multiple_security_cases.json').write_text(json.dumps(multi_security,indent=2)+'\n')
    (OUT/'observed_formation_ciks.txt').write_text(''.join(x+'\n' for x in sorted(matching_ciks)))
    manifest = {'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'implementation_sha256':sha(Path(__file__)),
      'source_sha256':sha(source),'source_rows':rows,'decompressed_bytes':decompressed,
      'exact_distinct_raw_rows':len(raw_hashes),'source_header':header,'raw_link_types':dict(types),'raw_primary_flags':dict(flags),
      'special_or_missing_date_encodings':{k:dict(v) for k,v in raw_endpoints.items()},
      'current_cik_differs_from_valid_historical_cik_raw_rows':mismatches,
      'quarantine_row_counts':dict(rejected),'distinct_usable_intersections_all_link_classes':len(intervals),
      'intervals_sha256':sha(interval_path),'formation_coverage_sha256':sha(coverage_path),
      'formation_rows':len(targets),'formation_identity_coverage':dict(totals),
      'coverage_by_holding_year':{str(y):dict(c) for y,c in sorted(annual.items())},
      'distinct_ciks_on_unambiguous_formation_rows_all_link_classes':len(matching_ciks),
      'competing_cik_formation_cases':len(overlaps),'multiple_security_cik_snapshot_cases_all_link_classes':len(multi_security),
      'pilot_issuer_intersections':pilots,'independent_audit_pass':False,'strategy_payoffs_scored':False,
      'scope':'Inclusive intersection of dated stock links and historical CIK attributes. All link classes retained for QA; no current-CIK fallback, performance-based selection or automatic unique-security inference. Coverage is on the existing price-signal formation universe, not a newly validated trading universe. Vendor validity dates do not certify historical first-public delivery.'}
    manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k not in ('coverage_by_holding_year','source_header','pilot_issuer_intersections')},indent=2))


if __name__=='__main__': main()
