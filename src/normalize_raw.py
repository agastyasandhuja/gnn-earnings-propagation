#!/usr/bin/env python3
"""Normalize recovered Revere and CRSP exports without asserting disclosure timing."""
import argparse
import csv
import datetime as dt
import json
from collections import Counter
from pathlib import Path


def read(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def write(path, rows, columns):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        w.writeheader(); w.writerows(rows)


def normalize_revere(rows, universe):
    out, counts = [], Counter(input_rows=len(rows))
    for r in rows:
        raw_source = r['source_ticker'].strip().upper()
        raw_target = r['target_ticker'].strip().upper()
        def entity(ticker, name):
            if ticker == '2330' and name.strip() == 'Taiwan Semiconductor Manufacturing Co., Ltd.': return 'TSM'
            if not ticker and name.strip() == 'Marvell Technology Group Ltd.' and '2000-06-27' <= r['start_'] <= '2021-04-20': return 'MRVL'
            return ticker
        source = entity(raw_source, r['source_name'])
        target = entity(raw_target, r['target_name'])
        relation = r['rel_type'].strip().upper()
        if relation not in ('CUSTOMER', 'SUPPLIER'):
            counts['other_relationship'] += 1; continue
        if source not in universe or target not in universe or source == target:
            counts['outside_exact_universe'] += 1; continue
        supplier, customer = (source, target) if relation == 'CUSTOMER' else (target, source)
        out.append({'supplier':supplier, 'customer':customer, 'start_date':r['start_'],
                    'end_date':r['end_'], 'available_date':'', 'source_ticker':source,
                    'target_ticker':target, 'raw_source_ticker':raw_source, 'raw_target_ticker':raw_target, 'source_name':r['source_name'], 'target_name':r['target_name'], 'relation':relation,
                    'revenue_percent':r['revenue_percent'], 'availability_status':'unknown'})
    counts['in_universe_directed_rows'] = len(out)
    return out, dict(counts)


def normalize_crsp(rows, mappings):
    # The named period maps a PERMNO to a ticker. GVKEY links are intentionally not used.
    ticker_by_permno = {}
    for r in mappings:
        p, t = str(r['permno']).strip(), r['ticker'].strip().upper()
        if p in ticker_by_permno and ticker_by_permno[p] != t:
            raise ValueError(f'ambiguous PERMNO mapping: {p}')
        ticker_by_permno[p] = t
    ticker_by_permno['84398'] = 'SPY'
    daily = {}
    counts = Counter(input_rows=len(rows))
    for r in rows:
        date = r['date']; dt.date.fromisoformat(date)
        permno = str(r['permno']).strip()
        ticker = ticker_by_permno.get(permno)
        if ticker is None:
            counts['unmapped'] += 1; continue
        try: ret = float(r['ret'])
        except (ValueError, TypeError):
            counts['missing_return'] += 1; continue
        if not -1 < ret < float('inf'):
            raise ValueError(f'invalid or terminal return for {permno} {date}: {ret}')
        key = (date,ticker)
        if key in daily: raise ValueError(f'duplicate mapped daily return {key}')
        daily[key] = ret
    spy_dates = {d for d,t in daily if t == 'SPY'}
    other_dates = {d for d,t in daily if t != 'SPY'}
    if other_dates - spy_dates:
        raise ValueError('SPY return missing for dates with observed firm returns; supply complete SPY or a separately validated calendar')
    # Index resumption after a missing return is safe only for windows with complete
    # session observations; the analysis enforces this using the SPY calendar.
    values = {}; out = []
    for (date,ticker), ret in sorted(daily.items()):
        values[ticker] = values.get(ticker,1.0) * (1+ret)
        out.append({'date':date,'ticker':ticker,'adj_close':values[ticker]})
    counts['mapped_returns'] = len(out)
    return out, dict(counts)


def normalize_fundq(rows, mappings):
    by_gvkey = {}
    for r in mappings:
        g = str(r['gvkey']).strip().zfill(6); t = r['ticker'].strip().upper()
        if g in by_gvkey and by_gvkey[g] != t:
            raise ValueError(f'ambiguous GVKEY mapping: {g}')
        by_gvkey[g] = t
    counts = Counter(input_rows=len(rows)); seen=set(); out=[]
    for r in rows:
        ticker = by_gvkey.get(str(r['gvkey']).strip().zfill(6))
        if not ticker or not r['rdq']:
            counts['unmapped_or_missing_rdq'] += 1; continue
        date = dt.date.fromisoformat(r['rdq']).isoformat()
        if (ticker,date) in seen:
            counts['duplicate_ticker_date'] += 1; continue
        seen.add((ticker,date)); out.append({'ticker':ticker,'date':date,'time':'RDQ'})
    counts['events'] = len(out)
    return out,dict(counts)


def main():
    p=argparse.ArgumentParser(); p.add_argument('--revere',required=True); p.add_argument('--id-map',required=True); p.add_argument('--universe',required=True); p.add_argument('--crsp'); p.add_argument('--fundq'); p.add_argument('--output',default='data/normalized'); a=p.parse_args()
    out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    universe={r['ticker'].strip().upper() for r in read(a.universe)}
    mappings=read(a.id_map)
    write(out/'id_map.csv',mappings,['permno','ticker','comnam','namedt','nameenddt','gvkey','linktype','linkprim','linkdt','linkenddt'])
    edges, counts=normalize_revere(read(a.revere),universe)
    write(out/'revere_edges.csv',edges,['supplier','customer','start_date','end_date','available_date','source_ticker','target_ticker','raw_source_ticker','raw_target_ticker','source_name','target_name','relation','revenue_percent','availability_status'])
    report={'revere':counts,'caution':'NVDA-centered export, includes reviewed TSMC and historical Marvell aliases; other aliases unreviewed, not full universe graph; availability unknown.'}
    if a.crsp:
        prices,c=normalize_crsp(read(a.crsp),mappings)
        write(out/'prices_from_crsp.csv',prices,['date','ticker','adj_close']); report['crsp']=c
    if a.fundq:
        events,c=normalize_fundq(read(a.fundq),mappings)
        write(out/'events_from_fundq.csv',events,['ticker','date','time']); report['fundq']=c
    (out/'normalization_report.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__ == '__main__': main()
