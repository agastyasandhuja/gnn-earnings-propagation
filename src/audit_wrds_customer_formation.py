"""Independent CSV/Python/SQLite check of identity continuity and all formation targets."""
import bisect
import calendar
import csv
import datetime as dt
import gzip
import hashlib
import itertools
import json
import math
import re
import sqlite3
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/wrds_customer_momentum_identity_v2'


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def end_month(period):
    year,month=period//12,period%12+1
    return f'{year:04}-{month:02}-{calendar.monthrange(year,month)[1]:02}'


def numeric(value):
    try:
        x=float(value)
        return x if math.isfinite(x) else None
    except (ValueError,TypeError):return None


def cusip(value):
    value=value.strip()
    return value.upper()[:8] if re.fullmatch('[A-Za-z0-9]{8,9}',value) else None


def run():
    import duckdb
    freeze=json.loads((OUT/'formation_freeze.json').read_text())
    dbpath=OUT/'panel.duckdb'
    assert sha(dbpath)==freeze['database_sha256']
    assert sha(ROOT/'src/wrds_customer_momentum_prepare_v2.py')==freeze['code_sha256']
    assert sha(OUT/'formation_targets.parquet')==freeze['target_sha256']
    proto=json.loads((OUT/'protocol_freeze.json').read_text())
    for name,h in proto['hashes'].items():assert sha(ROOT/name)==h
    source=ROOT/'data/acquired/wrds_customer_momentum_20261125/crsp_monthly_ciz.csv.gz'
    assert sha(source)==freeze['crsp_source_sha256']
    bases={};sessions={};rows=0
    # Source-only features: future security end/current header identifiers are not consulted.
    with gzip.open(source,'rt',newline='',encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            rows+=1;date=dt.date.fromisoformat(r['MthCalDt']);period=date.year*12+date.month-1
            if r['PERMNO']=='84398':
                session=r['MthPrcDt'];assert period not in sessions or sessions[period]==session
                sessions[period]=session
            if not r['MthPrcDt'] or not r['SecInfoStartDt']<=r['MthPrcDt']<=r['SecInfoEndDt']:continue
            if (r['SecurityType'],r['SecuritySubType'],r['ShareType'],r['USIncFlg'],r['ConditionalType'],r['TradingStatusFlg'],r['MthCompFlg'],r['MthRetFlg'],r['MthPrcFlg'])!=('EQTY','COM','NS','Y','RW','A','G','CR','TR'):continue
            if r['IssuerType'] not in ('CORP','ACOR') or r['PrimaryExch'] not in ('N','A','Q'):continue
            price,cap,ret,volume=[numeric(r[k]) for k in ('MthPrc','MthCap','MthRet','MthVol')]
            if None in (price,cap,ret,volume) or price<5 or cap<=0 or volume<=0 or ret< -1:continue
            try:sic=int(r['SICCD'])
            except ValueError:continue
            if not 100<=sic<=9999:continue
            key=(int(r['PERMNO']),period)
            val=(price,cap,ret,volume,r['PrimaryExch'],sic//100,cusip(r['CUSIP']),r['MthPrcDt'])
            assert key not in bases or bases[key]==val,'Contradictory source feature records'
            bases[key]=val
    assert rows==2133140 and len(sessions)==276
    bases={key:value for key,value in bases.items() if value[-1]==sessions[key[1]]}
    nyse=defaultdict(list)
    for (permno,period),value in bases.items():
        if value[4]=='N':nyse[period].append(value[1])
    cuts={}
    for period,values in nyse.items():
        values.sort();point=(len(values)-1)*.2;lo=math.floor(point);hi=math.ceil(point)
        cuts[period]=values[lo]+(values[hi]-values[lo])*(point-lo)
    features={key:value for key,value in bases.items() if value[1]>=cuts[key[1]]}
    assert len(features)==freeze['counts']['features']
    by_industry=defaultdict(list)
    for (permno,period),v in features.items():by_industry[period,v[5]].append(v[2])
    industry={key:math.fsum(values)/len(values) for key,values in by_industry.items()}
    print(json.dumps({'phase':'independent_stock_features','rows':rows,'features':len(features)}),flush=True)
    history_source=ROOT/'data/acquired/wrds_graph_20261125/company_history.csv.gz'
    with tempfile.TemporaryDirectory(prefix='wrds_identity_audit_') as temp:
        sql=sqlite3.connect(str(Path(temp)/'identities.sqlite'))
        sql.execute('PRAGMA journal_mode=OFF');sql.execute('PRAGMA synchronous=OFF')
        sql.execute('CREATE TABLE h(cid TEXT,cusip TEXT,start TEXT,end TEXT,PRIMARY KEY(cid,cusip,start,end)) WITHOUT ROWID')
        batch=[];history_rows=0
        with gzip.open(history_source,'rt',newline='',encoding='utf-8-sig') as stream:
            for r in csv.DictReader(stream):
                history_rows+=1;assert r['id']==r['company_id']
                c=cusip(r['cusip'])
                if not c or r['start_']>=r['end_']:continue
                dt.date.fromisoformat(r['start_']);dt.date.fromisoformat(r['end_'])
                batch.append((r['id'],c,r['start_'],r['end_']))
                if len(batch)==20000:
                    sql.executemany('INSERT OR IGNORE INTO h VALUES(?,?,?,?)',batch);batch.clear()
        sql.executemany('INSERT OR IGNORE INTO h VALUES(?,?,?,?)',batch);sql.commit()
        assert history_rows==4351347
        merged=[];current=None
        for cid,c,start,end in sql.execute('SELECT * FROM h ORDER BY cid,cusip,start,end'):
            if current and (cid,c)==current[:2] and start<=current[3]:
                current=(cid,c,current[2],max(current[3],end))
            else:
                if current:merged.append(current)
                current=(cid,c,start,end)
        if current:merged.append(current)
        sql.close()
    history_by_cusip=defaultdict(list)
    for cid,c,start,end in merged:history_by_cusip[c].append((start,end,cid))
    mapping=defaultdict(dict);ambiguous=set()
    for (permno,period),f in features.items():
        if not f[6]:continue
        day=end_month(period)
        identities={cid for start,end,cid in history_by_cusip[f[6]] if start<day<end}
        if len(identities)>1:ambiguous.add((period,f[6]));continue
        if len(identities)!=1:continue
        cid=next(iter(identities));old=mapping[period].get(cid)
        if old is None or (f[1],-permno)>(features[old,period][1],-old):mapping[period][cid]=permno
    assert sum(map(len,mapping.values()))==freeze['counts']['company_security_mapping']
    assert len(ambiguous)==freeze['counts']['ambiguous_company_cusips']
    with duckdb.connect(str(dbpath),read_only=True) as db:
        assert merged==db.execute('SELECT company_id,cusip8,start_date::VARCHAR,end_date::VARCHAR FROM company_history ORDER BY ALL').fetchall()
        assert {(period,cid,permno) for period,m in mapping.items() for cid,permno in m.items()}==set(db.execute('SELECT period,company_id,permno FROM company_security_mapping').fetchall())
        saved_signals={(h,p):(cid,float(signal),float(own),sector,known,matched,usable)
          for h,p,cid,signal,own,sector,known,matched,usable in db.execute('''SELECT holding_period,permno,supplier_id,customer_signal,own_signal,sector,known_customer_links,mapped_customers,usable_customers FROM signals''').fetchall()}
        saved_targets=db.execute('''SELECT holding_period,permno,industry_n,cohort_n,customer_rank,own_rank,equal_weight,customer_weight,own_weight FROM formation_targets''').fetchall()
    print(json.dumps({'phase':'independent_identity_continuity','history_rows':history_rows,'merged_intervals':len(merged),'mapping_months':sum(map(len,mapping.values()))}),flush=True)
    cid_periods=defaultdict(list)
    for period,m in mapping.items():
        if 2005*12<=period+3<=2025*12+11:
            for cid,permno in m.items():cid_periods[cid].append(period)
    recomputed={};active_count=0;max_error=0.
    graph_path=ROOT/'output/wrds_full_company_graph/company_graph.duckdb'
    graph_audit=json.loads((ROOT/'output/wrds_full_company_graph/independent_audit.json').read_text())
    assert graph_audit['passed'] and sha(graph_path)==graph_audit['database_sha256']
    with duckdb.connect(str(graph_path),read_only=True) as graph:
        cursor=graph.execute('''SELECT supplier_id,customer_id,start_date::VARCHAR,end_date::VARCHAR FROM supply_intervals
          WHERE supplier_id IN(SELECT unnest(?)) ORDER BY supplier_id''',[list(cid_periods)])
        for cid,group in itertools.groupby(iter(cursor.fetchone,None),key=lambda row:row[0]):
            periods=sorted(cid_periods[cid]);days=[end_month(p) for p in periods];links=defaultdict(set)
            for _,customer,start,end in group:
                lo=bisect.bisect_right(days,start);hi=bisect.bisect_left(days,end)
                for i in range(lo,hi):links[periods[i]].add(customer)
            for g,customers in links.items():
                active_count+=len(customers);permno=mapping[g][cid];s=g+1;h=g+3
                supplier=features.get((permno,s))
                if supplier is None:continue
                values=[];matched=0
                for customer in customers:
                    cp=mapping[g].get(customer)
                    if cp is None:continue
                    matched+=1;feature=features.get((cp,s))
                    if feature is not None and cp!=permno:values.append(feature[2]-industry[s,feature[5]])
                if not values:continue
                signal=math.fsum(values)/len(values);key=(h,permno)
                expected=saved_signals[key];error=abs(signal-expected[1]);max_error=max(max_error,error)
                assert error<1e-12 and abs(supplier[2]-expected[2])<1e-12
                assert (cid,supplier[5],len(customers),matched,len(values))==(expected[0],expected[3],expected[4],expected[5],expected[6])
                recomputed[key]=expected
    assert len(recomputed)==len(saved_signals)==freeze['counts']['signals']
    assert active_count==freeze['counts']['active_supplier_links']
    # Verified saved floating scores retain their exact tie ordering; independent means agree to 1e-12.
    groups=defaultdict(list)
    for (h,p),v in recomputed.items():groups[h,v[3]].append((p,v[1],v[2]))
    groups={key:values for key,values in groups.items() if len(values)>=10}
    totals=defaultdict(int)
    for (h,sector),values in groups.items():totals[h]+=len(values)
    ranks={}
    for (h,sector),values in groups.items():
        n=len(values);cr={p:i+1 for i,(p,_,_) in enumerate(sorted(values,key=lambda r:(-r[1],r[0])))}
        own={p:i+1 for i,(p,_,_) in enumerate(sorted(values,key=lambda r:(-r[2],r[0])))}
        for p,_,_ in values:
            k=n//5;N=totals[h]
            ranks[h,p]=(n,N,cr[p],own[p],1/N,n/N/k if cr[p]<=k else 0.,n/N/k if own[p]<=k else 0.)
    assert len(ranks)==len(saved_targets)==187516
    for h,p,n,N,cr,own,ew,cw,ow in saved_targets:
        expected=ranks[h,p];assert expected[:4]==(n,N,cr,own)
        assert max(abs(a-b) for a,b in zip(expected[4:],(ew,cw,ow)))<1e-14
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,
      'stock_source_rows':rows,'company_history_source_rows':history_rows,'identity_intervals_verified':len(merged),
      'security_mappings_verified':sum(map(len,mapping.values())),'active_links_verified':active_count,
      'all_supplier_signals_verified':len(recomputed),'maximum_signal_absolute_difference':max_error,
      'all_formation_targets_verified':len(ranks),'months':len(totals),
      'formation_freeze_sha256':sha(OUT/'formation_freeze.json'),
      'scope':'Source CSV features; independent SQLite/Python identity continuity; Python monthly mapping, traversal, means, ranks and weights over the previously independently audited full graph. No preparation-engine import.',
      'portfolio_payoffs_scored':False,'working_trading_edge_verified':False}
    (OUT/'formation_independent_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':run()
