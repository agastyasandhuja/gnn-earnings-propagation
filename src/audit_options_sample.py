"""Independently check a public quote sample; never execute bundled source code."""
import csv
import datetime as dt
import hashlib
import io
import json
import math
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'data/acquired/options_sample_2022H2'
MEMBER = re.compile(r'day_by_date/2022-\d{2}-\d{2}_options\.csv')


def audit():
    archive = FOLDER / 'options_sample_2022H2.zip'
    with archive.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    acquired = json.loads((FOLDER / 'download_manifest.json').read_text())
    if digest != acquired['sha256']:
        raise ValueError('Acquisition hash differs')
    stock = json.loads((ROOT / 'data/acquired/etf_history_20261119/SPY.json').read_text())['chart']['result'][0]
    calendar = [dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat() for t in stock['timestamp']]
    expected = [d for d in calendar if '2022-07-01' <= d <= '2022-12-30']
    # First session of each July-November month; select at close, check entry the
    # next session and the identical contracts 21 further sessions later. QA only.
    control_dates = [next(d for d in expected if d.startswith(f'2022-{m:02d}')) for m in range(7, 12)]
    schedule = [(d, expected[expected.index(d)+1], expected[expected.index(d)+22]) for d in control_dates]
    need = {d for triple in schedule for d in triple}
    snapshots, checks, header = {}, [], None
    with zipfile.ZipFile(archive) as z:
        members = z.infolist()
        if len({i.filename for i in members}) != len(members):
            raise ValueError('Duplicate archive member')
        if sum(i.file_size for i in members) > 1_000_000_000:
            raise ValueError('Unexpected uncompressed size')
        manifest = json.loads(z.read('day_by_date/manifest.json'))
        records = manifest['files']
        by_name = {r['name']: r for r in records}
        if len(by_name) != len(records):
            raise ValueError('Duplicate manifest record')
        actual = sorted(i.filename for i in members if MEMBER.fullmatch(i.filename))
        wanted = [f'day_by_date/{d}_options.csv' for d in expected]
        if actual != wanted or len(records) != len(wanted):
            raise ValueError('File set differs from independently cached trading calendar')
        for number, name in enumerate(actual):
            info = z.getinfo(name)
            if info.file_size > 15_000_000:
                raise ValueError('Oversized daily file')
            raw = z.read(name)
            record = by_name[name.split('/')[-1]]
            if len(raw) != record['bytes'] or hashlib.sha256(raw).hexdigest() != record['sha256']:
                raise ValueError('Daily checksum/size differs: ' + name)
            reader = csv.reader(io.StringIO(raw.decode('utf-8-sig')))
            fields = next(reader)
            if len(fields) != 34 or (header is not None and fields != header):
                raise ValueError('Unexpected header')
            header = fields
            day = name.split('/')[-1][:10]
            rows = 0
            selected = {}
            for values in reader:
                if len(values) != len(header):
                    raise ValueError('Malformed CSV row')
                rows += 1
                if day in need:
                    row = dict(zip(header, values))
                    if row['underlying'] in ('SPY', 'KO'):
                        if row['quote_date'] != day or row['contract'] in selected:
                            raise ValueError('Wrong date or duplicate contract')
                        selected[row['contract']] = row
            if rows != record['rows']:
                raise ValueError('Row count differs')
            if day in need:
                snapshots[day] = selected
            checks.append({'date': day, 'rows': rows, 'sha256': record['sha256']})
            if (number+1) % 25 == 0:
                print(f'checked {number+1}/{len(actual)} daily files', flush=True)
    controls = []
    for selection, entry, exit_day in schedule:
        for symbol in ('SPY', 'KO'):
            pairs = {}
            for row in snapshots[selection].values():
                dte = (dt.date.fromisoformat(row['expiration'])-dt.date.fromisoformat(selection)).days
                if row['underlying'] == symbol and 50 <= dte <= 65 and row['style'] == 'A':
                    pairs.setdefault((row['expiration'], float(row['strike'])), {})[row['type']] = row
            choices = [(key, legs) for key, legs in pairs.items() if set(legs) == {'call', 'put'}]
            if not choices:
                controls.append({'selection_date': selection, 'underlying': symbol,
                                 'status': 'no_50_65_day_paired_contracts', 'observations': []})
                continue
            key, legs = min(choices, key=lambda kv: (
                abs((dt.date.fromisoformat(kv[0][0])-dt.date.fromisoformat(selection)).days-56),
                abs(kv[0][1]-float(kv[1]['call']['underlying_close'])), kv[0]))
            contracts = [legs[t]['contract'] for t in ('call', 'put')]
            states = []
            for day in (entry, exit_day):
                present = [snapshots[day].get(c) for c in contracts]
                usable = []
                for row in present:
                    good = False
                    if row and row['bid'] and row['ask']:
                        bid, ask = float(row['bid']), float(row['ask'])
                        good = math.isfinite(bid) and math.isfinite(ask) and 0 < bid <= ask
                    usable.append(good)
                states.append({'date': day, 'both_contracts_present': all(present),
                               'both_positive_ordered_bid_ask': all(usable),
                               'both_quote_times_present': all(r and r['quote_time'] for r in present)})
            controls.append({'selection_date': selection, 'underlying': symbol, 'contracts': contracts,
                             'status': 'selected', 'expiration': key[0], 'strike': key[1], 'observations': states})
    if sum(c['rows'] for c in checks) != manifest['rows_total']:
        raise ValueError('Total row count differs')
    return {'source': 'HistoricalData.net public 2022H2 sample', 'archive_sha256': digest,
            'purpose': 'integrity and fixed contract continuity QA only; no trading performance evaluated',
            'daily_files': len(checks), 'rows': sum(c['rows'] for c in checks), 'file_checks': checks,
            'controls': controls, 'limitation': 'Hashes establish agreement with publisher bytes, not independent quote truth; archive quote timestamps are absent.'}


if __name__ == '__main__':
    result = audit()
    (FOLDER / 'independent_source_audit.json').write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != 'file_checks'}, indent=2))
