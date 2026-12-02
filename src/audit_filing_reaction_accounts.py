"""Independent Decimal daily sleeve replay and exhaustive emitted-ledger checks."""
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import defaultdict,Counter
from decimal import Decimal as D,getcontext
from pathlib import Path
import duckdb
import numpy as np
from audit_wrds_customer_accounts import independent_budget

getcontext().prec=50
ROOT=Path(__file__).resolve().parents[1]
FORM=ROOT/'output/filing_customer_reaction_v1'
OUT=FORM/'accounts_v1'
CONTROL=ROOT/'data/acquired/filing_customer_reaction_20261127'
FEE=D('.0025')
MODES=('customer','equal','own_price','market','cash')
FIELDS=dict(customer='customer_weight',equal='equal_weight',own_price='own_price_weight')
PHASES=dict(development=(2010,2012),validation=(2013,2018),evaluation=(2019,2025))
UNIT_FIELDS={'ret','daily_return','monthly_return','gross_equity_exposure','turnover','target_weight','net_cagr','total_return',
             'monthly_volatility_annualized','max_daily_drawdown','average_gross_equity_exposure','known_prefix_average_gross_equity_exposure',
             'mean_monthly_improvement','lower_one_sided_98_75','net_cagr_improvement','sum_daily_turnover'}
MAX_ERROR=0.


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def decimal(value):return D(str(value))


def same(actual,expected,path=''):
    global MAX_ERROR
    if isinstance(expected,dict):
        a={str(k):v for k,v in actual.items()};b={str(k):v for k,v in expected.items()}
        if a.keys()!=b.keys():raise ValueError('Independent account fields differ: '+path)
        for key,value in b.items():same(a[key],value,path+'/'+key)
    elif isinstance(expected,(list,tuple)):
        if len(actual)!=len(expected):raise ValueError('Independent account row count differs: '+path)
        for a,b in zip(actual,expected):same(a,b,path)
    elif isinstance(expected,bool) or expected is None or isinstance(expected,str):
        if actual!=expected:raise ValueError('Independent account state differs: '+path)
    elif isinstance(expected,(D,float,int,np.integer)):
        if actual is None:raise ValueError('Independent numeric value missing: '+path)
        error=abs(decimal(actual)-decimal(expected));field=path.rsplit('/',1)[-1]
        tolerance=D('1e-10') if field in UNIT_FIELDS or 'weights/' in path else D('.0000005') if field in ('fees','fee') else D('.00005')
        if isinstance(expected,(int,np.integer)) and not isinstance(expected,bool):tolerance=D(0)
        if error>tolerance:raise ValueError(f'Independent account numeric mismatch {path}: {actual} versus {expected}')
        if tolerance>=D('.0000005'):MAX_ERROR=max(MAX_ERROR,float(error))
    else:raise ValueError('Unsupported independent account comparison')


def quote(row):
    if row is None:return 'missing_daily_observation'
    if row['variants']!=1:return 'ambiguous_daily_observation'
    if row['price'] is None or not math.isfinite(row['price']) or row['price']<=0:return 'invalid_actual_close'
    if row['priceflag']!='TR':return 'actual_closing_trade_unavailable'
    if (row['trading_status'],row['conditional_type'])!=('A','RW'):return 'not_active_regular_way'
    return None


def held(row,day,previous):
    if row is None:return 'missing_daily_observation'
    if row['variants']!=1:return 'ambiguous_daily_observation'
    if row['delisting_flag']!='N':return 'terminal_or_unknown_delisting_requires_payment_or_successor_evidence'
    error=quote(row)
    if error:return error
    if row['ret'] is None or not math.isfinite(row['ret']) or row['ret'] < -1:return 'invalid_daily_total_return'
    if row['missing_flag']!='NA':return 'daily_return_missing_flag_'+str(row['missing_flag'])
    if row['duration_flag'] not in {'D1','D2','D3','D4','DU'}:return 'not_single_session_return'
    if row['previous_date']!=day or row['previous_priceflag']!='TR':return 'previous_actual_session_unverified'
    price=row['previous_price']
    if price is None or not math.isfinite(price) or price<=0:return 'invalid_previous_price'
    p=decimal(price)
    if abs(p-previous)>max(D('.000005'),D('1e-8')*max(abs(p),abs(previous))):return 'previous_price_continuity_conflict'
    return None


def trace_key(row):return row['kind'],row['session_index'],row.get('sleeve'),row.get('permno')


def equity(indices,dates,factors,targets,prices,mode,emit):
    cash=[D(20000) for _ in range(5)];assets=[{} for _ in range(5)];last=[{} for _ in range(5)];entered=[{} for _ in range(5)]
    previous=D(100000);daily=[];unfilled=[];unresolved=[];fees=D(0);filled=set();quarters=set();allocations=orders=0;stopped=False
    for index in indices:
        day=dates[index]
        if stopped:daily.append(dict(session_index=index,date=day,nav=None,daily_return=None));continue
        bad=[]
        for sleeve in range(5):
            for stock,value in assets[sleeve].items():
                error=held(prices.get((stock,index)),dates[index-1],last[sleeve][stock])
                if error:bad.append(dict(session_index=index,date=day,sleeve=sleeve,permno=stock,reason=error,last_known_position_value=value,entry_index=entered[sleeve][stock]))
        if bad:unresolved.extend(bad);stopped=True;daily.append(dict(session_index=index,date=day,nav=None,daily_return=None));continue
        for sleeve in range(5):
            before=cash[sleeve];cash[sleeve]*=factors[index]
            if before:emit(dict(kind='cash_accrual',session_index=index,sleeve=sleeve,before=before,after=cash[sleeve]))
            marked={}
            for stock,value in assets[sleeve].items():
                row=prices[stock,index];after=value*(1+decimal(row['ret']))
                emit(dict(kind='held_return',session_index=index,sleeve=sleeve,permno=stock,before=value,ret=decimal(row['ret']),after=after))
                if after>0:marked[stock]=after;last[sleeve][stock]=decimal(row['price'])
            assets[sleeve]=marked;last[sleeve]={p:last[sleeve][p] for p in marked};entered[sleeve]={p:entered[sleeve][p] for p in marked}
        total_before=sum(cash)+sum(sum(a.values()) for a in assets);sleeve=index%5;weights={}
        for stock,weight in sorted(targets.get(index,{}).items()):
            if weight<=0:continue
            if index+5>indices[-1]:raise ValueError('Independent entry censoring')
            error=quote(prices.get((stock,index)))
            if error:unfilled.append(dict(session_index=index,date=day,sleeve=sleeve,permno=stock,target_weight=weight,reason=error))
            else:weights[stock]=weight;filled.add(stock)
        allocations+=len(weights);old=assets[sleeve];cash_before=cash[sleeve]
        new,newcash,fee=independent_budget(old,cash_before,weights)
        traded=sum(abs(new.get(p,D(0))-old.get(p,D(0))) for p in set(old)|set(new))
        orders+=sum(abs(new.get(p,D(0))-old.get(p,D(0)))>D('1e-8') for p in set(old)|set(new))
        if traded>D('1e-8') and new:quarters.add(int(day[:4])*4+(int(day[5:7])-1)//3)
        emit(dict(kind='rebalance',session_index=index,sleeve=sleeve,cash_before=cash_before,cash_after=newcash,assets_before=old,
            assets_after=new,filled_weights=weights,fee=fee,traded_notional=traded))
        assets[sleeve]=new;cash[sleeve]=newcash;last[sleeve]={p:decimal(prices[p,index]['price']) for p in new};entered[sleeve]={p:index for p in new}
        day_fee=fee;day_traded=traded
        if index==indices[-1]:
            for j in range(5):
                if assets[j]:
                    value=sum(assets[j].values());charge=FEE*value
                    emit(dict(kind='phase_final_liquidation',session_index=index,sleeve=j,assets=assets[j],fee=charge))
                    orders+=len(assets[j]);cash[j]+=value-charge;assets[j]={};last[j]={};entered[j]={};day_fee+=charge;day_traded+=value
        stock=sum(sum(a.values()) for a in assets);money=sum(cash);nav=stock+money;fees+=day_fee
        daily.append(dict(session_index=index,date=day,nav=nav,daily_return=nav/previous-1,equity=stock,cash=money,gross_equity_exposure=stock/nav,
            fees=day_fee,traded_notional=day_traded,turnover=day_traded/total_before));previous=nav
    return dict(mode=mode,daily=daily,unfilled=unfilled,unresolved=unresolved,complete_account=not stopped,fees=fees,filled_stocks=sorted(filled),
        filled_allocations=allocations,orders_with_positive_notional=orders,populated_trading_quarters=sorted(quarters),final_nav=previous if not stopped else None,last_known_nav=previous)


def control(indices,dates,factors,market,mode,emit):
    cash=D(100000);stock=D(0);previous=cash;fees=D(0);stopped=False;daily=[];unresolved=[]
    for index in indices:
        day=dates[index]
        if stopped:daily.append(dict(session_index=index,date=day,nav=None,daily_return=None));continue
        cash*=factors[index];fee=D(0);traded=D(0)
        if stock:
            row=market.get(index)
            if row is None or row['variants']!=1 or row['market_return'] is None or not math.isfinite(row['market_return']) or row['market_return'] < -1:
                unresolved.append(dict(session_index=index,date=day,reason='unverified_market_total_return'));stopped=True
                daily.append(dict(session_index=index,date=day,nav=None,daily_return=None));continue
            before=stock;stock*=1+decimal(row['market_return']);emit(dict(kind='market_return',session_index=index,before=before,ret=decimal(row['market_return']),after=stock))
        if mode=='market' and index==indices[0]:stock=cash/(1+FEE);fee=cash-stock;cash=D(0);traded=stock
        if mode=='market' and index==indices[-1]:charge=FEE*stock;fee+=charge;traded+=stock;cash+=stock-charge;stock=D(0)
        nav=cash+stock;fees+=fee
        daily.append(dict(session_index=index,date=day,nav=nav,daily_return=nav/previous-1,equity=stock,cash=cash,gross_equity_exposure=stock/nav,
            fees=fee,traded_notional=traded,turnover=traded/(nav+fee)));previous=nav
    return dict(mode=mode,daily=daily,unfilled=[],unresolved=unresolved,complete_account=not stopped,fees=fees,filled_stocks=[],
        filled_allocations=1 if mode=='market' else 0,orders_with_positive_notional=(2 if not stopped else 1) if mode=='market' else 0,
        populated_trading_quarters=[],final_nav=previous if not stopped else None,last_known_nav=previous)


def summary(book):
    groups=defaultdict(list)
    for r in book['daily']:groups[r['date'][:7]].append(r)
    previous=D(100000);monthly=[]
    for month,rows in sorted(groups.items()):
        value=rows[-1]['nav'] if all(r['nav'] is not None for r in rows) else None
        monthly.append(dict(month=month,nav=value,monthly_return=value/previous-1 if value is not None else None))
        if value is not None:previous=value
    book['monthly']=monthly;known=[r for r in book['daily'] if r['nav'] is not None]
    result=dict(complete_account=book['complete_account'],known_days=len(known),scheduled_days=len(book['daily']),
        known_complete_months=sum(r['nav'] is not None for r in monthly),scheduled_months=len(monthly),last_known_date=known[-1]['date'] if known else None,
        last_known_nav=book['last_known_nav'],first_unresolved=book['unresolved'][0] if book['unresolved'] else None,fees=book['fees'],
        unfilled_orders=len(book['unfilled']),distinct_filled_stocks=len(book['filled_stocks']),filled_allocations=book['filled_allocations'],
        orders_with_positive_notional=book['orders_with_positive_notional'],gross_traded_notional=sum(r['traded_notional'] for r in known),
        sum_daily_turnover=sum(r['turnover'] for r in known),
        known_prefix_average_gross_equity_exposure=float(sum(r['gross_equity_exposure'] for r in known)/len(known)) if known else None,
        populated_trading_quarters=len(book['populated_trading_quarters']))
    if book['complete_account']:
        nav=np.array([100000.]+[float(r['nav']) for r in book['daily']]);returns=np.array([float(r['monthly_return']) for r in monthly])
        result.update(final_nav=book['final_nav'],net_cagr=float((book['final_nav']/D(100000))**(D(12)/len(monthly))-1),
            total_return=float(book['final_nav']/D(100000)-1),monthly_volatility_annualized=float(np.std(returns,ddof=1)*math.sqrt(12)),
            max_daily_drawdown=float(np.min(nav/np.maximum.accumulate(nav)-1)),average_gross_equity_exposure=float(sum(r['gross_equity_exposure'] for r in known)/len(known)))
    return result


def main():
    results=json.loads((OUT/'account_results.json').read_text())
    for name,value in json.loads((CONTROL/'accounts_implementation_pre_payoff_freeze.json').read_text())['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Pre-payoff source/code changed')
    if sha(OUT/'evaluation_freeze.json')!=results['evaluation_freeze_sha256']:raise ValueError('Evaluation context changed')
    with (FORM/'calendar.csv').open() as stream:dates={int(r['session_index']):r['date'] for r in csv.DictReader(stream)}
    counts=Counter(d[:7] for d in dates.values());rf={}
    with (ROOT/'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv').open(encoding='utf-8-sig',newline='') as stream:
        for r in csv.DictReader(stream):rf[f"{int(r['year'])}-{int(r['month']):02}"]=D(r['R_F'])/100
    factors={i:(1+rf[day[:7]])**(D(1)/counts[day[:7]]) for i,day in dates.items() if '2010-01-01'<=day<='2025-12-31'}
    targets={m:defaultdict(dict) for m in FIELDS}
    with gzip.open(FORM/'formation_targets.jsonl.gz','rt') as stream:
        for r in map(json.loads,stream):
            for mode,field in FIELDS.items():
                if r[field]>0:targets[mode][r['entry_index']][r['permno']]=decimal(r[field])
    with duckdb.connect() as db:
        db.execute("SET memory_limit='1GB'").fetchall();db.execute('SET threads=1').fetchall()
        db.execute("ATTACH '"+str(FORM/'daily_inputs.duckdb')+"' AS data (READ_ONLY)").fetchall()
        db.execute("CREATE TEMP TABLE calendar AS SELECT * FROM read_csv(?,header=true,columns={session_index:'BIGINT',date:'DATE'})",[str(FORM/'calendar.csv')]).fetchall()
        db.execute("CREATE TEMP TABLE planned AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',columns={signal_index:'BIGINT',permno:'BIGINT',customer_weight:'DOUBLE',equal_weight:'DOUBLE',own_price_weight:'DOUBLE'}) WHERE customer_weight>0 OR equal_weight>0 OR own_price_weight>0",[str(FORM/'formation_targets.jsonl.gz')]).fetchall()
        db.execute('''CREATE TEMP TABLE needed AS SELECT DISTINCT p.permno,c.session_index,c.date FROM calendar c JOIN planned p
            ON c.session_index>p.signal_index AND c.session_index<=p.signal_index+6''').fetchall()
        cursor=db.execute('SELECT c.session_index,d.* FROM needed c JOIN data.daily d ON d.permno=c.permno AND d.date=c.date')
        columns=[r[0] for r in cursor.description];prices={}
        for values in cursor.fetchall():
            r=dict(zip(columns,values));key=r['permno'],r.pop('session_index');r['date']=r['date'].isoformat();r['previous_date']=r['previous_date'].isoformat() if r['previous_date'] else None
            if key in prices:
                if r['variants']>1 and prices[key]['variants']>1:continue
                raise ValueError('Source key duplication')
            prices[key]=r
        market={i:dict(market_return=r,variants=n) for i,r,n in db.execute('SELECT c.session_index,m.market_return,m.variants FROM calendar c JOIN data.market m ON m.date=c.date').fetchall()}
    rng=np.random.Generator(np.random.PCG64(17));starts=rng.integers(0,73,size=(5000,7))
    matrix=(starts[:,:,None]+np.arange(12)).reshape(5000,84)
    if not np.array_equal(matrix,np.load(OUT/'bootstrap_indices.npy',allow_pickle=False)) or sha(OUT/'bootstrap_indices.npy')!=results['bootstrap_sha256']:raise ValueError('Fixed bootstrap draws')
    reports={};trace_rows=0;dust_rows=0;primary_books=None;primary_summaries=None
    for phase,(first,last_year) in PHASES.items():
        fileinfo=results['account_files'][phase];path=ROOT/fileinfo['path'];trace_path=OUT/(phase+'_account_trace.jsonl.gz')
        if sha(path)!=fileinfo['sha256'] or sha(trace_path)!=fileinfo['trace_sha256']:raise ValueError('Scored account artifact changed')
        actual_books=json.loads(path.read_text());traces=defaultdict(dict)
        with gzip.open(trace_path,'rt') as stream:
            for row in map(json.loads,stream):
                if row.pop('phase')!=phase:raise ValueError('Trace phase')
                mode=row.pop('mode');key=trace_key(row)
                if key in traces[mode]:raise ValueError('Duplicate trace event')
                traces[mode][key]=row;trace_rows+=1
        indices=[i for i,day in dates.items() if str(first)+'-01-01'<=day<=str(last_year)+'-12-31'];books={};summaries={};reports[phase]={}
        for mode in MODES:
            actual_trace=traces[mode]
            def emit(expected):
                key=trace_key(expected);actual=actual_trace.pop(key,None)
                if actual is None:
                    if expected['kind']=='cash_accrual' and max(abs(expected['before']),abs(expected['after']))<D('.00005'):return
                    raise ValueError('Independent trace event missing')
                same(actual,expected)
            expected=equity(indices,dates,factors,targets[mode],prices,mode,emit) if mode in FIELDS else control(indices,dates,factors,market,mode,emit)
            sums=summary(expected);same(actual_books[mode],expected);same(results['phase_summaries'][phase][mode],sums)
            for row in actual_trace.values():
                if row['kind']!='cash_accrual' or max(abs(row['before']),abs(row['after']))>=.00005:raise ValueError('Unmatched non-dust trace event')
                if not math.isclose(row['after'],row['before']*float(factors[row['session_index']]),rel_tol=1e-12,abs_tol=1e-20):raise ValueError('Dust cash rate')
                dust_rows+=1
            reports[phase][mode]=dict(complete=expected['complete_account'],known_days=sums['known_days'],known_months=sums['known_complete_months'],
                unfilled=len(expected['unfilled']),unresolved=len(expected['unresolved']))
            books[mode]=expected;summaries[mode]=sums
            print(json.dumps(dict(phase=phase,mode=mode,independent_Decimal_replay_passed=True,known_days=sums['known_days'])),flush=True)
        if phase=='evaluation':primary_books=books;primary_summaries=summaries
    compared={};customer=primary_books['customer']
    for mode in ('equal','own_price','market','cash'):
        if not customer['complete_account'] or not primary_books[mode]['complete_account']:
            compared[mode]=dict(assessable=False,reason='incomplete_fixed_period_account');continue
        delta=np.array([float(a['monthly_return']-b['monthly_return']) for a,b in zip(customer['monthly'],primary_books[mode]['monthly'])])
        compared[mode]=dict(assessable=True,mean_monthly_improvement=float(np.mean(delta)),lower_one_sided_98_75=float(np.partition(delta[matrix].mean(1),62)[62]),
            net_cagr_improvement=primary_summaries['customer']['net_cagr']-primary_summaries[mode]['net_cagr'])
    breadth=customer['complete_account'] and len(customer['filled_stocks'])>=100 and len(customer['populated_trading_quarters'])>=20 and primary_summaries['customer'].get('average_gross_equity_exposure',0)>=.2
    candidate=breadth and primary_summaries['customer'].get('net_cagr',-1)>0 and all(r['assessable'] and r['mean_monthly_improvement']>0 and r['lower_one_sided_98_75']>0 and r['net_cagr_improvement']>0 for r in compared.values())
    same(results['primary_screen'],dict(comparisons=compared,breadth_pass=bool(breadth),numerical_candidate_screen_pass=bool(candidate)))
    paths=[Path(__file__),ROOT/'src/audit_wrds_customer_accounts.py',OUT/'account_results.json',OUT/'evaluation_freeze.json',CONTROL/'accounts_implementation_pre_payoff_freeze.json']
    report=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,all_fifteen_phase_book_accounts_verified=True,
        complete_and_unknown_daily_states_verified=True,emitted_trace_rows_verified=trace_rows,bounded_cash_dust_trace_rows=dust_rows,
        maximum_money_difference=MAX_ERROR,phase_books=reports,primary_comparisons_and_candidate_decision_verified=True,
        primary_candidate_pass_confirmed=bool(candidate),cash_receipts_capacity_or_live_fills_verified=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in paths},
        scope='Independent50-digit Decimal sleeve balances, signed-piecewise fee budgets versus production bisection, source quote/return/previous-price gates, fills, trace records, every known/unknown day and month, summaries, fixed PCG64 block draws and screen state. Reuses the previously separately audited compact/raw inputs and target formation; no production account helper import. Not corporate-action cash-receipt or live-execution proof.')
    (OUT/'independent_account_audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
