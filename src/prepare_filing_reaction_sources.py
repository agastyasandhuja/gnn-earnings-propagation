"""Source-only filing clocks and dated graph joins, without new daily values."""
import bisect
import calendar
import csv
import datetime as dt
import gzip
import hashlib
import json
from collections import Counter,defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb
from sec_earnings_identity import load_verified_intervals,continuous_identity

ROOT=Path(__file__).resolve().parents[1]
CONTROL=ROOT/'data/acquired/filing_customer_reaction_20261127'
OUT=ROOT/'output/filing_customer_reaction_v1'
INVENTORY=ROOT/'output/earnings_release_source_inventory_v1'
OLD=ROOT/'output/wrds_customer_momentum_identity_v2'
GRAPH=ROOT/'output/wrds_full_company_graph'
CALENDAR=ROOT/'data/acquired/wrds_customer_daily_recovery_20261125'


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def schedule(row,sessions):
    stamp=dt.datetime.fromisoformat(row['acceptanceDateTime'].replace('Z','+00:00'))
    if stamp.utcoffset() is None:raise ValueError('Acceptance clock lacks offset')
    effective=max(row['filingDate'],stamp.astimezone(ZoneInfo('America/New_York')).date().isoformat())
    index=bisect.bisect_right(sessions,effective)
    base=dict(cik=row['cik'],accession=row['accessionNumber'],effective_filing_date=effective)
    if index<2 or index+1>=len(sessions):return dict(base,status='outside_available_calendar')
    entry=index+1;year=int(sessions[entry][:4])
    if not 2010<=year<=2025:return dict(base,status='outside_fixed_phases')
    endyear=2012 if year<=2012 else 2018 if year<=2018 else 2025
    phase='development' if year<=2012 else 'validation' if year<=2018 else 'evaluation'
    if entry+5>=len(sessions) or sessions[entry+5]>f'{endyear}-12-31':return dict(base,status='final_five_session_entry_prohibited',phase=phase)
    first=dt.date.fromisoformat(sessions[index-2]);period=first.year*12+first.month-2
    gy,gm=divmod(period,12);graph_date=dt.date(gy,gm+1,calendar.monthrange(gy,gm+1)[1]).isoformat()
    if not graph_date<sessions[index-2] or not effective<sessions[index]:raise ValueError('Clock order')
    return dict(base,status='scheduled',phase=phase,signal_index=index,signal_date=sessions[index],
        first_signal_return_date=sessions[index-2],entry_index=entry,entry_date=sessions[entry],
        exit_index=entry+5,exit_date=sessions[entry+5],graph_period=period,graph_date=graph_date,
        sleeve=entry%5)


def main():
    freeze=json.loads((CONTROL/'source_preparation_implementation_freeze.json').read_text())
    for name,value in freeze['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Frozen source/preparation changed')
    audit=json.loads((INVENTORY/'independent_metadata_inventory_audit.json').read_text())
    if audit['passed'] is not True:raise ValueError('Candidate metadata audit required')
    for name,value in json.loads((INVENTORY/'manifest.json').read_text())['payload_sha256'].items():
        if sha(INVENTORY/name)!=value:raise ValueError('Changed candidate source')
    acquisition=json.loads((CALENDAR/'acquisition.json').read_text())
    if sha(CALENDAR/'daily_ciz.csv.gz')!=acquisition['sha256']:raise ValueError('Changed SPY calendar source')
    days=set()
    with gzip.open(CALENDAR/'daily_ciz.csv.gz','rt',newline='',encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            if row['PERMNO']=='84398':days.add(row['DlyCalDt'])
    sessions=sorted(days)
    if any(dt.date.fromisoformat(day).isoformat()!=day for day in sessions):raise ValueError('Calendar date')
    with gzip.open(INVENTORY/'candidates.jsonl.gz','rt') as stream:candidates=list(map(json.loads,stream))
    scheduled=[schedule(row,sessions) for row in candidates]
    groups=defaultdict(list)
    for row in scheduled:
        if row['status']=='scheduled':groups[row['signal_index'],row['cik']].append(row)
    periods=sorted({r['graph_period'] for r in scheduled if r['status']=='scheduled'})
    identities=load_verified_intervals();at_graph={};by_issuer={}
    OUT.mkdir(exist_ok=False)
    with duckdb.connect(str(OUT/'source_only.duckdb')) as db:
        db.execute("SET memory_limit='1GB'").fetchall()
        for alias,path in [('past',OLD/'panel.duckdb'),('graph',GRAPH/'company_graph.duckdb')]:
            db.execute("ATTACH '"+str(path).replace("'","''")+"' AS "+alias+' (READ_ONLY)').fetchall()
        db.execute('CREATE TABLE required_graph_periods(period BIGINT)').fetchall()
        db.executemany('INSERT INTO required_graph_periods VALUES (?)',[(p,) for p in periods])
        db.execute('''CREATE TABLE eligible_stocks AS SELECT f.permno,f.period,f.month_end AS graph_date,f.sector,f.cap
            FROM past.features f JOIN required_graph_periods p ON p.period=f.period''').fetchall()
        stocks=db.execute('SELECT * FROM eligible_stocks ORDER BY period,cap DESC,permno').fetchall()
        for permno,period,day,sector,cap in stocks:
            if not cap>0:raise ValueError('Invalid past capitalization')
            day=day.isoformat();identity,state=continuous_identity(identities.get(permno,[]),day,day,day)
            if identity is None:continue
            at_graph[period,permno]=identity
            by_issuer.setdefault((period,identity['cik']),dict(permno=permno,sector=sector,cap=cap,gvkey=identity['gvkey']))
        db.execute('''CREATE TABLE mapped_links AS SELECT DISTINCT sm.period,sm.month_end AS graph_date,
            sm.permno AS supplier_permno,cm.permno AS customer_permno,e.supplier_id,e.customer_id
            FROM past.company_security_mapping sm JOIN required_graph_periods p ON p.period=sm.period
            JOIN graph.supply_intervals e ON e.supplier_id=sm.company_id AND e.start_date<sm.month_end AND e.end_date>sm.month_end
            JOIN past.company_security_mapping cm ON cm.company_id=e.customer_id AND cm.period=sm.period
            JOIN eligible_stocks sf ON sf.period=sm.period AND sf.permno=sm.permno
            JOIN eligible_stocks cf ON cf.period=cm.period AND cf.permno=cm.permno
            WHERE sm.permno<>cm.permno''').fetchall()
        monthly_links=defaultdict(list)
        for period,day,supplier,customer,sid,cid in db.execute('SELECT * FROM mapped_links ORDER BY period,customer_permno,supplier_permno,supplier_id,customer_id').fetchall():
            monthly_links[period,customer].append((supplier,sid,cid))
        counts=dict(eligible_stock_months=len(stocks),mapped_stock_company_links=sum(map(len,monthly_links.values())),
                    eligible_stock_months_with_unique_legal_identity=len(at_graph),graph_periods=len(periods))
        for alias in ('past','graph'):db.execute('DETACH '+alias).fetchall()
        db.execute('CHECKPOINT').fetchall()
    bundle_states=Counter();pairs=[];bundles=[];identity_cache={}
    def valid(permno,base,expected=None):
        key=permno,base['graph_period'],base['signal_index'],expected
        if key not in identity_cache:identity_cache[key]=continuous_identity(identities.get(permno,[]),base['graph_date'],base['graph_date'],base['signal_date'],expected)
        return identity_cache[key]
    for (signal_index,cik),members in sorted(groups.items()):
        base=members[0]
        if any(any(r[k]!=base[k] for k in ('signal_date','entry_date','exit_date','graph_period','graph_date','sleeve')) for r in members):raise ValueError('Inconsistent news bundle clock')
        bundle=dict(cik=cik,accessions=sorted(r['accession'] for r in members),
                    **{k:base[k] for k in ('phase','signal_index','signal_date','first_signal_return_date','entry_index','entry_date','exit_index','exit_date','graph_period','graph_date','sleeve')})
        selected=by_issuer.get((base['graph_period'],cik))
        if selected is None:bundle.update(status='no_eligible_primary_stock_at_G');bundle_states[bundle['status']]+=1;bundles.append(bundle);continue
        identity,state=valid(selected['permno'],base,cik)
        if identity is None:bundle.update(status='customer_'+state,customer_permno=selected['permno']);bundle_states[bundle['status']]+=1;bundles.append(bundle);continue
        bundle.update(status='mapped_customer_identity',customer_permno=selected['permno'],customer_sector=selected['sector'],customer_gvkey=identity['gvkey'])
        joined=defaultdict(list)
        for supplier,sid,cid in monthly_links.get((base['graph_period'],selected['permno']),[]):
            supplier_identity,supplier_state=valid(supplier,base)
            if supplier_identity is None or supplier_identity['cik']==cik:continue
            primary=by_issuer.get((base['graph_period'],supplier_identity['cik']))
            if primary is None or primary['permno']!=supplier:continue
            joined[supplier].append((sid,cid,supplier_identity))
        for supplier,proof in sorted(joined.items()):
            identity=proof[0][2]
            if any(item[2]!=identity for item in proof):raise ValueError('Conflicting supplier identities')
            pairs.append(dict(signal_index=signal_index,signal_date=base['signal_date'],graph_period=base['graph_period'],graph_date=base['graph_date'],
                entry_date=base['entry_date'],exit_date=base['exit_date'],supplier_permno=supplier,supplier_cik=identity['cik'],supplier_gvkey=identity['gvkey'],
                customer_permno=selected['permno'],customer_cik=cik,customer_gvkey=bundle['customer_gvkey'],
                company_link_provenance=[dict(supplier_id=sid,customer_id=cid) for sid,cid,_ in proof]))
        bundle['dated_supplier_stock_links']=len(joined);bundle_states[bundle['status']]+=1;bundles.append(bundle)
    natural=[(r['signal_index'],r['supplier_permno'],r['customer_cik']) for r in pairs]
    if len(natural)!=len(set(natural)):raise ValueError('Customer news duplicated for supplier')
    for filename,rows in [('candidate_schedule.jsonl.gz',scheduled),('news_bundles.jsonl.gz',bundles),('news_supplier_pairs.jsonl.gz',pairs)]:
        with gzip.open(OUT/filename,'wt') as stream:
            for row in rows:stream.write(json.dumps(row,sort_keys=True)+'\n')
    with (OUT/'calendar.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['session_index','date'])
        writer.writerows(enumerate(sessions))
    files=('source_only.duckdb','candidate_schedule.jsonl.gz','news_bundles.jsonl.gz','news_supplier_pairs.jsonl.gz','calendar.csv')
    report=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),stage='source_only',candidate_filings=len(candidates),
        calendar_sessions=len(sessions),candidate_schedule_states=dict(Counter(r['status'] for r in scheduled)),
        news_bundles=len(bundles),bundle_states=dict(bundle_states),unique_supplier_customer_news_pairs=len(pairs),
        signal_days_with_supplier_links=len({r['signal_index'] for r in pairs}),**counts,
        new_daily_return_values_read=False,signals_or_portfolio_targets_formed=False,payoffs_or_predictions_computed=False,
        payload_sha256={n:sha(OUT/n) for n in files},
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),CONTROL/'source_preparation_implementation_freeze.json']},
        scope='Fixed conservative filing clocks, known calendar phase censoring, prior-window monthly eligibility/capitalization, strict dated graph joins and continuous historical legal identities. No new daily return values, ranking or account payoff.')
    (OUT/'source_preparation_manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
