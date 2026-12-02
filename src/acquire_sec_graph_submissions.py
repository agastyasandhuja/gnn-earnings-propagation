"""Acquire publication metadata after, and separately from, the EPS source job."""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from sec_filing_history import historical_archives, merge_filing_rows

ROOT = Path(__file__).resolve().parents[1]
CONCEPTS = ROOT / 'data/acquired/sec_graph_earnings_20261126'
CONTROLS = ROOT / 'data/acquired/sec_earnings_industry_controls_20261126'
OUT = ROOT / 'data/acquired/sec_graph_submissions_20261126'
AGENT = 'gnn-earnings-propagation/1.0 academic research source-quality pilot'
BASE = 'https://data.sec.gov/submissions/'
LIMIT = 4 * 1024**2


def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume', action='store_true'); parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    ciks = (CONTROLS / 'combined_issuer_ciks.txt').read_text().splitlines()
    if ciks != sorted(set(ciks)) or not 0 < len(ciks) <= 6000 or not all(re.fullmatch(r'[0-9]{10}', x) and int(x)>0 for x in ciks):
        raise ValueError('Invalid fixed CIK list')
    parent = json.loads((CONCEPTS / 'acquisition_status.json').read_text())
    control_status = CONTROLS / 'acquisition_status.json'
    controls = json.loads(control_status.read_text()) if control_status.exists() else {'state': 'not_started'}
    ready = all(p['state'] in ('completed', 'completed_with_source_errors') for p in (parent, controls))
    if args.dry_run:
        print(json.dumps({'ciks': len(ciks), 'EPS_source_state': parent['state'], 'network_requests_made': 0,
                          'industry_control_source_state': controls['state'], 'stage_ready': ready})); return
    if not ready:
        raise ValueError('Finish both concept acquisitions before starting metadata requests')
    # The caller must additionally verify the parent execution handle is terminal.
    # This source prerequisite is not a claim that a status file proves liveness.
    OUT.mkdir(exist_ok=True); raw_dir = OUT / 'raw'; raw_dir.mkdir(exist_ok=True)
    freeze_path = OUT / 'acquisition_freeze.json'; journal_path = OUT / 'source_journal.jsonl'
    issuer_path = OUT / 'issuer_journal.jsonl'; status_path = OUT / 'acquisition_status.json'
    context = [Path(__file__), ROOT / 'src/sec_filing_history.py',
               ROOT / 'docs/protocol-sec-reported-earnings-filing-history-erratum.md',
               CONCEPTS / 'protocol_freeze.json', CONTROLS / 'protocol_freeze.json',
               CONTROLS / 'combined_issuer_ciks.txt']
    if freeze_path.exists():
        if not args.resume: raise ValueError('Inspect existing execution before an explicit resume')
        frozen = json.loads(freeze_path.read_text())
        for name, digest in frozen['hashes'].items(): assert sha(ROOT / name) == digest
    else:
        if args.resume: raise ValueError('No metadata acquisition to resume')
        frozen = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'ciks': len(ciks),
                  'strategy_payoffs_scored': False, 'hashes': {str(p.relative_to(ROOT)): sha(p) for p in context}}
        freeze_path.write_text(json.dumps(frozen, indent=2) + '\n')
    known = {}; done = {}
    for path, destination, key in ((journal_path, known, 'name'), (issuer_path, done, 'cik')):
        if path.exists():
            for line in path.read_text().splitlines():
                item = json.loads(line); assert item[key] not in destination
                if item.get('path'): assert sha(ROOT / item['path']) == item['sha256']
                destination[item[key]] = item
    state = 'running'; stop = None; consecutive_errors = 0; last_start = 0.; requests = 0
    def save():
        status_path.write_text(json.dumps({'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
          'pid': os.getpid(), 'state': state, 'issuers_completed': len(done), 'issuers_scheduled': len(ciks),
          'source_files_attempted': len(known), 'requests_this_run': requests, 'stop_detail': stop,
          'issuer_history_exceptions': sum(x['status'] != 'complete' for x in done.values()),
          'strategy_payoffs_scored': False}, indent=2) + '\n')
    with journal_path.open('a', encoding='utf-8') as sources, issuer_path.open('a', encoding='utf-8') as issuers:
        def get(name):
            nonlocal state, stop, consecutive_errors, last_start, requests
            if name in known:
                r = known[name]
                return json.loads((ROOT / r['path']).read_text()) if r['status'] == 'acquired' else None
            if not re.fullmatch(r'CIK[0-9]{10}(?:-submissions-[0-9]{1,6})?\.json', name):
                raise ValueError('Unexpected SEC metadata filename')
            url = BASE + name; path = raw_dir / name
            r = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'name': name, 'url': url}
            document = None
            try:
                if path.exists():
                    raw = path.read_bytes(); r['provenance'] = 'validated_existing_local_response'
                else:
                    time.sleep(max(0, last_start + .5 - time.monotonic())); last_start = time.monotonic(); requests += 1
                    with urlopen(Request(url, headers={'User-Agent': AGENT, 'Accept': 'application/json'}), timeout=30) as response:
                        dest = urlparse(response.url)
                        if dest.scheme != 'https' or dest.hostname != 'data.sec.gov': raise ValueError('Unexpected metadata destination')
                        if 'json' not in response.headers.get('Content-Type', ''): raise ValueError('Unexpected metadata media type')
                        raw = response.read(LIMIT + 1)
                    r['provenance'] = 'official_SEC_submissions_API'
                if len(raw) > LIMIT: raise ValueError('Metadata exceeds response bound')
                document = json.loads(raw)
                if not isinstance(document, dict): raise ValueError('Invalid metadata object')
                if not path.exists():
                    with path.open('xb') as stream: stream.write(raw)
                r.update(status='acquired', path=str(path.relative_to(ROOT)), bytes=len(raw), sha256=sha(path))
                consecutive_errors = 0
            except HTTPError as error:
                r.update(status='source_absent' if error.code == 404 else 'source_error', http_status=error.code)
                if error.code in (403, 429): state = 'stopped_access_denial'; stop = 'HTTP '+str(error.code)+'; no access workaround'
                consecutive_errors = 0 if error.code == 404 else consecutive_errors + 1
            except (ValueError, URLError, TimeoutError) as error:
                r.update(status='source_error', error_type=type(error).__name__, detail=str(error)); consecutive_errors += 1
            if consecutive_errors >= 10: state = 'stopped_repeated_source_errors'; stop = 'Ten consecutive metadata failures'
            sources.write(json.dumps(r, sort_keys=True) + '\n'); sources.flush(); os.fsync(sources.fileno()); known[name] = r
            return document if r['status'] == 'acquired' else None
        save()
        try:
            for cik in ciks:
                if cik in done: continue
                r = {'cik': cik, 'at_utc': dt.datetime.now(dt.timezone.utc).isoformat()}
                root_name = 'CIK' + cik + '.json'; document = get(root_name)
                if state != 'running': break
                if document is None: r.update(status='unverified_history', reason='missing_or_failed_root_history')
                else:
                    try:
                        archives = historical_archives(cik, document); blocks = [document['filings']['recent']]; complete = True
                        for archive in archives:
                            block = get(archive['name'])
                            if state != 'running': break
                            if block is None: complete = False
                            else: blocks.append(block)
                        if state != 'running': break
                        if not complete: r.update(status='unverified_history', reason='missing_or_failed_required_archive')
                        else:
                            rows = merge_filing_rows(blocks); target = OUT / ('CIK' + cik + '_filings.json')
                            payload = {'cik': cik, 'filings': rows, 'root_source': root_name, 'required_archives': archives}
                            if target.exists():
                                if json.loads(target.read_text()) != payload: raise ValueError('Existing extracted history differs')
                            else: target.write_text(json.dumps(payload, indent=2) + '\n')
                            r.update(status='complete', original_10q_rows=sum(x['form']=='10-Q' for x in rows),
                                     amendment_rows=sum(x['form']=='10-Q/A' for x in rows), path=str(target.relative_to(ROOT)), sha256=sha(target))
                    except (KeyError, TypeError, ValueError) as error:
                        r.update(status='unverified_history', reason=str(error))
                issuers.write(json.dumps(r, sort_keys=True) + '\n'); issuers.flush(); os.fsync(issuers.fileno()); done[cik] = r
                if len(done) % 25 == 0: save(); print(json.dumps({'state': state, 'issuers': len(done), 'total': len(ciks), 'files': len(known)}), flush=True)
            if state == 'running': state = 'completed_with_history_exceptions' if any(x['status']!='complete' for x in done.values()) else 'completed'
        except KeyboardInterrupt:
            state = 'interrupted'; stop = 'Interrupted; confirm terminal execution before resuming'
        finally:
            save(); print(json.dumps({'state': state, 'issuers': len(done), 'total': len(ciks), 'stop': stop}), flush=True)


if __name__ == '__main__': main()
