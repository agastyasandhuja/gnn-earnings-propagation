#!/usr/bin/env python3
"""Download public SEC submissions and identify dated, unverified quarterly-release proxies."""
import argparse
import csv
import datetime as dt
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

BASE='https://data.sec.gov/submissions/'
MAP='https://www.sec.gov/files/company_tickers.json'


def fetch(url, agent, pause):
    if not url.startswith(BASE) and url != MAP:
        raise ValueError('SEC official submission URLs only')
    time.sleep(pause)
    with urlopen(Request(url,headers={'User-Agent':agent,'Accept':'application/json'}),timeout=30) as response:
        return json.load(response)


def rows(block):
    keys=('form','filingDate','reportDate','accessionNumber','items')
    return [{k:(block.get(k,[])[i] if i < len(block.get(k,[])) else '') for k in keys} for i in range(len(block.get('form',[])))]


def select_events(records, ticker, cik):
    # Retrospective 10-Q/K period matching defines a candidate, not proof that
    # the 8-K contains the issuer's regular earnings release.
    quarters=[r for r in records if r['form'] in ('10-Q','10-K') and r['reportDate'] and r['filingDate']]
    candidates=[r for r in records if r['form']=='8-K' and '2.02' in r['items'] and r['filingDate']]
    matched=[]
    for r in candidates:
        filed=dt.date.fromisoformat(r['filingDate'])
        eligible=[q for q in quarters if 0 <= (filed-dt.date.fromisoformat(q['reportDate'])).days <= 120 and filed <= dt.date.fromisoformat(q['filingDate'])]
        if not eligible: continue
        q=max(eligible,key=lambda x:x['reportDate'])
        matched.append((q['reportDate'],r,q))
    # First eligible filing per fiscal period; dates are filing-date proxies.
    unique={}
    for period,r,q in sorted(matched,key=lambda x:(x[1]['filingDate'],x[1]['accessionNumber'])):
        unique.setdefault(period,(r,q))
    out=[]
    for period,(r,q) in sorted(unique.items()):
        if '2018-01-01' <= r['filingDate'] <= '2025-12-31':
            out.append({'ticker':ticker,'date':r['filingDate'],'time':'RDQ','period_end':period,'cik':cik,
                        'accession':r['accessionNumber'],'form_url':f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{r['accessionNumber'].replace('-','')}/",
                        'matched_form':q['form'],'matched_accession':q['accessionNumber'],
                        'matching_status':'candidate_2.02_filing_date_not_verified_release'})
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--universes',nargs='+',type=Path,required=True); p.add_argument('--output',type=Path,required=True); p.add_argument('--user-agent',required=True); p.add_argument('--pause',type=float,default=0.25); a=p.parse_args()
    if a.pause < 0.2: p.error('pause must be at least 0.2 seconds')
    if a.output.exists() and any(a.output.iterdir()): p.error('output must be new or empty')
    universe={}
    for path in a.universes:
        with path.open(newline='',encoding='utf-8-sig') as f:
            for r in csv.DictReader(f): universe[r['ticker']]=r.get('name','')
    listings=fetch(MAP,a.user_agent,a.pause)
    ticker_cik={r['ticker'].upper():str(r['cik_str']).zfill(10) for r in listings.values()}
    a.output.mkdir(parents=True,exist_ok=True); all_events=[]; status={}
    for ticker in sorted(universe):
        cik=ticker_cik.get(ticker.upper())
        if not cik:
            status[ticker]={'status':'no_current_sec_ticker_mapping'}; continue
        try:
            data=fetch(BASE+'CIK'+cik+'.json',a.user_agent,a.pause)
            records=rows(data['filings']['recent'])
            for archive in data['filings'].get('files',[]):
                if archive.get('filingTo','') >= '2018-01-01':
                    records.extend(rows(fetch(BASE+archive['name'],a.user_agent,a.pause)))
            events=select_events(records,ticker,cik); all_events.extend(events)
            status[ticker]={'status':'ok','events':len(events),'submission_records':len(records)}
        except Exception as e:
            status[ticker]={'status':'error','error':str(e)}
    fields=['ticker','date','time','period_end','cik','accession','form_url','matched_form','matched_accession','matching_status']
    with (a.output/'events.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(all_events)
    (a.output/'status.json').write_text(json.dumps(status,indent=2)+'\n')
    print(f'Wrote {len(all_events)} unverified 8-K candidates. Review source filings before interpreting results.')

if __name__=='__main__': main()
