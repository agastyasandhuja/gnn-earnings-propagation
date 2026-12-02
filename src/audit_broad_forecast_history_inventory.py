"""Independent local checks of discovery inventory; no EPS or return scoring."""
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data/acquired/broad_earnings_20261119'
DEST=ROOT/'data/acquired/broad_forecast_history_20261119'


def read(path):
    return json.loads(path.read_text())


def audit():
    freeze=read(DEST/'freeze.json')
    assert freeze['protocol_sha256']==hashlib.sha256((ROOT/'docs/protocol-broad-forecast-history-inventory.md').read_bytes()).hexdigest()
    assert freeze['universe_sha256']==hashlib.sha256((SOURCE/'universe.json').read_bytes()).hexdigest()
    assert freeze['aliases_sha256']==hashlib.sha256((SOURCE/'issuer_aliases.json').read_bytes()).hexdigest()
    aliases={r['alias']:r['baseline_symbol'] for r in read(SOURCE/'issuer_aliases.json')['rows']}
    calendar=[]
    chunks=read(DEST/'calendar.json')['chunks']
    for chunk in chunks:
        assert chunk['status']=='complete'
        recovered=[]
        for offset in range(0,100000,200):
            sql=chunk['query']+f' LIMIT 200 OFFSET {offset}'
            record=read(DEST/'responses'/(hashlib.sha256(sql.encode()).hexdigest()+'.json'))
            assert record['sql_query']==sql and record['response']['query_execution_status']=='Success'
            page=record['response']['rows'];assert len(page)<=200
            recovered.extend(page)
            if len(page)<200:
                break
        else:
            raise ValueError('No complete final page')
        assert recovered==chunk['rows']
        assert all(r['act_symbol'] in chunk['symbols'] and '2021-01-01'<=r['date']<='2026-11-19' for r in recovered)
        assert f"AS OF '{freeze['commit']}'" in chunk['query']
        calendar.extend(recovered)
    names={r['act_symbol'] for r in read(SOURCE/'universe.json')['rows']}
    expected={}
    for row in read(SOURCE/'baseline_history.json')['rows']+read(SOURCE/'first_seen_quarters.json')['rows']:
        if row['act_symbol'] in names and '2021-01-01'<=row['period_end_date']<='2026-11-19':
            expected.setdefault((row['act_symbol'],row['period_end_date']),row)
    inventory=read(DEST/'inventory.json');rows=inventory['rows']
    assert {(r['ticker'],r['period_end']) for r in rows}==set(expected)
    assert len(rows)==len(expected)
    collisions=Counter((r['ticker'],r['provisional_release_date']) for r in rows if r['provisional_release_date'])
    for row in rows:
        period=dt.date.fromisoformat(row['period_end'])
        candidates=sorted({r['date'] for r in calendar if aliases.get(r['act_symbol'],r['act_symbol'])==row['ticker']
                           and 1 <= (dt.date.fromisoformat(r['date'])-period).days <= 150})
        assert row['calendar_candidates']==candidates
        assert row['provisional_release_date']==(candidates[0] if candidates else None)
        assert row['quarter_release_collision']==bool(candidates and collisions[(row['ticker'],candidates[0])]>1)
        for flag in ['issuer_quarter_verified','eps_basis_verified','first_release_verified','usable_for_forecast_training']:
            assert row[flag] is False
        metadata=SOURCE/'issuer_identity'/f"{row['ticker']}_submissions.json"
        if metadata.exists():
            assert row['metadata_sha256']==hashlib.sha256(metadata.read_bytes()).hexdigest()
            data=read(metadata);recent=data['filings']['recent']
            expected_filings=[]
            for i,form in enumerate(recent['form']):
                if not candidates or form!='8-K' or recent['reportDate'][i]!=candidates[0] or '2.02' not in recent['items'][i].split(','):
                    continue
                if 0 <= (dt.date.fromisoformat(recent['filingDate'][i])-dt.date.fromisoformat(candidates[0])).days <= 7:
                    expected_filings.append(recent['accessionNumber'][i])
            assert [f['accessionNumber'] for f in row['filing_candidates']]==expected_filings
        else:
            assert row['metadata_status']=='missing' and not row['filing_candidates']
    queue=read(DEST/'training_document_queue.json');qa=read(SOURCE/'issuer_qa_ledger.json')['rows']
    target={}
    for row in qa:
        target[row['ticker']]=min(target.get(row['ticker'],row['period_end']),row['period_end'])
    expected_queue=[]
    for ticker,period in sorted(target.items()):
        expected_queue.extend([r for r in rows if r['ticker']==ticker and r['period_end']<period][-8:])
    assert queue['rows']==expected_queue and len(expected_queue)==168
    result={'status':'passed','calendar_rows':len(calendar),'quarter_records':len(rows),'training_document_queue_records':len(expected_queue),
            'single_noncollision_filing_candidates':sum(len(r['filing_candidates'])==1 and not r['quarter_release_collision'] for r in rows),
            'verified_training_records':0,'note':'Checks inventory and eligibility flags, not source accounting equivalence or a profitable edge.',
            'sha256':{name:hashlib.sha256((DEST/name).read_bytes()).hexdigest() for name in ['freeze.json','calendar.json','inventory.json','training_document_queue.json','primary_basis_probe.json']}}
    (DEST/'independent_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    audit()
