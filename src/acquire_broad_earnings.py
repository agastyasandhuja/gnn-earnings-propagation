"""Acquire a past-covered earnings sample without downloading stock returns.

Only fixed, public, read-only DoltHub queries are supported. Responses are
cached by SHA-256; truncated/error responses never become complete datasets.
Commit time is an observation proxy, not independently verified release time.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = 'https://www.dolthub.com/api/v1alpha1/post-no-preference/earnings/master'
PAGE = 200


def literal(value, pattern):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError('invalid fixed query value')
    return "'" + value + "'"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('archive requests may not redirect')


class Archive:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_3
        self.opener = urllib.request.build_opener(
            NoRedirect(), urllib.request.HTTPSHandler(context=context))

    def query(self, sql):
        key = hashlib.sha256(sql.encode()).hexdigest()
        cache = self.directory / (key + '.json')
        if cache.exists():
            record = json.loads(cache.read_text())
            if record['sql_query'] != sql:
                raise ValueError('cache query mismatch')
            result = record['response']
        else:
            url = BASE + '?' + urllib.parse.urlencode({'q': sql})
            request = urllib.request.Request(url, headers={
                'User-Agent': 'UMass academic earnings research',
                'Accept': 'application/json'})
            for attempt in range(2):
                try:
                    with self.opener.open(request, timeout=60) as response:
                        raw = response.read(8_000_001)
                    break
                except urllib.error.HTTPError:
                    # Do not rotate endpoints or blindly retry access/rate limits.
                    raise
                except (TimeoutError, urllib.error.URLError):
                    if attempt:
                        raise
                    time.sleep(1)
            if len(raw) > 8_000_000:
                raise ValueError('oversized archive response')
            result = json.loads(raw)
            record = {'sql_query': sql, 'url': url,
                      'retrieved_utc': dt.datetime.now(dt.timezone.utc).isoformat(),
                      'response': result}
            # Failed queries remain evidence, but may be retried explicitly.
            suffix = '' if result.get('query_execution_status') == 'Success' else '.failed'
            destination = self.directory / (key + suffix + '.json')
            if not destination.exists():
                with destination.open('x') as stream:
                    json.dump(record, stream, indent=2)
                    stream.write('\n')
        if result.get('query_execution_status') != 'Success':
            raise ValueError('incomplete archive query: ' + str(result.get('query_execution_message')))
        if not isinstance(result.get('rows'), list):
            raise ValueError('archive response has no row array')
        return result['rows']

    def pages(self, sql):
        rows = []
        for offset in range(0, 100_000, PAGE):
            page = self.query(sql + f' LIMIT {PAGE} OFFSET {offset}')
            if len(page) > PAGE:
                raise ValueError('server ignored pagination')
            rows.extend(page)
            if len(page) < PAGE:
                return rows
        raise ValueError('pagination bound exceeded; incomplete data')


def choose_candidates(rows, excluded):
    tickers = {r['act_symbol'] for r in rows
               if re.fullmatch('[A-Z]{1,5}', r['act_symbol'])
               and r['act_symbol'] not in excluded}
    return sorted(tickers, key=lambda x: (hashlib.sha256(
        ('broad-pead-v1:' + x).encode()).hexdigest(), x))


def ready(row):
    return row.get('reported') is not None and row.get('estimate') is not None


def new_observations(baseline, changes, aliases=None):
    """First complete quarterly row only; later revisions never create events."""
    aliases = aliases or {}
    seen = {(aliases.get(r['act_symbol'],r['act_symbol']), r['period_end_date'])
            for r in baseline if ready(r)}
    events = []
    for change in sorted(changes, key=lambda x: (x['observed_utc'], x['commit'])):
        row = change['row']
        if row['diff_type'] == 'removed':
            continue
        raw_symbol = row['to_act_symbol']
        actual = {'act_symbol': aliases.get(raw_symbol,raw_symbol),
                  'source_symbol': raw_symbol,
                  'period_end_date': row['to_period_end_date'],
                  'reported': row['to_reported'], 'estimate': row['to_estimate']}
        key = (actual['act_symbol'], actual['period_end_date'])
        if key in seen or not ready(actual):
            continue
        seen.add(key)
        events.append({**actual, 'observed_utc': change['observed_utc'],
                       'commit': change['commit'], 'diff_type': row['diff_type']})
    return events


def write_new(path, value):
    payload = json.dumps(value, indent=2) + '\n'
    if path.exists():
        if path.read_text() != payload:
            raise ValueError(f'refusing to overwrite a different frozen artifact: {path}')
        return
    with path.open('x') as stream:
        stream.write(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['universe', 'observations'])
    parser.add_argument('--directory', type=Path, required=True)
    args = parser.parse_args()
    directory = args.directory
    plan = json.loads((directory / 'acquisition_plan.json').read_text())
    commit = literal(plan['baseline_commit'], '[0-9a-v]{32}')
    snapshot = literal(plan['baseline_snapshot_date'], r'\d{4}-\d{2}-\d{2}')
    archive = Archive(directory / 'responses')
    if args.stage == 'universe':
        coverage = archive.pages(
            f'SELECT act_symbol,`count` FROM eps_estimate AS OF {commit} '
            f"WHERE date={snapshot} AND period='Current Quarter' AND `count`>=3 ORDER BY act_symbol")
        candidates = choose_candidates(coverage, set(plan['excluded_symbols']))
        all_history = []
        selected = []
        rejected = []
        # Keep historical primary-key filters small; the public SQL engine can
        # time out on wide IN clauses even for an otherwise small result set.
        for start in range(0, len(candidates), 10):
            chunk = candidates[start:start+10]
            clause = ','.join(literal(x, '[A-Z]{1,5}') for x in chunk)
            history = archive.pages(
                f'SELECT * FROM eps_history AS OF {commit} WHERE act_symbol IN ({clause}) '
                'ORDER BY act_symbol,period_end_date')
            all_history.extend(history)
            for ticker in chunk:
                count = sum(1 for r in history if r['act_symbol'] == ticker and ready(r)
                            and '2021-01-01' <= r['period_end_date'] < '2024-10-01')
                target = selected if count >= 8 else rejected
                target.append({'act_symbol': ticker, 'n_prior': count})
            print(f'Checked {start+len(chunk)} baseline candidates; '
                  f'{len(selected)} meet prior-history criteria.', flush=True)
            if len(selected) >= plan['universe_size']:
                break
        if len(selected) < plan['universe_size']:
            raise ValueError('insufficient baseline-covered companies; no universe replacement')
        selected = selected[:plan['universe_size']]
        symbols = {x['act_symbol'] for x in selected}
        write_new(directory / 'universe.json', {'baseline_commit': plan['baseline_commit'],
                  'selection_sha256': hashlib.sha256((directory/'acquisition_plan.json').read_bytes()).hexdigest(),
                  'hash': 'SHA-256 of broad-pead-v1: plus ticker',
                  'rows': selected, 'rejected_for_insufficient_prior_history': rejected})
        write_new(directory / 'baseline_history.json',
                  {'rows': [x for x in all_history if x['act_symbol'] in symbols]})
        print(f'Frozen {len(selected)} companies, selected exclusively using baseline coverage.', flush=True)
        return
    universe = json.loads((directory / 'universe.json').read_text())
    symbols = [r['act_symbol'] for r in universe['rows']]
    alias_path = directory / 'issuer_aliases.json'
    alias_rows = json.loads(alias_path.read_text())['rows'] if alias_path.exists() else []
    aliases = {}
    for row in alias_rows:
        if row['baseline_symbol'] not in symbols:
            raise ValueError('alias does not belong to frozen universe')
        literal(row['alias'],'[A-Z]{1,5}')
        if row['alias'] in aliases or row['alias'] in symbols:
            raise ValueError('ambiguous issuer alias')
        aliases[row['alias']] = row['baseline_symbol']
    clause = ','.join(literal(x, '[A-Z]{1,5}') for x in symbols+sorted(aliases))
    logs = json.loads((directory / 'commit_log_merged.json').read_text())['rows']
    baseline_time = plan['baseline_commit_utc']
    updates = sorted([x for x in logs if x['message'].startswith('eps_history ')
                      and baseline_time < x['date'] <= '2026-11-19 23:59:59'], key=lambda x: x['date'])
    changes = []
    previous = plan['baseline_commit']
    for index, update in enumerate(updates):
        current = literal(update['commit_hash'], '[0-9a-v]{32}')
        prior = literal(previous, '[0-9a-v]{32}')
        prefix = ('SELECT to_act_symbol,to_period_end_date,to_reported,to_estimate,'
                  'from_act_symbol,from_period_end_date,from_reported,from_estimate,diff_type '
                  f'FROM dolt_commit_diff_eps_history WHERE from_commit={prior} AND to_commit={current} ')
        ordering = ' ORDER BY to_act_symbol,to_period_end_date,from_act_symbol,from_period_end_date'
        original = prefix + f'AND (to_act_symbol IN ({clause}) OR from_act_symbol IN ({clause}))' + ordering
        first_page = hashlib.sha256((original + f' LIMIT {PAGE} OFFSET 0').encode()).hexdigest()+'.json'
        if (archive.directory/first_page).exists():
            rows = archive.pages(original)
        else:
            # Some server versions mishandle commit predicates on the system
            # table. The documented table function pins both revisions as
            # literal arguments and preserves the same added/modified rows.
            # Removed rows cannot create observations and are intentionally
            # absent from this separately cached query, never fabricated.
            fields = ('SELECT to_act_symbol,to_period_end_date,to_reported,to_estimate,'
                      'from_act_symbol,from_period_end_date,from_reported,from_estimate,diff_type ')
            rows = archive.pages(fields + f"FROM DOLT_DIFF({prior},{current},'eps_history') " +
                                 f'WHERE to_act_symbol IN ({clause})' + ordering)
        changes.extend({'observed_utc': update['date'], 'commit': update['commit_hash'], 'row': row}
                       for row in rows)
        previous = update['commit_hash']
        print(f'Immutable update {index+1}/{len(updates)} cached; {len(rows)} changed rows.', flush=True)
    baseline = json.loads((directory / 'baseline_history.json').read_text())['rows']
    events = new_observations(baseline, changes, aliases)
    write_new(directory / 'first_seen_quarters.json', {'rows': events,
              'issuer_aliases_sha256': hashlib.sha256(alias_path.read_bytes()).hexdigest() if alias_path.exists() else None,
              'method': 'First complete reported/estimate row observed in successive immutable eps_history commits. '
              'Cached system-table diffs or equivalent DOLT_DIFF table-function non-removal rows; deletions never create events. '
              'Acquisition does not inspect returns; commit time is observation proxy, not verified release clock.'})
    print(f'Collected {len(events)} first-observed quarters without inspecting stock returns.')


if __name__ == '__main__':
    main()
