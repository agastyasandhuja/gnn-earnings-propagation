"""Independent conservative clocks, graph SQL and raw-interval identity replay."""
import bisect
import csv
import datetime as dt
import gzip
import hashlib
import json
from collections import defaultdict,Counter
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/filing_customer_reaction_v1'
CONTROL=ROOT/'data/acquired/filing_customer_reaction_20261127'


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def read(path):
    with gzip.open(path,'rt') as stream:return list(map(json.loads,stream))


def main():
    manifest=json.loads((OUT/'source_preparation_manifest.json').read_text())
    freeze=json.loads((CONTROL/'source_preparation_implementation_freeze.json').read_text())
    for name,value in freeze['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Frozen dependency changed')
    for name,value in manifest['payload_sha256'].items():
        if sha(OUT/name)!=value:raise ValueError('Prepared payload changed')
    with (OUT/'calendar.csv').open() as stream:calendar=list(csv.DictReader(stream))
    sessions=[r['date'] for r in calendar]
    if [int(r['session_index']) for r in calendar]!=list(range(len(sessions))):raise ValueError('Session index')
    with gzip.open(ROOT/'data/acquired/wrds_customer_daily_recovery_20261125/daily_ciz.csv.gz','rt',encoding='utf-8-sig',newline='') as stream:
        expected_days=sorted({r['DlyCalDt'] for r in csv.DictReader(stream) if r['PERMNO']=='84398'})
    if sessions!=expected_days:raise ValueError('Actual source calendar')
    original=read(ROOT/'output/earnings_release_source_inventory_v1/candidates.jsonl.gz')
    scheduled=read(OUT/'candidate_schedule.jsonl.gz');groups=defaultdict(list)
    if len(original)!=len(scheduled):raise ValueError('Candidate population')
    for candidate,actual in zip(original,scheduled):
        stamp=dt.datetime.fromisoformat(candidate['acceptanceDateTime'].replace('Z','+00:00'))
        effective=max(dt.date.fromisoformat(candidate['filingDate']),stamp.astimezone(ZoneInfo('America/New_York')).date())
        index=bisect.bisect_left(sessions,(effective+dt.timedelta(days=1)).isoformat())
        expected=dict(cik=candidate['cik'],accession=candidate['accessionNumber'],effective_filing_date=effective.isoformat())
        if index<2 or index+1>=len(sessions):expected['status']='outside_available_calendar'
        else:
            entry=index+1;year=dt.date.fromisoformat(sessions[entry]).year
            if year<2010 or year>2025:expected['status']='outside_fixed_phases'
            else:
                phase='development' if year<2013 else 'validation' if year<2019 else 'evaluation'
                last_year=dict(development=2012,validation=2018,evaluation=2025)[phase]
                last_index=bisect.bisect_right(sessions,str(last_year)+'-12-31')-1
                if entry+5>last_index:expected.update(status='final_five_session_entry_prohibited',phase=phase)
                else:
                    first=dt.date.fromisoformat(sessions[index-2]);graph=first.replace(day=1)-dt.timedelta(days=1)
                    expected.update(status='scheduled',phase=phase,signal_index=index,signal_date=sessions[index],
                        first_signal_return_date=sessions[index-2],entry_index=entry,entry_date=sessions[entry],
                        exit_index=entry+5,exit_date=sessions[entry+5],graph_period=graph.year*12+graph.month-1,
                        graph_date=graph.isoformat(),sleeve=entry%5)
        if expected!=actual:raise ValueError('Independent event clock/phase/window differs')
        if actual['status']=='scheduled':groups[actual['signal_index'],actual['cik']].append(actual)
    with duckdb.connect(str(OUT/'source_only.duckdb'),read_only=True) as db:
        for alias,name in [('past','output/wrds_customer_momentum_identity_v2/panel.duckdb'),('g','output/wrds_full_company_graph/company_graph.duckdb')]:
            db.execute("ATTACH '"+str(ROOT/name)+"' AS "+alias+' (READ_ONLY)').fetchall()
        needed={r['graph_period'] for r in scheduled if r['status']=='scheduled'}
        if {r[0] for r in db.execute('SELECT period FROM required_graph_periods').fetchall()}!=needed:raise ValueError('Graph period inventory')
        for left,right in [('eligible_stocks','SELECT f.permno,f.period,f.month_end,f.sector,f.cap FROM past.features f WHERE f.period IN (SELECT period FROM required_graph_periods)'),
            ('mapped_links','''SELECT DISTINCT cm.period,cm.month_end,sm.permno,cm.permno,s.supplier_id,s.customer_id
                FROM g.supply_intervals s JOIN past.company_security_mapping cm ON cm.company_id=s.customer_id
                AND s.start_date<cm.month_end AND cm.month_end<s.end_date
                JOIN required_graph_periods p ON p.period=cm.period
                JOIN past.company_security_mapping sm ON sm.period=cm.period AND sm.company_id=s.supplier_id
                JOIN eligible_stocks cs ON cs.period=cm.period AND cs.permno=cm.permno
                JOIN eligible_stocks ss ON ss.period=sm.period AND ss.permno=sm.permno WHERE cm.permno<>sm.permno''')]:
            db.execute('CREATE OR REPLACE TEMP VIEW rebuilt AS '+right).fetchall()
            difference=db.execute('SELECT count(*) FROM ((SELECT * FROM '+left+' EXCEPT ALL SELECT * FROM rebuilt) UNION ALL (SELECT * FROM rebuilt EXCEPT ALL SELECT * FROM '+left+'))').fetchone()[0]
            if difference:raise ValueError('Independent graph/eligibility SQL differs')
        stocks=db.execute('SELECT * FROM eligible_stocks ORDER BY period,cap DESC,permno').fetchall()
        linkrows=db.execute('SELECT * FROM mapped_links ORDER BY period,customer_permno,supplier_permno,supplier_id,customer_id').fetchall()
    intervals=defaultdict(list)
    with gzip.open(ROOT/'output/wrds_sec_identity_preflight/historical_cik_intervals.csv.gz','rt',newline='') as stream:
        for r in csv.DictReader(stream):
            if r['link_type'] in ('LC','LU') and r['primary_flag'] in ('P','C'):
                intervals[int(r['permno'])].append((dt.date.fromisoformat(r['start_date']).toordinal(),dt.date.fromisoformat(r['end_date']).toordinal(),r['historical_cik'],r['gvkey']))
    cache={}
    def identity(stock,graph,signal):
        key=stock,graph,signal
        if key in cache:return cache[key]
        first,last=dt.date.fromisoformat(graph).toordinal(),dt.date.fromisoformat(signal).toordinal()
        segments={(max(a,first),min(b,last),c,g) for a,b,c,g in intervals[stock] if a<=last and b>=first}
        if not segments:result=(None,'missing_historical_identity')
        elif len({(c,g) for a,b,c,g in segments})!=1:result=(None,'competing_or_changed_historical_identity')
        else:
            # Check coverage of every constant-state cell, not only endpoint identities.
            cuts=sorted({first,last+1}|{v for a,b,c,g in segments for v in (a,b+1)})
            valid=all(any(a<=left and right-1<=b for a,b,c,g in segments) for left,right in zip(cuts,cuts[1:]))
            c,g=next(iter({(c,g) for a,b,c,g in segments}))
            result=({'cik':c,'gvkey':g},'verified_continuous_identity') if valid else (None,'historical_identity_gap')
        cache[key]=result;return result
    best={};unique_at_g=0
    for stock,period,graph,sector,cap in stocks:
        value,_=identity(stock,graph.isoformat(),graph.isoformat())
        if value:
            unique_at_g+=1;best.setdefault((period,value['cik']),dict(permno=stock,sector=sector,gvkey=value['gvkey']))
    links=defaultdict(list)
    for period,graph,supplier,customer,sid,cid in linkrows:links[period,customer].append((supplier,sid,cid))
    actual_bundles=read(OUT/'news_bundles.jsonl.gz')
    if len(actual_bundles)!=len(groups):raise ValueError('Bundle population')
    expected_pairs={};states=Counter()
    keys=('phase','signal_index','signal_date','first_signal_return_date','entry_index','entry_date','exit_index','exit_date','graph_period','graph_date','sleeve')
    for ((index,cik),members),actual in zip(sorted(groups.items()),actual_bundles):
        base=members[0];expected=dict(cik=cik,accessions=sorted(r['accession'] for r in members),**{k:base[k] for k in keys})
        selected=best.get((base['graph_period'],cik))
        if selected is None:expected['status']='no_eligible_primary_stock_at_G'
        else:
            value,state=identity(selected['permno'],base['graph_date'],base['signal_date'])
            if value is not None and value['cik']!=cik:value=None;state='reported_issuer_differs_from_security'
            if value is None:expected.update(status='customer_'+state,customer_permno=selected['permno'])
            else:
                expected.update(status='mapped_customer_identity',customer_permno=selected['permno'],customer_sector=selected['sector'],customer_gvkey=value['gvkey'])
                joined=defaultdict(list)
                for supplier,sid,cid in links[base['graph_period'],selected['permno']]:
                    supplier_identity,_=identity(supplier,base['graph_date'],base['signal_date'])
                    if supplier_identity is None or supplier_identity['cik']==cik:continue
                    if best.get((base['graph_period'],supplier_identity['cik']),{}).get('permno')!=supplier:continue
                    joined[supplier].append((sid,cid,supplier_identity))
                expected['dated_supplier_stock_links']=len(joined)
                for supplier,proof in joined.items():
                    own=proof[0][2]
                    expected_pairs[index,supplier,cik]=dict(signal_index=index,signal_date=base['signal_date'],graph_period=base['graph_period'],graph_date=base['graph_date'],
                        entry_date=base['entry_date'],exit_date=base['exit_date'],supplier_permno=supplier,supplier_cik=own['cik'],supplier_gvkey=own['gvkey'],
                        customer_permno=selected['permno'],customer_cik=cik,customer_gvkey=value['gvkey'],
                        company_link_provenance=[dict(supplier_id=sid,customer_id=cid) for sid,cid,_ in proof])
        if actual!=expected:raise ValueError('Independent bundle/primary-share/identity state differs')
        states[expected['status']]+=1
    actual_pairs=read(OUT/'news_supplier_pairs.jsonl.gz')
    if len(actual_pairs)!=len(expected_pairs):raise ValueError('Supplier pair coverage')
    seen=set()
    for row in actual_pairs:
        key=row['signal_index'],row['supplier_permno'],row['customer_cik']
        if key in seen or row!=expected_pairs.get(key):raise ValueError('Supplier/news identity or provenance differs')
        seen.add(key)
    if dict(states)!=manifest['bundle_states'] or unique_at_g!=manifest['eligible_stock_months_with_unique_legal_identity']:raise ValueError('Source summary')
    paths=[Path(__file__),OUT/'source_preparation_manifest.json',CONTROL/'source_preparation_implementation_freeze.json']
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,candidate_clocks_verified=len(scheduled),
        eligible_stock_months_verified=len(stocks),dated_stock_company_links_verified=len(linkrows),
        legal_identity_news_bundles_verified=len(groups),supplier_customer_news_pairs_verified=len(actual_pairs),
        raw_interval_cell_coverage_rebuilt=True,new_daily_return_values_read=False,payoffs_or_predictions_computed=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in paths},
        scope='Independent calendar/source-candidate alignment, conservative timezone/date/phase clock calculation, reverse graph SQL, raw LC/LU P/C interval-cell continuity, G primary-stock choice and every supplier-news provenance/deduplication row. No production preparation/identity helper import; no signal or payoff audit yet.')
    (OUT/'independent_source_preparation_audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
