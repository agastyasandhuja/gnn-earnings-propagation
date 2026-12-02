"""Historical issuer continuity for the fixed reported-earnings experiment.

Use audited historical CIK intervals; never fall back to the current CIK field.
"""
import csv
import datetime as dt
import gzip
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'output/wrds_sec_identity_preflight'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def normalized_interval(row):
    if row['link_type'] not in ('LC', 'LU') or row['primary_flag'] not in ('P', 'C'):
        return None
    cik = row['historical_cik']
    if not re.fullmatch(r'[0-9]{10}', cik) or int(cik) == 0:
        raise ValueError('Invalid historical CIK in audited intervals')
    start = dt.date.fromisoformat(row['start_date']).toordinal()
    end = dt.date.fromisoformat(row['end_date']).toordinal()
    permno = int(row['permno'])
    if start > end or permno <= 0 or not re.fullmatch(r'[0-9]{6}', row['gvkey']):
        raise ValueError('Invalid audited identity interval')
    return permno, start, end, cik, row['gvkey']


def load_verified_intervals():
    manifest = json.loads((DATA / 'manifest.json').read_text())
    audit = json.loads((DATA / 'independent_audit.json').read_text())
    if (audit.get('passed') is not True
            or sha(DATA / 'manifest.json') != audit['manifest_sha256']
            or sha(DATA / 'historical_cik_intervals.csv.gz') != manifest['intervals_sha256']):
        raise ValueError('Historical identity source audit/freeze changed')
    intervals = defaultdict(list)
    with gzip.open(DATA / 'historical_cik_intervals.csv.gz', 'rt', newline='', encoding='utf-8') as stream:
        for row in csv.DictReader(stream):
            result = normalized_interval(row)
            if result is not None:
                permno, *interval = result
                intervals[permno].append(tuple(interval))
    return {key: sorted(set(value)) for key, value in intervals.items()}


def continuous_identity(intervals, filed, graph_date, signal_date, expected_cik=None):
    """Require one historical CIK/GVKEY across every day spanning filing, G, S.

    Interval tuples: (inclusive start ordinal, inclusive end ordinal, CIK, GVKEY).
    Exact overlaps and touching intervals of the same identity are harmless.
    Competing identities or even a one-day uncovered gap remain unsupported.
    Checking interior dates prevents an issuer switch from hiding between G/S.
    """
    filed, graph, signal = (dt.date.fromisoformat(x).toordinal() for x in (filed, graph_date, signal_date))
    if graph > signal or filed > signal:
        raise ValueError('Filing and graph dates must not follow the signal date')
    left, right = min(filed, graph), signal
    clipped = [(max(start, left), min(end, right), cik, gvkey)
               for start, end, cik, gvkey in intervals if start <= right and end >= left]
    if not clipped:
        return None, 'missing_historical_identity'
    # A legal-issuer change anywhere in the span is disqualifying even when the
    # endpoints happen to share a CIK. No current-CIK or name matching is used.
    identities = {(cik, gvkey) for _, _, cik, gvkey in clipped}
    if len(identities) != 1:
        return None, 'competing_or_changed_historical_identity'
    cik, gvkey = next(iter(identities))
    if expected_cik is not None and cik != expected_cik:
        return None, 'reported_issuer_differs_from_security'
    through = left - 1
    for start, end, _, _ in sorted(clipped):
        if start > through + 1:
            return None, 'historical_identity_gap'
        through = max(through, end)
    if through < right:
        return None, 'historical_identity_gap'
    return {'cik': cik, 'gvkey': gvkey}, 'verified_continuous_identity'
