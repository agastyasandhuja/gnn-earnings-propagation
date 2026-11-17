#!/usr/bin/env python3
"""Download publicly available Yahoo Finance adjusted close series with coverage report."""
import argparse
import csv
import datetime as dt
import json
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


def fetch(ticker,pause):
    time.sleep(pause)
    url='https://query1.finance.yahoo.com/v8/finance/chart/'+quote(ticker,safe='')+'?range=10y&interval=1d'
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json,text/csv,text/html'}),timeout=30) as response:
        data=json.load(response)
    chart=data['chart']
    if chart.get('error') or not chart.get('result'): raise ValueError(str(chart.get('error') or 'empty chart'))
    result=chart['result'][0]
    times=result['timestamp']; prices=result['indicators']['adjclose'][0]['adjclose']
    if len(times)!=len(prices): raise ValueError('timestamp/adjusted-close length mismatch')
    out=[]
    for timestamp,price in zip(times,prices):
        date=dt.datetime.fromtimestamp(timestamp,ZoneInfo('America/New_York')).date().isoformat()
        if '2017-01-01' <= date <= '2026-02-01' and price is not None and price>0:
            out.append({'date':date,'ticker':ticker,'adj_close':price})
    if not out: raise ValueError('no valid adjusted closes')
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--universes',nargs='+',type=Path,required=True); p.add_argument('--output',type=Path,required=True); p.add_argument('--pause',type=float,default=0.3); a=p.parse_args()
    if a.pause < 0.2: p.error('pause must be at least 0.2 seconds')
    if a.output.exists() and any(a.output.iterdir()): p.error('output must be new or empty')
    tickers={'SPY'}
    for path in a.universes:
        with path.open(newline='',encoding='utf-8-sig') as f:
            tickers.update(r['ticker'].strip().upper() for r in csv.DictReader(f))
    a.output.mkdir(parents=True,exist_ok=True); values=[]; status={}
    for ticker in sorted(tickers):
        try:
            rows=fetch(ticker,a.pause); values.extend(rows)
            status[ticker]={'status':'ok','rows':len(rows),'first':rows[0]['date'],'last':rows[-1]['date']}
        except Exception as e:
            status[ticker]={'status':'error','error':str(e)}
    with (a.output/'prices.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['date','ticker','adj_close']); w.writeheader(); w.writerows(values)
    (a.output/'status.json').write_text(json.dumps(status,indent=2)+'\n')
    print(f"Yahoo: {sum(s['status']=='ok' for s in status.values())}/{len(tickers)} tickers available; inspect status.json.")

if __name__=='__main__': main()
