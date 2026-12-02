"""Discover candidate earnings documents in the fixed universe; never score EPS."""
import argparse
from collections import Counter
import concurrent.futures
import datetime as dt
import hashlib
import json
from pathlib import Path

if __package__:
    from .acquire_broad_earnings import Archive, literal, write_new
else:
    from acquire_broad_earnings import Archive, literal, write_new

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/acquired/broad_earnings_20261119'
DEST = ROOT / 'data/acquired/broad_forecast_history_20261119'
COMMIT = 'ghfp1qlt8lv4rr4m1u3c9ibhjgc8v7ik'


def read(path):
    return json.loads(path.read_text())


def acquire():
    DEST.mkdir(parents=True,exist_ok=True)
    names = [r['act_symbol'] for r in read(SOURCE/'universe.json')['rows']]
    aliases = read(SOURCE/'issuer_aliases.json')['rows']
    symbols = names+sorted({r['alias'] for r in aliases}-set(names))
    freeze = {'commit':COMMIT,'purpose':'calendar discovery only, no model scoring',
              'protocol_sha256':hashlib.sha256((ROOT/'docs/protocol-broad-forecast-history-inventory.md').read_bytes()).hexdigest(),
              'universe_sha256':hashlib.sha256((SOURCE/'universe.json').read_bytes()).hexdigest(),
              'aliases_sha256':hashlib.sha256((SOURCE/'issuer_aliases.json').read_bytes()).hexdigest(),
              'symbols':symbols}
    write_new(DEST/'freeze.json',freeze)
    def request(chunk):
        clause = ','.join(literal(s,'[A-Z]{1,5}') for s in chunk)
        query = f"SELECT * FROM earnings_calendar AS OF '{COMMIT}' WHERE act_symbol IN ({clause}) AND date>='2021-01-01' AND date<='2026-11-19' ORDER BY act_symbol,date"
        try:
            rows = Archive(DEST/'responses').pages(query)
            return {'symbols':chunk,'query':query,'status':'complete','rows':rows}
        except Exception as error:
            return {'symbols':chunk,'query':query,'status':'query_error','error':f'{type(error).__name__}: {error}'}
    chunks = [symbols[i:i+10] for i in range(0,len(symbols),10)]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for result in pool.map(request,chunks):
            results.append(result)
            print(result['symbols'][0],result['status'],len(result.get('rows',[])),flush=True)
    write_new(DEST/'calendar.json',{'commit':COMMIT,'chunks':results})


def candidate_dates(period, calendars):
    end = dt.date.fromisoformat(period)
    dates = sorted({r['date'] for r in calendars if 0 < (dt.date.fromisoformat(r['date'])-end).days <= 150})
    return dates


def inventory():
    chunks = read(DEST/'calendar.json')['chunks']
    if any(c['status']!='complete' for c in chunks):
        raise ValueError('Calendar queries incomplete; retain errors before inventory')
    names = {r['act_symbol'] for r in read(SOURCE/'universe.json')['rows']}
    aliases = {r['alias']:r['baseline_symbol'] for r in read(SOURCE/'issuer_aliases.json')['rows']}
    calendars = {}
    for chunk in chunks:
        for row in chunk['rows']:
            name = aliases.get(row['act_symbol'],row['act_symbol'])
            if name not in names:
                raise ValueError('Unexpected issuer')
            calendars.setdefault(name,[]).append(row)
    quarters = {}
    for row in read(SOURCE/'baseline_history.json')['rows']+read(SOURCE/'first_seen_quarters.json')['rows']:
        if row['act_symbol'] in names and '2021-01-01'<=row['period_end_date']<='2026-11-19':
            quarters.setdefault((row['act_symbol'],row['period_end_date']),row)
    records=[]
    for (name,period),row in sorted(quarters.items()):
        dates=candidate_dates(period,calendars.get(name,[]))
        event={'ticker':name,'period_end':period,'calendar_candidates':dates,
               'provisional_release_date':dates[0] if dates else None,
               'issuer_quarter_verified':False,'eps_basis_verified':False,
               'first_release_verified':False,'usable_for_forecast_training':False}
        metadata=SOURCE/'issuer_identity'/f'{name}_submissions.json'
        event['metadata_status']='cached' if metadata.exists() else 'missing'
        event['filing_candidates']=[]
        if metadata.exists():
            data=read(metadata); recent=data['filings']['recent']
            event['metadata_sha256']=hashlib.sha256(metadata.read_bytes()).hexdigest()
            if dates:
                day=dt.date.fromisoformat(dates[0])
                for i,form in enumerate(recent['form']):
                    if form!='8-K' or '2.02' not in recent['items'][i].split(',') or recent['reportDate'][i]!=dates[0]:
                        continue
                    if not 0 <= (dt.date.fromisoformat(recent['filingDate'][i])-day).days <= 7:
                        continue
                    accession=recent['accessionNumber'][i];cik=str(int(data['cik']))
                    filing={k:recent[k][i] for k in ['accessionNumber','filingDate','reportDate','acceptanceDateTime','form','items','primaryDocument']}
                    filing['primary_url']=f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-','')}/{filing['primaryDocument']}"
                    event['filing_candidates'].append(filing)
        records.append(event)
    counts=Counter((r['ticker'],r['provisional_release_date']) for r in records if r['provisional_release_date'])
    for row in records:
        row['quarter_release_collision']=bool(row['provisional_release_date'] and counts[(row['ticker'],row['provisional_release_date'])]>1)
    summary={'companies':len(names),'calendar_companies':len(calendars),'calendar_rows':sum(len(c['rows']) for c in chunks),
             'quarter_records':len(records),'with_provisional_date':sum(bool(r['provisional_release_date']) for r in records),
             'with_one_filing_candidate':sum(len(r['filing_candidates'])==1 for r in records),
             'with_multiple_filing_candidates':sum(len(r['filing_candidates'])>1 for r in records),
             'collision_records':sum(r['quarter_release_collision'] for r in records),
             'missing_metadata_companies':sorted({r['ticker'] for r in records if r['metadata_status']=='missing'}),
             'verified_training_records':0,'note':'Discovery only; no EPS losses or returns scored.'}
    write_new(DEST/'inventory.json',{'summary':summary,'rows':records})
    print(json.dumps(summary,indent=2))


def training_queue():
    rows=read(DEST/'inventory.json')['rows']
    targets={}
    for row in read(SOURCE/'issuer_qa_ledger.json')['rows']:
        targets[row['ticker']]=min(targets.get(row['ticker'],row['period_end']),row['period_end'])
    queue=[]
    for ticker,period in sorted(targets.items()):
        queue.extend([r for r in rows if r['ticker']==ticker and r['period_end']<period][-8:])
    result={'rule':'For each of the fixed 21 QA issuers, last8 vendor quarters strictly before its earliest fixed QA target period, retaining missing/collision records without replacement; primary-document review queue, no scored model',
            'companies':len(targets),'records':len(queue),'rows':queue,
            'inventory_sha256':hashlib.sha256((DEST/'inventory.json').read_bytes()).hexdigest()}
    write_new(DEST/'training_document_queue.json',result)
    print('Training document queue:',len(queue),'records; no verified training labels inferred.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['acquire','inventory','queue'])
    args=parser.parse_args()
    {'acquire':acquire,'inventory':inventory,'queue':training_queue}[args.stage]()
