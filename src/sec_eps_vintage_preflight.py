"""Bounded public SEC concept acquisition and vintage QA; no payoff scoring."""
import csv
import datetime as dt
import hashlib
import json
import math
import time
from collections import defaultdict
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/acquired/sec_eps_vintage_preflight_20261126'
DIRECTORY = ROOT / 'data/acquired/broad_earnings_20261119/issuer_identity/sec_current_ticker_directory.json'
TICKERS = ('PG', 'KO', 'WMT', 'KHC')
BASE = 'https://data.sec.gov/api/xbrl/companyconcept/'
LIMIT = 2 * 1024**2


def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def inspect_facts(document):
    if document.get('taxonomy') != 'us-gaap' or document.get('tag') != 'EarningsPerShareDiluted':
        raise ValueError('Unexpected accounting concept')
    observations = document.get('units', {}).get('USD/shares', [])
    groups = defaultdict(list)
    for r in observations:
        if r.get('form') != '10-Q' or not all(r.get(k) for k in ('start', 'end', 'filed', 'accn')): continue
        start, end, filed = [dt.date.fromisoformat(r[k]) for k in ('start', 'end', 'filed')]
        val = r.get('val')
        if not isinstance(val, (int, float)) or not math.isfinite(val): raise ValueError('Non-numeric EPS')
        if 60 <= (end-start).days+1 <= 120 and filed >= end:
            groups[r['start'], r['end']].append(r)
    rows = []; changes = []; ambiguous = []
    for (start, end), facts in sorted(groups.items()):
        first = min(r['filed'] for r in facts)
        earliest = [r for r in facts if r['filed'] == first]
        values = sorted({r['val'] for r in earliest})
        if len(values) != 1:
            ambiguous.append({'start': start, 'end': end, 'earliest_filed': first,
                              'values': values, 'accessions': sorted({r['accn'] for r in earliest})})
            continue
        value = values[0]
        record = {'start': start, 'end': end, 'first_filed': first, 'first_eps': value,
                  'first_accessions': sorted({r['accn'] for r in earliest}),
                  'days_after_period_end': (dt.date.fromisoformat(first)-dt.date.fromisoformat(end)).days,
                  'later_distinct_values': sorted({r['val'] for r in facts if r['filed'] > first and r['val'] != value})}
        rows.append(record)
        if record['later_distinct_values']:
            changes.append({**record, 'later_evidence': sorted(
                [{'filed': r['filed'], 'accession': r['accn'], 'eps': r['val']} for r in facts
                 if r['filed'] > first and r['val'] != value], key=lambda r: (r['filed'], r['accession'], r['eps']))})
    return {'raw_USD_per_share_facts': len(observations), 'distinct_direct_quarter_periods': len(groups),
            'unambiguous_earliest_periods': len(rows), 'ambiguous_earliest_periods': ambiguous,
            'periods_with_later_different_values': len(changes), 'earliest_period_rows': rows,
            'changed_period_evidence': changes}


def main():
    OUT.mkdir(exist_ok=True)
    if (OUT / 'preflight_results.json').exists(): raise ValueError('Preserve first source preflight')
    listings = json.loads(DIRECTORY.read_text())
    ciks = {r['ticker']: int(r['cik_str']) for r in listings.values() if r.get('ticker') in TICKERS}
    assert set(ciks) == set(TICKERS)
    freeze_path = OUT / 'source_plan_freeze.json'
    if freeze_path.exists(): raise ValueError('Preserve first acquisition plan')
    freeze_path.write_text(json.dumps({'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'source_data_downloaded': False, 'strategy_payoffs_scored': False,
        'implementation_sha256': sha(Path(__file__)), 'ticker_directory_sha256': sha(DIRECTORY),
        'protocol_sha256': sha(ROOT / 'docs/sec-eps-vintage-preflight.md'), 'issuer_ciks': ciks}, indent=2)+'\n')
    output = {}
    for ticker in TICKERS:
        cik = ciks[ticker]
        url = BASE + f'CIK{cik:010}/us-gaap/EarningsPerShareDiluted.json'
        time.sleep(1)
        try:
            # Project identification only: no credentials, private contact data or
            # proprietary inputs are transmitted to this fixed public API.
            request = Request(url, headers={'User-Agent': 'gnn-earnings-propagation/1.0 academic research source-quality pilot',
                                            'Accept': 'application/json'})
            with urlopen(request, timeout=30) as response:
                if urlparse(response.url).hostname != 'data.sec.gov': raise ValueError('Unexpected response host')
                if 'json' not in response.headers.get('Content-Type', ''): raise ValueError('Unexpected source content type')
                raw = response.read(LIMIT+1)
            if len(raw) > LIMIT: raise ValueError('Response exceeds source bound')
            document = json.loads(raw)
            if int(document.get('cik', -1)) != cik: raise ValueError('CIK mismatch')
            path = OUT / (ticker + '_EarningsPerShareDiluted.json')
            with path.open('xb') as stream: stream.write(raw)
            output[ticker] = {'status': 'acquired', 'url': url, 'sha256': sha(path), 'bytes': len(raw),
                              'cik': cik, 'source_quality': inspect_facts(document)}
        except (HTTPError, URLError, ValueError, TimeoutError) as error:
            output[ticker] = {'status': 'source_access_or_validation_error', 'url': url,
                              'error_type': type(error).__name__, 'detail': str(error)}
            # No alternate endpoint, changed user agent or access workaround.
            break
    report = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'source_plan_freeze_sha256': sha(freeze_path),
              'issuers': output, 'strategy_payoffs_scored': False, 'analyst_estimates_available': False,
              'scope': 'Four fixed source-quality cases only. Current ticker directory is not a historical trading universe. Filing date is not an earnings-release timestamp. Later value changes may reflect splits or restatements; retain original accessions. No profitability or forecasting-success inference.'}
    (OUT / 'preflight_results.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({t: {k:v for k,v in r.items() if k != 'source_quality'} | ({'quality_counts': {k:v for k,v in r['source_quality'].items() if k not in ('earliest_period_rows', 'changed_period_evidence', 'ambiguous_earliest_periods')}} if 'source_quality' in r else {}) for t,r in output.items()}, indent=2))


if __name__ == '__main__': main()
