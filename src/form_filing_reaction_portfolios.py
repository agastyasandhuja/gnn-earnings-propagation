"""Fixed pre-entry customer-price signals and matched planned portfolios."""
import bisect
import datetime as dt
import gzip
import hashlib
import itertools
import json
import math
from collections import Counter,defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/filing_customer_reaction_v1'
CONTROL=ROOT/'data/acquired/filing_customer_reaction_20261127'
VALID_SQL="""coalesce(d.variants=1 AND isfinite(d.price) AND d.price>0 AND d.priceflag='TR'
    AND d.trading_status='A' AND d.conditional_type='RW'
    AND isfinite(d.previous_price) AND d.previous_price>0 AND d.previous_priceflag='TR'
    AND d.previous_date=p.date AND isfinite(d.ret) AND d.ret>=-1
    AND d.missing_flag='NA' AND d.duration_flag IN ('D1','D2','D3','D4','DU')
    AND d.delisting_flag='N',false)"""


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def matched_targets(rows):
    """One signal day's sector-eligible common cohort; cap without redistribution."""
    sectors=defaultdict(list)
    for row in rows:sectors[row['sector']].append(row)
    sectors={s:rs for s,rs in sectors.items() if len(rs)>=5}
    total=sum(map(len,sectors.values()));result=[]
    for sector,values in sorted(sectors.items()):
        n=len(values);k=n//5
        customer=sorted(values,key=lambda r:(-r['customer_signal'],r['permno']))
        own=sorted(values,key=lambda r:(-r['own_signal'],r['permno']))
        selected=[r['permno'] for r in customer[:k] if r['customer_signal']>0]
        weight=min(n/total/k,.05);budget=len(selected)*weight
        customer_rank={r['permno']:i+1 for i,r in enumerate(customer)}
        own_rank={r['permno']:i+1 for i,r in enumerate(own)}
        for row in sorted(values,key=lambda r:r['permno']):
            stock=row['permno']
            result.append(dict(row,status='formed_common_cohort',cohort_n=total,industry_n=n,industry_quintile_n=k,
                customer_rank=customer_rank[stock],own_rank=own_rank[stock],industry_selected_n=len(selected),
                industry_equity_budget=budget,customer_weight=weight if stock in selected else 0.,
                own_price_weight=min(budget/len(selected),.05) if selected and own_rank[stock]<=len(selected) else 0.,
                equal_weight=min(budget/n,.05)))
    for mode in ('customer_weight','own_price_weight','equal_weight'):
        if math.fsum(r[mode] for r in result)>1+1e-12:raise ValueError('Target mass exceeds one')
    return result


def own_filing_anchors(candidates,sessions):
    """Own-news exclusions include disclosures whose strategy entry was censored."""
    result=set()
    for row in candidates:
        stamp=dt.datetime.fromisoformat(row['acceptanceDateTime'].replace('Z','+00:00'))
        if stamp.utcoffset() is None:raise ValueError('Unverified own-filing clock')
        effective=max(row['filingDate'],stamp.astimezone(ZoneInfo('America/New_York')).date().isoformat())
        index=bisect.bisect_right(sessions,effective)
        if index<len(sessions):result.add((index,row['cik']))
    return result


def stream_query(cursor):
    while True:
        rows=cursor.fetchmany(8192)
        if not rows:return
        yield from rows


def main():
    freeze=json.loads((CONTROL/'formation_implementation_pre_signal_freeze.json').read_text())
    for name,value in freeze['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Frozen formation dependency changed')
    for name in ('independent_source_preparation_audit.json','independent_daily_input_audit.json'):
        if not json.loads((OUT/name).read_text())['passed']:raise ValueError('Source audit required')
    daily=json.loads((OUT/'daily_inputs_manifest.json').read_text())
    if sha(OUT/'daily_inputs.duckdb')!=daily['database_sha256']:raise ValueError('Changed daily input')
    manifest=json.loads((OUT/'source_preparation_manifest.json').read_text())
    for name,value in manifest['payload_sha256'].items():
        if sha(OUT/name)!=value:raise ValueError('Source preparation changed')
    database=OUT/'formation.duckdb'
    if database.exists() or (OUT/'formation_manifest.json').exists():raise ValueError('Preserve first formation')
    temp=OUT/'formation_temp';temp.mkdir(exist_ok=False)
    with duckdb.connect(str(database)) as db:
        db.execute("SET memory_limit='1GB'").fetchall();db.execute('SET threads=2').fetchall()
        db.execute('SET preserve_insertion_order=false').fetchall()
        db.execute("SET temp_directory='"+str(temp)+"'").fetchall();db.execute("SET max_temp_directory_size='3GB'").fetchall()
        for alias,name in [('prices','daily_inputs.duckdb'),('source','source_only.duckdb')]:
            db.execute("ATTACH '"+str(OUT/name)+"' AS "+alias+' (READ_ONLY)').fetchall()
        db.execute("CREATE TEMP TABLE calendar AS SELECT * FROM read_csv(?,header=true,columns={session_index:'BIGINT',date:'DATE'})",[str(OUT/'calendar.csv')]).fetchall()
        db.execute("CREATE TEMP TABLE pairs AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',columns={signal_index:'BIGINT',graph_period:'BIGINT',supplier_permno:'BIGINT',customer_permno:'BIGINT'})",[str(OUT/'news_supplier_pairs.jsonl.gz')]).fetchall()
        db.execute('CREATE TEMP TABLE anchors AS SELECT DISTINCT signal_index,graph_period FROM pairs').fetchall()
        # Adjacent source observations must also be adjacent actual calendar sessions.
        # LAG avoids three large, simultaneous hash joins to the daily input table.
        db.execute('''CREATE TEMP TABLE daily_marked AS SELECT d.permno,c.session_index,d.ret,'''+VALID_SQL+''' AS usable
            FROM prices.daily d JOIN calendar c ON c.date=d.date LEFT JOIN calendar p ON p.session_index=c.session_index-1''').fetchall()
        db.execute('''CREATE TEMP TABLE lagged AS SELECT *,lag(session_index,1) OVER w AS i1,lag(session_index,2) OVER w AS i2,
            lag(ret,1) OVER w AS r1,lag(ret,2) OVER w AS r2,lag(usable,1) OVER w AS u1,lag(usable,2) OVER w AS u2
            FROM daily_marked WINDOW w AS (PARTITION BY permno ORDER BY session_index)''').fetchall()
        db.execute('''CREATE TEMP TABLE windows AS SELECT a.signal_index,a.graph_period,s.permno,s.sector,
            CASE WHEN l.permno IS NULL THEN 'missing_current_observation'
              WHEN l.i1 IS NULL OR l.i2 IS NULL OR l.i1<>a.signal_index-1 OR l.i2<>a.signal_index-2 THEN 'missing_signal_session'
              WHEN NOT(l.usable AND l.u1 AND l.u2) THEN 'invalid_source_observation'
              ELSE 'usable' END AS state,
            (1+l.r2)*(1+l.r1)*(1+l.ret)-1 AS compounded
            FROM anchors a JOIN source.eligible_stocks s ON s.period=a.graph_period
            LEFT JOIN lagged l ON l.permno=s.permno AND l.session_index=a.signal_index''').fetchall()
        db.execute('''CREATE TABLE stock_windows AS SELECT signal_index,graph_period,permno,sector,
            CASE WHEN state='usable' AND NOT isfinite(compounded) THEN 'nonfinite_compound' ELSE state END AS status,
            CASE WHEN state='usable' AND isfinite(compounded) THEN compounded ELSE NULL END AS raw_return FROM windows''').fetchall()
        window_counts=dict(db.execute('SELECT status,count(*) FROM stock_windows GROUP BY 1').fetchall())
        for table in ('windows','lagged','daily_marked'):db.execute('DROP TABLE '+table).fetchall()
        industry_path=OUT/'industry_signal_means.jsonl.gz';industry_count=0
        cursor=db.execute("SELECT signal_index,sector,raw_return FROM stock_windows WHERE status='usable' ORDER BY signal_index,sector,raw_return")
        with gzip.open(industry_path,'wt') as stream:
            for (index,sector),values in itertools.groupby(stream_query(cursor),key=lambda r:(r[0],r[1])):
                returns=[r[2] for r in values]
                record=dict(signal_index=index,sector=sector,members=len(returns),industry_return=math.fsum(returns)/len(returns))
                stream.write(json.dumps(record,sort_keys=True,allow_nan=False)+'\n');industry_count+=1
        db.execute("CREATE TABLE industry AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',columns={signal_index:'BIGINT',sector:'INTEGER',members:'BIGINT',industry_return:'DOUBLE'})",[str(industry_path)]).fetchall()
        db.execute('''CREATE TEMP TABLE role_keys AS SELECT signal_index,supplier_permno AS permno FROM pairs
            UNION SELECT signal_index,customer_permno AS permno FROM pairs''').fetchall()
        db.execute('''CREATE TABLE role_signals AS SELECT s.*,i.members,i.industry_return,s.raw_return-i.industry_return AS residual
            FROM stock_windows s JOIN role_keys k ON k.signal_index=s.signal_index AND k.permno=s.permno
            JOIN industry i ON i.signal_index=s.signal_index AND i.sector=s.sector
            WHERE s.status='usable' AND i.members>=10''').fetchall()
        signals={(index,stock):dict(sector=sector,residual=residual) for index,stock,sector,residual in db.execute('SELECT signal_index,permno,sector,residual FROM role_signals').fetchall()}
        role_count=len(signals)
        for table in ('role_keys','pairs','anchors','calendar'):db.execute('DROP TABLE '+table).fetchall()
        for alias in ('prices','source'):db.execute('DETACH '+alias).fetchall()
        db.execute('CHECKPOINT').fetchall()
    if not any(temp.iterdir()):temp.rmdir()
    with (OUT/'calendar.csv').open() as stream:
        import csv
        calendar={int(r['session_index']):r['date'] for r in csv.DictReader(stream)}
    with gzip.open(ROOT/'output/earnings_release_source_inventory_v1/candidates.jsonl.gz','rt') as stream:
        own_news=own_filing_anchors(map(json.loads,stream),[calendar[i] for i in range(len(calendar))])
    with gzip.open(OUT/'news_supplier_pairs.jsonl.gz','rt') as stream:pairs=list(map(json.loads,stream))
    suppliers=defaultdict(list)
    for row in pairs:suppliers[row['signal_index'],row['supplier_permno']].append(row)
    states=Counter();days=defaultdict(list);cohort_rows=[]
    for (index,stock),links in sorted(suppliers.items()):
        meta=links[0]
        if len({r['customer_cik'] for r in links})!=len(links):raise ValueError('Duplicate customer news')
        if len({(r['supplier_cik'],r['supplier_gvkey']) for r in links})!=1:raise ValueError('Supplier legal identity conflict')
        row=dict(signal_index=index,permno=stock,cik=meta['supplier_cik'],gvkey=meta['supplier_gvkey'],
            signal_date=meta['signal_date'],graph_date=meta['graph_date'],graph_period=meta['graph_period'],
            entry_index=index+1,entry_date=meta['entry_date'],exit_index=index+6,exit_date=meta['exit_date'],sleeve=(index+1)%5)
        if calendar[index+1]!=row['entry_date'] or calendar[index+6]!=row['exit_date']:raise ValueError('Entry/exit source clock')
        if any((index-offset,row['cik']) in own_news for offset in range(3)):state='own_filing_anchor_in_signal_window'
        elif (index,stock) not in signals:state='own_price_residual_unavailable'
        else:
            residuals=[signals[index,r['customer_permno']]['residual'] for r in links if (index,r['customer_permno']) in signals]
            if not residuals:state='customer_price_residual_unavailable'
            else:
                state='pre_sector_common_cohort';own=signals[index,stock]
                row.update(sector=own['sector'],own_signal=own['residual'],customer_signal=math.fsum(sorted(residuals))/len(residuals),
                           available_news_customers=len(residuals),known_news_customers=len(links))
                days[index].append(row)
        row['status']=state;cohort_rows.append(row);states[state]+=1
    targets=[];below_sector=0
    for index,rows in sorted(days.items()):
        formed=matched_targets(rows);targets.extend(formed);below_sector+=len(rows)-len(formed)
    for filename,rows in [('supplier_signal_states.jsonl.gz',cohort_rows),('formation_targets.jsonl.gz',targets)]:
        with gzip.open(OUT/filename,'wt') as stream:
            for row in rows:stream.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n')
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),stage='pre_entry_formation',stock_window_statuses=window_counts,
        industry_signal_groups=industry_count,usable_role_residuals=role_count,candidate_supplier_days=len(suppliers),
        supplier_day_states=dict(states),supplier_days_below_five_sector_gate=below_sector,common_cohort_target_rows=len(targets),
        target_signal_days=len({r['signal_index'] for r in targets}),positive_customer_target_rows=sum(r['customer_weight']>0 for r in targets),
        target_stock_cap=.05,customer_window_sessions=3,holding_sessions=5,industry_aggregation='math.fsum over ascending numeric returns',
        customer_aggregation='math.fsum over ascending distinct-customer residuals',
        future_entry_or_holding_quality_used_for_selection=False,account_payoffs_computed=False,independent_formation_audit_passed=False,
        payload_sha256={name:sha(OUT/name) for name in ('formation.duckdb','industry_signal_means.jsonl.gz','supplier_signal_states.jsonl.gz','formation_targets.jsonl.gz')},
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),CONTROL/'formation_implementation_pre_signal_freeze.json']})
    (OUT/'formation_manifest.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
