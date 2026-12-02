"""Independent direct-price joins, Python means and SQL portfolio ranks."""
import bisect
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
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


def close(a,b):
    if not math.isclose(a,b,abs_tol=1e-12,rel_tol=0):raise ValueError('Independent formation numeric mismatch')


def same(actual,expected):
    if set(actual)!=set(expected):raise ValueError('Formation fields differ')
    for key,value in expected.items():
        if isinstance(value,float):close(actual[key],value)
        elif actual[key]!=value:raise ValueError('Formation metadata/decision differs: '+key)


def good(alias,prior):
    return f"""coalesce({alias}.variants=1 AND {alias}.price>0 AND isfinite({alias}.price)
      AND {alias}.priceflag='TR' AND {alias}.trading_status='A' AND {alias}.conditional_type='RW'
      AND {alias}.previous_price>0 AND isfinite({alias}.previous_price) AND {alias}.previous_priceflag='TR'
      AND {alias}.previous_date={prior}.date AND isfinite({alias}.ret) AND {alias}.ret>=-1
      AND {alias}.missing_flag='NA' AND {alias}.duration_flag IN ('D1','D2','D3','D4','DU')
      AND {alias}.delisting_flag='N',false)"""


def main():
    manifest=json.loads((OUT/'formation_manifest.json').read_text())
    for name,value in json.loads((CONTROL/'formation_implementation_pre_signal_freeze.json').read_text())['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Frozen formation context changed')
    for name,value in manifest['payload_sha256'].items():
        if sha(OUT/name)!=value:raise ValueError('Formation payload changed')
    pairs=read(OUT/'news_supplier_pairs.jsonl.gz');role_keys={(r['signal_index'],r[k]) for r in pairs for k in ('supplier_permno','customer_permno')}
    suppliers=defaultdict(list)
    for row in pairs:suppliers[row['signal_index'],row['supplier_permno']].append(row)
    values=defaultdict(list);raw_roles={};window_counts=Counter();verified=0;maximum_difference=0.
    work=OUT/'audit_formation_work.duckdb';temp=OUT/'formation_audit_temp'
    if work.exists():raise ValueError('Preserve audit working database')
    temp.mkdir(exist_ok=False)
    with duckdb.connect(str(work)) as db:
        db.execute("SET memory_limit='1GB'").fetchall();db.execute('SET threads=1').fetchall()
        db.execute('SET preserve_insertion_order=false').fetchall()
        db.execute("SET temp_directory='"+str(temp)+"'").fetchall();db.execute("SET max_temp_directory_size='3GB'").fetchall()
        for alias,name in [('prices','daily_inputs.duckdb'),('source','source_only.duckdb'),('formed','formation.duckdb')]:
            db.execute("ATTACH '"+str(OUT/name)+"' AS "+alias+' (READ_ONLY)').fetchall()
        db.execute("CREATE TEMP TABLE calendar AS SELECT * FROM read_csv(?,header=true,columns={session_index:'BIGINT',date:'DATE'})",[str(OUT/'calendar.csv')]).fetchall()
        db.execute("CREATE TEMP TABLE anchors AS SELECT DISTINCT signal_index,graph_period FROM read_json(?,format='newline_delimited',compression='gzip',columns={signal_index:'BIGINT',graph_period:'BIGINT'})",[str(OUT/'news_supplier_pairs.jsonl.gz')]).fetchall()
        for partition in range(64):
            db.execute('CREATE OR REPLACE TEMP TABLE d AS SELECT * FROM prices.daily WHERE permno%64='+str(partition)).fetchall()
            sql='''SELECT a.signal_index,a.graph_period,s.permno,s.sector,
                d0.permno,d1.permno,d2.permno,d0.ret,d1.ret,d2.ret,'''+good('d0','c1')+','+good('d1','c2')+','+good('d2','c3')+''',
                f.status,f.raw_return,f.sector
                FROM anchors a JOIN source.eligible_stocks s ON s.period=a.graph_period AND s.permno%64='''+str(partition)+'''
                JOIN calendar c0 ON c0.session_index=a.signal_index
                JOIN calendar c1 ON c1.session_index=a.signal_index-1
                JOIN calendar c2 ON c2.session_index=a.signal_index-2
                JOIN calendar c3 ON c3.session_index=a.signal_index-3
                LEFT JOIN d d0 ON d0.permno=s.permno AND d0.date=c0.date
                LEFT JOIN d d1 ON d1.permno=s.permno AND d1.date=c1.date
                LEFT JOIN d d2 ON d2.permno=s.permno AND d2.date=c2.date
                LEFT JOIN formed.stock_windows f ON f.signal_index=a.signal_index AND f.graph_period=a.graph_period AND f.permno=s.permno'''
            cursor=db.execute(sql)
            while True:
                batch=cursor.fetchmany(8192)
                if not batch:break
                for index,period,stock,sector,p0,p1,p2,r0,r1,r2,q0,q1,q2,status,actual,actual_sector in batch:
                    if p0 is None:expected='missing_current_observation'
                    elif p1 is None or p2 is None:expected='missing_signal_session'
                    elif not(q0 and q1 and q2):expected='invalid_source_observation'
                    else:expected='usable'
                    raw=None
                    if expected=='usable':
                        raw=((1+r2)*(1+r1)*(1+r0))-1
                        if not math.isfinite(raw):expected='nonfinite_compound';raw=None
                    if status!=expected or actual_sector!=sector:raise ValueError('Independent direct signal-window status/sector differs')
                    if raw is None:
                        if actual is not None:raise ValueError('Unavailable window filled')
                    else:
                        close(raw,actual);maximum_difference=max(maximum_difference,abs(raw-actual));values[index,sector].append(raw)
                        if (index,stock) in role_keys:raw_roles[index,stock]=(sector,raw)
                    window_counts[expected]+=1;verified+=1
            if partition%16==15:print(json.dumps(dict(stage='direct_window_source_partitions',completed=partition+1,total=64,verified_windows=verified)),flush=True)
        if verified!=db.execute('SELECT count(*) FROM formed.stock_windows').fetchone()[0] or dict(window_counts)!=manifest['stock_window_statuses']:raise ValueError('Window coverage/states')
        if db.execute('SELECT count(*) FROM (SELECT signal_index,permno FROM formed.stock_windows GROUP BY ALL HAVING count(*)<>1)').fetchone()[0]:raise ValueError('Duplicate window')
        industry={key:(len(rs),math.fsum(sorted(rs))/len(rs)) for key,rs in values.items()}
        stored_industry=db.execute('SELECT signal_index,sector,members,industry_return FROM formed.industry').fetchall()
        if len(stored_industry)!=len(industry):raise ValueError('Industry coverage')
        for index,sector,members,mean in stored_industry:
            n,expected=industry[index,sector]
            if n!=members:raise ValueError('Industry breadth')
            close(mean,expected)
        del values
        signals={}
        for key,(sector,raw) in raw_roles.items():
            n,mean=industry[key[0],sector]
            if n>=10:signals[key]=dict(sector=sector,residual=raw-mean,raw_return=raw,members=n,industry_return=mean)
        stored_roles=db.execute('SELECT signal_index,permno,sector,raw_return,members,industry_return,residual FROM formed.role_signals').fetchall()
        if len(stored_roles)!=len(signals):raise ValueError('Role signal coverage')
        for index,stock,sector,raw,n,mean,residual in stored_roles:
            expected=signals[index,stock]
            if sector!=expected['sector'] or n!=expected['members']:raise ValueError('Role signal metadata')
            for a,b in [(raw,expected['raw_return']),(mean,expected['industry_return']),(residual,expected['residual'])]:close(a,b)
        with (OUT/'calendar.csv').open() as stream:dates=[r['date'] for r in csv.DictReader(stream)]
        own=set()
        for row in read(ROOT/'output/earnings_release_source_inventory_v1/candidates.jsonl.gz'):
            stamp=dt.datetime.fromisoformat(row['acceptanceDateTime'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York'))
            effective=max(dt.date.fromisoformat(row['filingDate']),stamp.date())
            index=bisect.bisect_left(dates,(effective+dt.timedelta(days=1)).isoformat())
            if index<len(dates):own.add((index,row['cik']))
        expected_cohort=[];states=[]
        for (index,stock),links in sorted(suppliers.items()):
            meta=links[0];row=dict(signal_index=index,permno=stock,cik=meta['supplier_cik'],gvkey=meta['supplier_gvkey'],
                signal_date=meta['signal_date'],graph_date=meta['graph_date'],graph_period=meta['graph_period'],
                entry_index=index+1,entry_date=meta['entry_date'],exit_index=index+6,exit_date=meta['exit_date'],sleeve=(index+1)%5)
            if {(index,row['cik']),(index-1,row['cik']),(index-2,row['cik'])}&own:status='own_filing_anchor_in_signal_window'
            elif (index,stock) not in signals:status='own_price_residual_unavailable'
            else:
                customer={r['customer_cik']:signals[index,r['customer_permno']]['residual'] for r in links if (index,r['customer_permno']) in signals}
                if not customer:status='customer_price_residual_unavailable'
                else:
                    status='pre_sector_common_cohort'
                    row.update(sector=signals[index,stock]['sector'],own_signal=signals[index,stock]['residual'],
                        customer_signal=math.fsum(sorted(customer.values()))/len(customer),available_news_customers=len(customer),known_news_customers=len(links))
                    expected_cohort.append(row)
            row['status']=status;states.append(row)
        actual_states=read(OUT/'supplier_signal_states.jsonl.gz')
        if len(states)!=len(actual_states):raise ValueError('Supplier state coverage')
        for a,b in zip(actual_states,states):same(a,b)
        if dict(Counter(r['status'] for r in states))!=manifest['supplier_day_states']:raise ValueError('Supplier exclusions')
        cohort_path=OUT/'audit_cohort_work.jsonl.gz'
        with gzip.open(cohort_path,'wt') as stream:
            for r in expected_cohort:stream.write(json.dumps({k:r[k] for k in ('signal_index','permno','sector','customer_signal','own_signal')})+'\n')
        db.execute("CREATE TEMP TABLE independent_cohort AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip')",[str(cohort_path)]).fetchall()
        db.execute('''CREATE TABLE expected_targets AS WITH counts AS (
                SELECT *,count(*) OVER(PARTITION BY signal_index,sector) AS industry_n FROM independent_cohort),
            ranked AS (SELECT *,count(*) OVER(PARTITION BY signal_index) AS cohort_n,
                floor(industry_n/5)::BIGINT AS industry_quintile_n,
                row_number() OVER(PARTITION BY signal_index,sector ORDER BY customer_signal DESC,permno) AS customer_rank,
                row_number() OVER(PARTITION BY signal_index,sector ORDER BY own_signal DESC,permno) AS own_rank
                FROM counts WHERE industry_n>=5),
            weighted AS (SELECT *,CASE WHEN customer_rank<=industry_quintile_n AND customer_signal>0
                THEN least(1.0*industry_n/cohort_n/industry_quintile_n,.05) ELSE 0 END AS customer_weight FROM ranked),
            budgeted AS (SELECT *,sum(customer_weight) OVER(PARTITION BY signal_index,sector) AS industry_equity_budget,
                count(*) FILTER(WHERE customer_weight>0) OVER(PARTITION BY signal_index,sector) AS industry_selected_n FROM weighted)
            SELECT *,CASE WHEN industry_selected_n>0 AND own_rank<=industry_selected_n
                THEN least(industry_equity_budget/industry_selected_n,.05) ELSE 0 END AS own_price_weight,
                least(industry_equity_budget/industry_n,.05) AS equal_weight FROM budgeted''').fetchall()
        fields=[r[0] for r in db.execute('DESCRIBE expected_targets').fetchall()]
        expected_targets={}
        rowmeta={(r['signal_index'],r['permno']):r for r in expected_cohort}
        for record in db.execute('SELECT * FROM expected_targets').fetchall():
            extra=dict(zip(fields,record));key=extra['signal_index'],extra['permno']
            expected_targets[key]=dict(rowmeta[key],**extra,status='formed_common_cohort')
        actual_targets=read(OUT/'formation_targets.jsonl.gz')
        if len(actual_targets)!=len(expected_targets):raise ValueError('Target coverage')
        seen=set()
        for row in actual_targets:
            key=row['signal_index'],row['permno']
            if key in seen or key not in expected_targets:raise ValueError('Duplicate/extra target')
            seen.add(key);same(row,expected_targets[key])
        if len(actual_targets)!=manifest['common_cohort_target_rows']:raise ValueError('Target summary')
    cohort_path.unlink();work.unlink()
    if not any(temp.iterdir()):temp.rmdir()
    paths=[Path(__file__),OUT/'formation_manifest.json',CONTROL/'formation_implementation_pre_signal_freeze.json',OUT/'independent_daily_input_audit.json']
    report=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,
        source_windows_verified=verified,maximum_independent_raw_return_difference=maximum_difference,
        sector_signal_groups_verified=len(industry),role_residuals_verified=len(signals),supplier_states_verified=len(states),
        planned_target_rows_verified=len(actual_targets),independent_SQL_ranks_and_weights_verified=True,
        own_news_censoring_boundaries_rebuilt=True,entry_or_holding_outcomes_used_for_selection=False,account_payoffs_computed=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in paths},
        scope='Direct three-date joins versus production LAG, independent Python compounding/sector/customer means and all-candidate own anchors, source-defined cohorts, SQL versus Python ranks/caps/control budgets, every planned metadata/weight row. No production signal/target helper import; source remains conditional historical data and no account payoff is audited.')
    (OUT/'independent_formation_audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
