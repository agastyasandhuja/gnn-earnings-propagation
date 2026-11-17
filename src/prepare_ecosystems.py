#!/usr/bin/env python3
"""Split acquired public-source CSVs by universe, retaining source status separately."""
import argparse
import csv
import json
from pathlib import Path


def read(path):
    with path.open(newline='',encoding='utf-8-sig') as f: return list(csv.DictReader(f))


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--research-root',type=Path,default=Path('data/ecosystems')); p.add_argument('--acquired',type=Path,default=Path('data/acquired')); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    if a.output.exists() and any(a.output.iterdir()): p.error('output must be new or empty')
    bundle={'staples':'staples_waste','waste':'staples_waste','healthcare':'health_util','utilities':'health_util'}
    for name,suffix in bundle.items():
        universe={r['ticker'] for r in read(a.research_root/name/'universe.csv')}
        prices=[r for r in read(a.acquired/f'yahoo_{suffix}'/'prices.csv') if r['ticker'] in universe | {'SPY'}]
        events=[r for r in read(a.acquired/f'sec_{suffix}'/'events.csv') if r['ticker'] in universe]
        if name == 'healthcare' and (a.acquired/'sec_health_additions'/'events.csv').exists():
            events += [r for r in read(a.acquired/'sec_health_additions'/'events.csv') if r['ticker'] in universe]
        if name == 'healthcare' and (a.acquired/'yahoo_health_additions'/'prices.csv').exists():
            prices += [r for r in read(a.acquired/'yahoo_health_additions'/'prices.csv') if r['ticker'] in universe and r['ticker'] != 'SPY']
        keys=[(r['ticker'],r['date']) for r in events]
        if len(keys)!=len(set(keys)): raise ValueError(f'{name} contains duplicate ticker-date event candidates; inspect SEC sources')
        out=a.output/name; out.mkdir(parents=True,exist_ok=True)
        for filename,rows,fields in [('prices.csv',prices,['date','ticker','adj_close']),('events.csv',events,['ticker','date','time','period_end','cik','accession','form_url','matched_form','matched_accession','matching_status'])]:
            with (out/filename).open('w',newline='',encoding='utf-8') as f:
                writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows(rows)
        (out/'source_summary.json').write_text(json.dumps({'price_rows':len(prices),'filing_candidates':len(events),'price_tickers':sorted({r['ticker'] for r in prices}), 'event_tickers':sorted({r['ticker'] for r in events}), 'event_type':'unverified fiscal-period-matched SEC Item 2.02 filing date; not confirmed earnings date'},indent=2)+'\n')

if __name__=='__main__': main()
