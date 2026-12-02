"""Collect one fixed SEC concept for an outcome-independent EPS sign diagnostic.

This does not correct EPS, select portfolios, or read returns. Original sources
remain untouched. Access denial stops the job rather than changing identities.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import time
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/acquired/sec_income_sign_controls_20261126'
TAG = 'NetIncomeLoss'
AGENT = 'gnn-earnings-propagation/1.0 academic research source-quality pilot'
LIMIT = 2 * 1024**2


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate(raw, cik):
    if len(raw) > LIMIT:
        raise ValueError('Response exceeds fixed bound')
    doc = json.loads(raw)
    if (int(doc.get('cik', -1)) != int(cik) or
            doc.get('taxonomy') != 'us-gaap' or doc.get('tag') != TAG):
        raise ValueError('Source identity mismatch')
    if not isinstance(doc.get('units'), dict):
        raise ValueError('Missing units')
    if any(not isinstance(series, list) for series in doc['units'].values()):
        raise ValueError('Invalid unit-series schema')
    return {unit: len(series) for unit, series in doc['units'].items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    plan = json.loads((OUT / 'plan.json').read_text())
    ciks = plan['ciks']
    if (ciks != sorted(set(ciks)) or len(ciks) != 4182 or
            not all(re.fullmatch(r'[0-9]{10}', c) and int(c) > 0 for c in ciks)):
        raise ValueError('Unexpected fixed issuer union')
    if plan['implementation_sha256'] != sha(Path(__file__)):
        raise ValueError('Implementation changed after source plan')
    for path, digest in plan['context_sha256'].items():
        if sha(ROOT / path) != digest:
            raise ValueError('Changed source context: ' + path)
    journal_path = OUT / 'acquisition_journal.jsonl'
    if journal_path.exists() and not args.resume:
        raise ValueError('Existing run: verify actual terminal execution before resuming')
    completed = {}
    if journal_path.exists():
        raw = journal_path.read_bytes()
        if raw and not raw.endswith(b'\n'):
            raise ValueError('Truncated journal')
        for line in raw.splitlines():
            row = json.loads(line)
            if row['cik'] not in ciks or row['cik'] in completed:
                raise ValueError('Unexpected/duplicate issuer record')
            if row.get('path') and sha(ROOT / row['path']) != row['sha256']:
                raise ValueError('Changed acquired bytes')
            completed[row['cik']] = row
    source_dir = OUT / 'concepts'
    source_dir.mkdir(exist_ok=True)
    pilot = ROOT / 'data/acquired/sec_eps_sign_diagnostic_20261126'
    cache = {r['cik']: r for r in map(json.loads, (pilot / 'acquisition_journal.jsonl').read_text().splitlines())
             if r['tag'] == TAG and r['status'] == 'acquired'}
    state, failures, last_start = 'running', 0, 0.

    def status():
        counts = Counter(row['status'] for row in completed.values())
        doc = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), pid=os.getpid(),
                   state=state, completed_jobs=len(completed), planned_jobs=len(ciks),
                   counts=dict(counts), strategy_payoffs_scored=False)
        (OUT / 'acquisition_status.json').write_text(json.dumps(doc, indent=2) + '\n')
        print(json.dumps(doc), flush=True)

    status()
    with journal_path.open('a') as journal:
        for cik in ciks:
            if cik in completed:
                continue
            if shutil.disk_usage(OUT).free < 4 * 1024**3:
                state = 'stopped_storage_limit'
                break
            url = f'https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{TAG}.json'
            path = source_dir / f'CIK{cik}_{TAG}.json'
            row = dict(cik=cik, tag=TAG, url=url, at_utc=dt.datetime.now(dt.timezone.utc).isoformat())
            try:
                if cik in cache:
                    old = ROOT / cache[cik]['path']
                    if sha(old) != cache[cik]['sha256']:
                        raise ValueError('Changed diagnostic cache')
                    raw = old.read_bytes()
                    row['provenance'] = 'byte_verified_diagnostic_cache'
                else:
                    time.sleep(max(0, last_start + .5 - time.monotonic()))
                    last_start = time.monotonic()
                    request = Request(url, headers={'User-Agent': AGENT, 'Accept': 'application/json'})
                    with urlopen(request, timeout=30) as response:
                        target = urlparse(response.url)
                        if target.scheme != 'https' or target.hostname != 'data.sec.gov':
                            raise ValueError('Unexpected destination')
                        if 'json' not in response.headers.get('Content-Type', ''):
                            raise ValueError('Unexpected media type')
                        raw = response.read(LIMIT + 1)
                    row['provenance'] = 'official_SEC_concept_API'
                units = validate(raw, cik)
                with path.open('xb') as stream:
                    stream.write(raw)
                row.update(status='acquired', path=str(path.relative_to(ROOT)),
                           bytes=len(raw), sha256=sha(path), unit_fact_counts=units)
                failures = 0
            except HTTPError as error:
                row.update(status='concept_absent' if error.code == 404 else 'source_error', http_status=error.code)
                failures = 0 if error.code == 404 else failures + 1
                if error.code in (403, 429):
                    state = 'stopped_access_denial'
            except (URLError, TimeoutError, ValueError) as error:
                row.update(status='source_error', error_type=type(error).__name__, detail=str(error))
                failures += 1
            journal.write(json.dumps(row, allow_nan=False) + '\n')
            journal.flush()
            os.fsync(journal.fileno())
            completed[cik] = row
            if failures >= 10:
                state = 'stopped_repeated_source_errors'
            if len(completed) % 50 == 0 or state != 'running':
                status()
            if state != 'running':
                break
    if state == 'running':
        state = 'completed_with_source_errors' if any(r['status'] == 'source_error' for r in completed.values()) else 'completed'
    status()


if __name__ == '__main__':
    main()
