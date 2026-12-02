"""Monthly structure-availability QA. No holding-period profits or cost tuning."""
import datetime as dt
import json
import math
from pathlib import Path
import re
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/options_extended_feasibility_20261119'


def positive(value):
    return value is not None and math.isfinite(value) and value > 0


def size_pair(value):
    match = re.fullmatch(r'\s*(\d+)\s*x\s*(\d+)\s*', value or '')
    return tuple(int(x) for x in match.groups()) if match else None


def eligible(row):
    for side in ('C', 'P'):
        bid, ask, iv = [row[f'[{side}_{field}]'] for field in ('BID', 'ASK', 'IV')]
        sizes = size_pair(row[f'[{side}_SIZE]'])
        if not all(positive(x) for x in (bid, ask, iv)) or bid > ask or not sizes or min(sizes) <= 0:
            return False
    return positive(row['[UNDERLYING_LAST]']) and positive(row['[STRIKE]'])


def rows(query, parameters, connection):
    result = connection.execute(query, parameters)
    fields = [d[0] for d in result.description]
    return [dict(zip(fields, r)) for r in result.fetchall()]


def probe():
    raw = json.loads((ROOT / 'data/acquired/etf_history_20261119/SPY.json').read_text())['chart']['result'][0]
    calendar = [dt.datetime.fromtimestamp(t, dt.timezone.utc).date().isoformat() for t in raw['timestamp']]
    c = duckdb.connect()
    c.execute("SET memory_limit='512MB'")
    c.execute('SET threads=2')
    c.execute('SET autoinstall_known_extensions=false')
    c.execute('SET autoload_known_extensions=false')
    results = []
    for year in range(2010, 2024):
        # Jan-Nov is a structural control profile so all 21-session exits remain
        # within each annual file, not a seasonality or return-based selection.
        selections = [next(d for d in calendar if d.startswith(f'{year}-{m:02d}')) for m in range(1, 12)]
        file = str(DATA / 'parquet' / f'spy_eod_{year}.parquet')
        source = rows('SELECT * FROM read_parquet(?) WHERE "[QUOTE_DATE]" IN (SELECT unnest(?))', [file, selections], c)
        events = []
        for day in selections:
            j = calendar.index(day)
            event = {'selection': day, 'entry': calendar[j+2], 'exit': calendar[j+23]}
            candidates = []
            for row in source:
                if row['[QUOTE_DATE]'] != day:
                    continue
                dte = (dt.date.fromisoformat(row['[EXPIRE_DATE]'])-dt.date.fromisoformat(day)).days
                if 45 <= dte <= 75 and eligible(row):
                    candidates.append((abs(dte-60), abs(row['[STRIKE]']-row['[UNDERLYING_LAST]']),
                                       row['[EXPIRE_DATE]'], row['[STRIKE]']))
            if not candidates:
                event['status'] = 'selection_absent' if not any(r['[QUOTE_DATE]'] == day for r in source) else 'no_eligible_pair'
            else:
                key = min(candidates)
                event.update(status='selected', expiry=key[2], strike=key[3])
            events.append(event)
        dates_needed = sorted({d for e in events if e['status'] == 'selected'
                               for d in calendar[calendar.index(e['entry']):calendar.index(e['exit'])+1]})
        future_rows = rows('''SELECT "[QUOTE_DATE]", "[EXPIRE_DATE]", "[STRIKE]", "[C_BID]", "[C_ASK]", "[P_BID]", "[P_ASK]", "[C_SIZE]", "[P_SIZE]"
                              FROM read_parquet(?) WHERE "[QUOTE_DATE]" IN (SELECT unnest(?))''', [file, dates_needed], c)
        mapping = {}
        for row in future_rows:
            key = (row['[QUOTE_DATE]'], row['[EXPIRE_DATE]'], row['[STRIKE]'])
            if key in mapping:
                raise ValueError('Duplicate source contract key')
            mapping[key] = row
        for event in events:
            if event['status'] != 'selected':
                continue
            event['unknown_bid_mark_days'] = []
            for day in calendar[calendar.index(event['entry']):calendar.index(event['exit'])+1]:
                row = mapping.get((day, event['expiry'], event['strike']))
                good_bid = row is not None and all(positive(row[f'[{s}_BID]']) for s in ('C', 'P'))
                if not good_bid:
                    event['unknown_bid_mark_days'].append(day)
                if day == event['entry']:
                    event['entry_both_sided_quotes_and_sizes'] = bool(row and all(
                        positive(row[f'[{s}_BID]']) and positive(row[f'[{s}_ASK]']) and row[f'[{s}_BID]'] <= row[f'[{s}_ASK]']
                        and size_pair(row[f'[{s}_SIZE]']) and min(size_pair(row[f'[{s}_SIZE]'])) > 0 for s in ('C', 'P')))
                if day == event['exit']:
                    event['exit_both_positive_bids'] = good_bid
            if event['exit'] >= event['expiry']:
                raise ValueError('Control reaches expiry')
        results.extend(events)
        print(year, 'selected', sum(e['status'] == 'selected' for e in events),
              'exit_unknown', sum(e.get('exit_both_positive_bids') is False for e in events), flush=True)
    return {'purpose': 'structural Jan-Nov monthly controls only; no option profits inspected',
            'profile': '45-75d expiry nearest60; ATM; positive provider IV and quote sizes; entry+2 sessions, exit+21 after entry',
            'opportunities': len(results), 'selected': sum(e['status'] == 'selected' for e in results),
            'missing_selection': sum(e['status'] == 'selection_absent' for e in results),
            'no_eligible_pair': sum(e['status'] == 'no_eligible_pair' for e in results),
            'entry_unusable': sum(e.get('entry_both_sided_quotes_and_sizes') is False for e in results),
            'exit_unresolved': sum(e.get('exit_both_positive_bids') is False for e in results),
            'controls': results, 'not_an_execution_proof': True}


if __name__ == '__main__':
    result = probe()
    (DATA / 'monthly_contract_continuity.json').write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != 'controls'}, indent=2))
