"""All planned quote-valid entries' first unsupported held observation; no P&L."""
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import Counter,defaultdict
from pathlib import Path
import duckdb
from filing_reaction_accounts import quote_error,holding_error

ROOT=Path(__file__).resolve().parents[1]
FORM=ROOT/'output/filing_customer_reaction_v1'
CONTROL=ROOT/'data/acquired/filing_customer_reaction_20261127'
OUT=FORM/'corporate_source_recovery_v1'
FIELDS=dict(customer='customer_weight',equal='equal_weight',own_price='own_price_weight')


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def safe_json(value):
    if isinstance(value,float) and not math.isfinite(value):return {'nonfinite_source_float':repr(value)}
    if isinstance(value,dict):return {k:safe_json(v) for k,v in value.items()}
    if isinstance(value,list):return [safe_json(v) for v in value]
    return value


def main():
    freeze=json.loads((CONTROL/'source_gap_inventory_pre_recovery_freeze.json').read_text())
    for name,value in freeze['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Recovery population/context changed')
    with (FORM/'calendar.csv').open() as stream:dates={int(r['session_index']):r['date'] for r in csv.DictReader(stream)}
    with gzip.open(FORM/'formation_targets.jsonl.gz','rt') as stream:
        planned=[r for r in map(json.loads,stream) if any(r[f]>0 for f in FIELDS.values())]
    with duckdb.connect() as db:
        db.execute("SET memory_limit='1GB'").fetchall();db.execute('SET threads=1').fetchall()
        db.execute("ATTACH '"+str(FORM/'daily_inputs.duckdb')+"' AS data (READ_ONLY)").fetchall()
        db.execute("CREATE TEMP TABLE calendar AS SELECT * FROM read_csv(?,header=true,columns={session_index:'BIGINT',date:'DATE'})",[str(FORM/'calendar.csv')]).fetchall()
        db.execute("CREATE TEMP TABLE planned AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',columns={permno:'BIGINT',entry_index:'BIGINT',exit_index:'BIGINT',customer_weight:'DOUBLE',equal_weight:'DOUBLE',own_price_weight:'DOUBLE'}) WHERE greatest(customer_weight,equal_weight,own_price_weight)>0",[str(FORM/'formation_targets.jsonl.gz')]).fetchall()
        db.execute('''CREATE TEMP TABLE needed AS SELECT DISTINCT p.permno,c.session_index,c.date FROM planned p
            JOIN calendar c ON c.session_index BETWEEN p.entry_index AND p.exit_index''').fetchall()
        cursor=db.execute('SELECT c.session_index,d.* FROM needed c JOIN data.daily d ON d.permno=c.permno AND d.date=c.date')
        columns=[r[0] for r in cursor.description];prices={}
        for values in cursor.fetchall():
            row=dict(zip(columns,values));key=row['permno'],row.pop('session_index')
            row['date']=row['date'].isoformat();row['previous_date']=row['previous_date'].isoformat() if row['previous_date'] else None
            if key in prices:
                if row['variants']>1 and prices[key]['variants']>1:continue
                raise ValueError('Duplicate required source key')
            prices[key]=row
    cases={};states=Counter();trades=[]
    for row in planned:
        stock=row['permno'];entry=row['entry_index'];modes=[m for m,f in FIELDS.items() if row[f]>0]
        error=quote_error(prices.get((stock,entry)))
        item=dict(permno=stock,cik=row['cik'],gvkey=row['gvkey'],signal_date=row['signal_date'],entry_index=entry,
            entry_date=row['entry_date'],exit_index=row['exit_index'],exit_date=row['exit_date'],affected_books=modes)
        if error:item.update(state='entry_unfilled',entry_reason=error);states['entry_unfilled']+=1;trades.append(item);continue
        previous=prices[stock,entry]['price'];issue=None
        for index in range(entry+1,entry+6):
            source=prices.get((stock,index));error=holding_error(source,dates[index-1],previous)
            if error:
                issue=dict(session_index=index,date=dates[index],reason=error,scheduled_exit=(index==entry+5),source_observation=source)
                key=stock,dates[index],error
                case=cases.setdefault(key,dict(permno=stock,date=dates[index],session_index=index,reason=error,
                    source_observation=source,affected_planned_trades=[]))
                case['affected_planned_trades'].append({k:item[k] for k in ('cik','gvkey','signal_date','entry_index','entry_date','exit_index','exit_date','affected_books')})
                break
            previous=source['price']
        item.update(state='held_source_gap' if issue else 'five_source_days_supported',first_issue=issue)
        states[item['state']]+=1;trades.append(item)
    wanted={r['permno'] for r in cases.values()};names=defaultdict(list)
    with gzip.open(ROOT/'output/wrds_sec_identity_preflight/historical_cik_intervals.csv.gz','rt',newline='') as stream:
        for row in csv.DictReader(stream):
            stock=int(row['permno'])
            if stock in wanted and row['link_type'] in ('LC','LU') and row['primary_flag'] in ('P','C'):names[stock].append(row)
    rows=[]
    for key,case in sorted(cases.items()):
        historical=set()
        for trade in case['affected_planned_trades']:
            for identity in names[case['permno']]:
                if identity['historical_cik']==trade['cik'] and identity['start_date']<=trade['signal_date']<=identity['end_date']:
                    historical.add(identity['historical_name'])
        case['dated_historical_names']=sorted(historical);case['recovery_status']='unverified';rows.append(case)
    OUT.mkdir(exist_ok=False)
    for name,records in [('all_planned_trade_source_states.jsonl.gz',trades),('all_source_cases.jsonl.gz',rows)]:
        with gzip.open(OUT/name,'wt') as stream:
            for record in records:stream.write(json.dumps(safe_json(record),sort_keys=True,allow_nan=False)+'\n')
    first=[]
    original=json.loads((FORM/'accounts_v1/account_results.json').read_text())
    for phase,books in original['phase_summaries'].items():
        for mode,book in books.items():
            stop=book.get('first_unresolved')
            if stop:first.append(dict(phase=phase,mode=mode,stop=stop))
    (OUT/'first_scored_account_stops.json').write_text(json.dumps(first,indent=2)+'\n')
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),fixed_planned_trades=len(planned),trade_source_states=dict(states),
        distinct_stock_date_reason_cases=len(rows),distinct_case_stocks=len({r['permno'] for r in rows}),
        case_reasons=dict(Counter(r['reason'] for r in rows)),new_case_evidence_retrieved=False,
        missing_cases_dropped_or_replaced=False,targets_changed=False,returns_compounded_or_new_accounts_scored=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),CONTROL/'source_gap_inventory_pre_recovery_freeze.json']},
        payload_sha256={n:sha(OUT/n) for n in ('all_planned_trade_source_states.jsonl.gz','all_source_cases.jsonl.gz','first_scored_account_stops.json')},
        scope='Superset of every frozen positive-book target with quote-only entry validation; first unsupported held observation under the unchanged frozen source contract. Uses production source gates diagnostically, not an independent account audit or proof every potential trade was funded. No cumulative profit, new deal terms, cash/successor substitution or payoff rescue.')
    (OUT/'inventory_manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
