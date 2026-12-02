"""Five independent rotating sleeves; fixed source failures stop the account."""
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import defaultdict,Counter
from pathlib import Path
import duckdb
import numpy as np
from wrds_customer_momentum_accounts_recovered import rebalance

ROOT=Path(__file__).resolve().parents[1]
FORM=ROOT/'output/filing_customer_reaction_v1'
OUT=FORM/'accounts_v1'
CONTROL=ROOT/'data/acquired/filing_customer_reaction_20261127'
COST=.0025
MODES=('customer','equal','own_price','market','cash')
WEIGHT_FIELDS={'customer':'customer_weight','equal':'equal_weight','own_price':'own_price_weight'}
PHASES={'development':(2010,2012),'validation':(2013,2018),'evaluation':(2019,2025)}


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def quote_error(row):
    if row is None:return 'missing_daily_observation'
    if row['variants']!=1:return 'ambiguous_daily_observation'
    if row['price'] is None or not math.isfinite(row['price']) or row['price']<=0:return 'invalid_actual_close'
    if row['priceflag']!='TR':return 'actual_closing_trade_unavailable'
    if row['trading_status']!='A' or row['conditional_type']!='RW':return 'not_active_regular_way'
    return None


def holding_error(row,previous_date,previous_price):
    if row is None:return 'missing_daily_observation'
    if row['variants']!=1:return 'ambiguous_daily_observation'
    if row['delisting_flag']!='N':return 'terminal_or_unknown_delisting_requires_payment_or_successor_evidence'
    error=quote_error(row)
    if error:return error
    value=row['ret']
    if value is None or not math.isfinite(value) or value < -1:return 'invalid_daily_total_return'
    if row['missing_flag']!='NA':return 'daily_return_missing_flag_'+str(row['missing_flag'])
    if row['duration_flag'] not in ('D1','D2','D3','D4','DU'):return 'not_single_session_return'
    if row['previous_date']!=previous_date or row['previous_priceflag']!='TR':return 'previous_actual_session_unverified'
    price=row['previous_price']
    if price is None or not math.isfinite(price) or price<=0:return 'invalid_previous_price'
    if not math.isclose(price,previous_price,rel_tol=1e-8,abs_tol=5e-6):return 'previous_price_continuity_conflict'
    return None


def simulate_equity(indices,dates,day_factors,targets,prices,mode,emit=lambda record:None):
    sleeves=[dict(cash=20000.,assets={},last_price={},entry_index={}) for _ in range(5)]
    records=[];unfilled=[];unresolved=[];filled=set();quarters=set();fees=0.;failed=False;previous=100000.
    filled_allocations=orders=0
    for index in indices:
        date=dates[index]
        if failed:records.append(dict(session_index=index,date=date,nav=None,daily_return=None));continue
        bad=[]
        for sleeve_number,sleeve in enumerate(sleeves):
            for stock in sleeve['assets']:
                error=holding_error(prices.get((stock,index)),dates[index-1],sleeve['last_price'][stock])
                if error:bad.append(dict(session_index=index,date=date,sleeve=sleeve_number,permno=stock,reason=error,
                    last_known_position_value=sleeve['assets'][stock],entry_index=sleeve['entry_index'][stock]))
        if bad:
            unresolved.extend(bad);failed=True;records.append(dict(session_index=index,date=date,nav=None,daily_return=None));continue
        for sleeve_number,sleeve in enumerate(sleeves):
            cash_before=sleeve['cash'];sleeve['cash']*=day_factors[index]
            if cash_before:emit(dict(kind='cash_accrual',session_index=index,sleeve=sleeve_number,before=cash_before,after=sleeve['cash']))
            remaining={}
            for stock,before in sleeve['assets'].items():
                source=prices[stock,index];after=before*(1+source['ret'])
                emit(dict(kind='held_return',session_index=index,sleeve=sleeve_number,permno=stock,before=before,ret=source['ret'],after=after))
                if after>0:remaining[stock]=after;sleeve['last_price'][stock]=source['price']
            sleeve['assets']=remaining
            sleeve['last_price']={p:sleeve['last_price'][p] for p in remaining}
            sleeve['entry_index']={p:sleeve['entry_index'][p] for p in remaining}
        pretrade=math.fsum(s['cash']+math.fsum(s['assets'].values()) for s in sleeves)
        number=index%5;sleeve=sleeves[number];desired=targets.get(index,{});valid={}
        for stock,weight in sorted(desired.items()):
            if weight<=0:continue
            if index+5>indices[-1]:raise ValueError('Entry violates frozen phase-end horizon')
            error=quote_error(prices.get((stock,index)))
            if error:unfilled.append(dict(session_index=index,date=date,sleeve=number,permno=stock,target_weight=weight,reason=error))
            else:valid[stock]=weight;filled.add(stock)
        filled_allocations+=len(valid)
        before_assets=sleeve['assets'];cash_before=sleeve['cash']
        after_assets,cash_after,fee,_=rebalance(before_assets,cash_before,valid,COST)
        traded=math.fsum(abs(after_assets.get(p,0)-before_assets.get(p,0)) for p in set(before_assets)|set(after_assets))
        orders+=sum(abs(after_assets.get(p,0)-before_assets.get(p,0))>1e-8 for p in set(before_assets)|set(after_assets))
        if traded>1e-8 and after_assets:quarters.add(int(date[:4])*4+(int(date[5:7])-1)//3)
        emit(dict(kind='rebalance',session_index=index,sleeve=number,cash_before=cash_before,cash_after=cash_after,
            assets_before=before_assets,assets_after=after_assets,filled_weights=valid,fee=fee,traded_notional=traded))
        sleeve.update(cash=cash_after,assets=after_assets,last_price={p:prices[p,index]['price'] for p in after_assets},
                      entry_index={p:index for p in after_assets})
        day_fee=fee;day_traded=traded
        if index==indices[-1]:
            # Normally all sleeves have matured; retain an explicit terminal guard.
            for j,s in enumerate(sleeves):
                if s['assets']:
                    value=math.fsum(s['assets'].values());charge=COST*value
                    liquidation_orders=len(s['assets'])
                    emit(dict(kind='phase_final_liquidation',session_index=index,sleeve=j,assets=s['assets'],fee=charge))
                    s['cash']+=value-charge;s.update(assets={},last_price={},entry_index={})
                    day_fee+=charge;day_traded+=value
                    orders+=liquidation_orders
        equity=math.fsum(math.fsum(s['assets'].values()) for s in sleeves);cash=math.fsum(s['cash'] for s in sleeves);nav=equity+cash
        if not math.isfinite(nav) or nav<=0 or cash < -1e-7:raise ValueError('Invalid sleeve cash/NAV')
        fees+=day_fee
        records.append(dict(session_index=index,date=date,nav=nav,daily_return=nav/previous-1,equity=equity,cash=cash,
            gross_equity_exposure=equity/nav,fees=day_fee,traded_notional=day_traded,turnover=day_traded/pretrade))
        previous=nav
    return dict(mode=mode,daily=records,unfilled=unfilled,unresolved=unresolved,complete_account=not failed,
        fees=fees,filled_stocks=sorted(filled),filled_allocations=filled_allocations,orders_with_positive_notional=orders,
        populated_trading_quarters=sorted(quarters),
        final_nav=previous if not failed else None,last_known_nav=previous)


def simulate_control(indices,dates,day_factors,market,mode,emit=lambda record:None):
    cash=100000.;asset=0.;previous=cash;fees=0.;failed=False;records=[];unresolved=[]
    for index in indices:
        date=dates[index]
        if failed:records.append(dict(session_index=index,date=date,nav=None,daily_return=None));continue
        cash*=day_factors[index];fee=0.;traded=0.
        if asset:
            row=market.get(index)
            if row is None or row['variants']!=1 or row['market_return'] is None or not math.isfinite(row['market_return']) or row['market_return'] < -1:
                unresolved.append(dict(session_index=index,date=date,reason='unverified_market_total_return'));failed=True
                records.append(dict(session_index=index,date=date,nav=None,daily_return=None));continue
            before=asset;asset*=1+row['market_return']
            emit(dict(kind='market_return',session_index=index,before=before,ret=row['market_return'],after=asset))
        if mode=='market' and index==indices[0]:
            asset=cash/(1+COST);fee=cash-asset;cash=0.;traded=asset
        if mode=='market' and index==indices[-1]:
            charge=COST*asset;fee+=charge;traded+=asset;cash+=asset-charge;asset=0.
        nav=cash+asset;fees+=fee
        records.append(dict(session_index=index,date=date,nav=nav,daily_return=nav/previous-1,equity=asset,cash=cash,
            gross_equity_exposure=asset/nav,fees=fee,traded_notional=traded,turnover=traded/(nav+fee)))
        previous=nav
    return dict(mode=mode,daily=records,unfilled=[],unresolved=unresolved,complete_account=not failed,fees=fees,
        filled_stocks=[],filled_allocations=1 if mode=='market' else 0,orders_with_positive_notional=(2 if not failed else 1) if mode=='market' else 0,
        populated_trading_quarters=[],final_nav=previous if not failed else None,last_known_nav=previous)


def summarize(book):
    rows=book['daily'];months=defaultdict(list)
    for row in rows:months[row['date'][:7]].append(row)
    previous=100000.;monthly=[]
    for month,days in sorted(months.items()):
        known=all(r['nav'] is not None for r in days)
        end=days[-1]['nav'] if known else None
        monthly.append(dict(month=month,nav=end,monthly_return=end/previous-1 if known else None))
        if known:previous=end
    book['monthly']=monthly
    known=[r for r in rows if r['nav'] is not None]
    summary=dict(complete_account=book['complete_account'],known_days=len(known),scheduled_days=len(rows),
        known_complete_months=sum(r['nav'] is not None for r in monthly),scheduled_months=len(monthly),
        last_known_date=known[-1]['date'] if known else None,last_known_nav=book['last_known_nav'],
        first_unresolved=book['unresolved'][0] if book['unresolved'] else None,fees=book['fees'],
        unfilled_orders=len(book['unfilled']),distinct_filled_stocks=len(book['filled_stocks']),
        filled_allocations=book['filled_allocations'],orders_with_positive_notional=book['orders_with_positive_notional'],
        gross_traded_notional=math.fsum(r['traded_notional'] for r in known),
        sum_daily_turnover=math.fsum(r['turnover'] for r in known),
        known_prefix_average_gross_equity_exposure=float(np.mean([r['gross_equity_exposure'] for r in known])) if known else None,
        populated_trading_quarters=len(book['populated_trading_quarters']))
    if book['complete_account']:
        nav=np.array([100000.]+[r['nav'] for r in rows]);returns=np.array([r['monthly_return'] for r in monthly])
        summary.update(final_nav=book['final_nav'],net_cagr=float((book['final_nav']/100000.)**(12/len(monthly))-1),
            total_return=book['final_nav']/100000.-1,monthly_volatility_annualized=float(np.std(returns,ddof=1)*math.sqrt(12)),
            max_daily_drawdown=float(np.min(nav/np.maximum.accumulate(nav)-1)),
            average_gross_equity_exposure=float(np.mean([r['gross_equity_exposure'] for r in rows])))
    return summary


def bootstrap_draws():
    rng=np.random.default_rng(17);matrix=[]
    for _ in range(5000):
        values=[]
        while len(values)<84:
            start=int(rng.integers(0,73));values.extend(range(start,start+12))
        matrix.append(values[:84])
    return np.array(matrix,dtype=np.int16)


def comparisons(books,summaries,draws):
    customer=books['customer'];result={}
    for mode in ('equal','own_price','market','cash'):
        if not customer['complete_account'] or not books[mode]['complete_account']:
            result[mode]=dict(assessable=False,reason='incomplete_fixed_period_account');continue
        a=np.array([r['monthly_return'] for r in customer['monthly']]);b=np.array([r['monthly_return'] for r in books[mode]['monthly']])
        if len(a)!=84 or len(b)!=84:raise ValueError('Not the fixed84-month primary comparison')
        delta=a-b;lower=float(np.sort(delta[draws].mean(axis=1))[62])
        result[mode]=dict(assessable=True,mean_monthly_improvement=float(delta.mean()),lower_one_sided_98_75=lower,
            net_cagr_improvement=summaries['customer']['net_cagr']-summaries[mode]['net_cagr'])
    breadth=(customer['complete_account'] and len(customer['filled_stocks'])>=100 and len(customer['populated_trading_quarters'])>=20
             and summaries['customer'].get('average_gross_equity_exposure',0)>=.2)
    passes=(breadth and summaries['customer'].get('net_cagr',-1)>0 and all(r['assessable'] and r['mean_monthly_improvement']>0
        and r['lower_one_sided_98_75']>0 and r['net_cagr_improvement']>0 for r in result.values()))
    return dict(comparisons=result,breadth_pass=bool(breadth),numerical_candidate_screen_pass=bool(passes))


def main():
    freeze=CONTROL/'accounts_implementation_pre_payoff_freeze.json'
    for name,value in json.loads(freeze.read_text())['hashes'].items():
        if sha(ROOT/name)!=value:raise ValueError('Frozen account context changed')
    if not json.loads((FORM/'independent_formation_audit.json').read_text())['passed']:raise ValueError('Independent target audit required')
    for name,value in json.loads((FORM/'formation_manifest.json').read_text())['payload_sha256'].items():
        if sha(FORM/name)!=value:raise ValueError('Planned formation changed')
    OUT.mkdir(exist_ok=False)
    (OUT/'evaluation_freeze.json').write_text(json.dumps(dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),payoffs_scored=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),freeze,FORM/'formation_manifest.json',FORM/'independent_formation_audit.json']}),indent=2)+'\n')
    with (FORM/'calendar.csv').open() as stream:dates={int(r['session_index']):r['date'] for r in csv.DictReader(stream)}
    month_counts=Counter(date[:7] for date in dates.values());rf={}
    with (ROOT/'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv').open(encoding='utf-8-sig',newline='') as stream:
        for r in csv.DictReader(stream):
            month=f"{int(r['year'])}-{int(r['month']):02}";value=float(r['R_F'])/100
            if month in rf or not math.isfinite(value) or value<=-1:raise ValueError('Invalid/duplicate cash proxy month')
            rf[month]=value
    factors={i:(1+rf[date[:7]])**(1/month_counts[date[:7]]) for i,date in dates.items() if '2010-01-01'<=date<='2025-12-31'}
    target={mode:defaultdict(dict) for mode in WEIGHT_FIELDS}
    with gzip.open(FORM/'formation_targets.jsonl.gz','rt') as stream:
        for r in map(json.loads,stream):
            if dates[r['entry_index']]!=r['entry_date'] or r['exit_index']!=r['entry_index']+5 or r['signal_index']+1!=r['entry_index']:raise ValueError('Target clock')
            for mode,field in WEIGHT_FIELDS.items():
                if r[field]>0:target[mode][r['entry_index']][r['permno']]=r[field]
    with duckdb.connect() as db:
        db.execute("SET memory_limit='1GB'").fetchall();db.execute('SET threads=1').fetchall()
        db.execute("ATTACH '"+str(FORM/'daily_inputs.duckdb')+"' AS prices (READ_ONLY)").fetchall()
        db.execute("CREATE TEMP TABLE calendar AS SELECT * FROM read_csv(?,header=true,columns={session_index:'BIGINT',date:'DATE'})",[str(FORM/'calendar.csv')]).fetchall()
        db.execute("CREATE TEMP TABLE planned AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',columns={entry_index:'BIGINT',exit_index:'BIGINT',permno:'BIGINT',customer_weight:'DOUBLE',equal_weight:'DOUBLE',own_price_weight:'DOUBLE'}) WHERE greatest(customer_weight,equal_weight,own_price_weight)>0",[str(FORM/'formation_targets.jsonl.gz')]).fetchall()
        db.execute('''CREATE TEMP TABLE needed AS SELECT DISTINCT p.permno,c.session_index,c.date FROM planned p
            JOIN calendar c ON c.session_index BETWEEN p.entry_index AND p.exit_index''').fetchall()
        cursor=db.execute('SELECT c.session_index,d.* FROM prices.daily d JOIN needed c ON c.permno=d.permno AND c.date=d.date')
        fields=[d[0] for d in cursor.description];prices={}
        for values in cursor.fetchall():
            row=dict(zip(fields,values));key=row['permno'],row.pop('session_index')
            row['date']=row['date'].isoformat();row['previous_date']=row['previous_date'].isoformat() if row['previous_date'] else None
            if key in prices:
                if row['variants']>1 and prices[key]['variants']>1:continue
                raise ValueError('Unexpected duplicate held source key')
            prices[key]=row
        market={i:dict(market_return=r,variants=n) for i,r,n in db.execute('SELECT c.session_index,m.market_return,m.variants FROM prices.market m JOIN calendar c ON c.date=m.date').fetchall()}
    matrix=bootstrap_draws();np.save(OUT/'bootstrap_indices.npy',matrix,allow_pickle=False)
    summaries={};primary=None;account_files={}
    for phase,(first,last) in PHASES.items():
        indices=[i for i,date in dates.items() if str(first)+'-01-01'<=date<=str(last)+'-12-31'];books={};summaries[phase]={}
        with gzip.open(OUT/(phase+'_account_trace.jsonl.gz'),'wt') as trace:
            for mode in MODES:
                def emit(record):trace.write(json.dumps(dict(record,phase=phase,mode=mode),sort_keys=True,allow_nan=False)+'\n')
                book=(simulate_equity(indices,dates,factors,target[mode],prices,mode,emit) if mode in WEIGHT_FIELDS
                      else simulate_control(indices,dates,factors,market,mode,emit))
                summaries[phase][mode]=summarize(book);books[mode]=book
                print(json.dumps(dict(phase=phase,mode=mode,complete_account=book['complete_account'],known_days=summaries[phase][mode]['known_days'])),flush=True)
        path=OUT/(phase+'_accounts.json');path.write_text(json.dumps(books,indent=2,allow_nan=False)+'\n')
        account_files[phase]=dict(path=str(path.relative_to(ROOT)),sha256=sha(path),trace_sha256=sha(OUT/(phase+'_account_trace.jsonl.gz')))
        if phase=='evaluation':primary=comparisons(books,summaries[phase],matrix)
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),phase_summaries=summaries,primary_screen=primary,
        account_files=account_files,bootstrap_sha256=sha(OUT/'bootstrap_indices.npy'),evaluation_freeze_sha256=sha(OUT/'evaluation_freeze.json'),
        profitable_edge_verified=False,independent_account_audit_passed=False,
        historical_outcomes_already_consumed=True,execution_capacity_verified=False,
        scope='Fixed five-session five-sleeve costed paper accounts. Total-return source conventions and modeled closes/fees, not broker fills/capacity or confirmed terminal cash receipts. Unknown held outcomes stop the account; all future targets stay preserved.')
    (OUT/'account_results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(primary,indent=2))


if __name__=='__main__':main()
