"""Frozen long-only recorded-return accounts, with explicit unresolved execution."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'output/wrds_customer_momentum_identity_v2'
OUT=SOURCE/'accounts_endpoint_v3'
RECOVERY=ROOT/'data/acquired/wrds_customer_daily_recovery_20261125'
START=100000.
COST=.0025
PHASES={'development':(2005*12,2012*12+11),'validation':(2013*12,2018*12+11),'evaluation':(2019*12,2025*12+11)}


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def rebalance(values,cash,weights,rate=COST):
    if cash< -1e-8 or any(x<0 or not math.isfinite(x) for x in values.values()):raise ValueError('Invalid assets')
    if any(x<0 or not math.isfinite(x) for x in weights.values()) or sum(weights.values())>1+1e-10:
        raise ValueError('Weights require borrowing or shorts')
    nav=cash+sum(values.values())
    if not math.isfinite(nav) or nav<=0:raise ValueError('Nonpositive account NAV')
    keys=values.keys()|weights.keys()
    lo,hi=0.,nav
    for _ in range(65):
        post=(lo+hi)/2
        fee=rate*math.fsum(abs(weights.get(p,0)*post-values.get(p,0)) for p in keys)
        if post+fee>nav:hi=post
        else:lo=post
    post=(lo+hi)/2
    positions={p:w*post for p,w in weights.items() if w>0}
    remaining=post-math.fsum(positions.values())
    fee=rate*math.fsum(abs(positions.get(p,0)-values.get(p,0)) for p in keys)
    if remaining< -1e-7 or abs(post+fee-nav)>1e-7:raise ValueError('Rebalance is not self financing')
    return positions,max(0.,remaining),fee,fee/rate/nav if rate else 0.


def quote_error(quotes,permno,period,sessions):
    q=quotes.get((permno,period))
    if q is None:return 'missing_quote'
    price,flag,day,status,condition,variants=q
    if variants!=1:return 'ambiguous_quote'
    if price is None or not math.isfinite(price) or price<=0:return 'invalid_closing_price'
    if flag!='TR' or day!=sessions[period]:return 'unavailable_current_closing_trade'
    if status!='A' or condition!='RW':return 'not_active_regular_way'
    return None


def equity_account(periods,targets,quotes,returns,sessions,rf,mode):
    values={};cash=START;records=[];unfilled=[];unresolved=[];terminals=[];recovered_events=[]
    fees=turnover=0.;failed=False;previous=START
    for h in periods:
        if failed:
            records.append({'period':h,'nav':None,'monthly_return':None});continue
        desired=targets.get(h,{}).get(mode,{})
        # A pre-existing position must be tradable before changing its dollar allocation.
        bad=[(p,quote_error(quotes,p,h-1,sessions)) for p in values if values[p]>1e-8]
        bad=[(p,error) for p,error in bad if error]
        if bad:
            unresolved += [{'period':h,'kind':'rebalance_existing','permno':p,'reason':error} for p,error in bad]
            failed=True;records.append({'period':h,'nav':None,'monthly_return':None});continue
        filled={}
        for p,w in desired.items():
            if w<=0:continue
            error=quote_error(quotes,p,h-1,sessions)
            if error:unfilled.append({'period':h,'permno':p,'target_weight':w,'reason':error})
            else:filled[p]=w
        values,cash,fee,traded=rebalance(values,cash,filled)
        fees+=fee;turnover+=traded
        cash_fraction=cash/(cash+sum(values.values()))
        bad=[]
        for p in values:
            r=returns.get((p,h))
            if r is None:bad.append((p,'missing_return'));continue
            ret,flag,delisting,variants=r
            if variants!=1:bad.append((p,'ambiguous_return'))
            elif ret is None or not math.isfinite(ret) or ret< -1:bad.append((p,'missing_or_invalid_return'))
            elif flag not in ('CR','DE','EP'):bad.append((p,'unverified_return_flag_'+str(flag)))
            elif flag=='DE' and delisting not in ('A','P'):bad.append((p,'unverified_delisting_return_'+str(delisting)))
        if bad:
            unresolved += [{'period':h,'kind':'held_outcome','permno':p,'reason':error} for p,error in bad]
            failed=True;records.append({'period':h,'nav':None,'monthly_return':None});continue
        cash *= 1+rf[h]
        retained={}
        for p,value in values.items():
            ret,flag,delisting,_=returns[p,h];end=value*(1+ret)
            if flag=='EP':recovered_events.append({'period':h,'permno':p,'return':ret,'source':'audited_distribution_free_endpoint_ratio'})
            if flag=='DE':
                cash+=end
                terminals.append({'period':h,'permno':p,'provider_return':ret,'end_value_credited_to_cash':end,
                                  'cash_receipt_timing_independently_verified':False})
            elif end>0:retained[p]=end
        values=retained
        final_fee=0.
        if h==periods[-1] and values:
            bad=[(p,quote_error(quotes,p,h,sessions)) for p in values]
            bad=[(p,error) for p,error in bad if error]
            if bad:
                unresolved += [{'period':h,'kind':'final_liquidation','permno':p,'reason':error} for p,error in bad]
                failed=True;records.append({'period':h,'nav':None,'monthly_return':None});continue
            final_fee=COST*math.fsum(values.values());fees+=final_fee
            turnover+=math.fsum(values.values())/(cash+math.fsum(values.values()))
            cash+=math.fsum(values.values())-final_fee;values={}
        nav=cash+math.fsum(values.values())
        records.append({'period':h,'nav':nav,'monthly_return':nav/previous-1,
                        'fees':fee+final_fee,'turnover':traded,'filled_names':len(filled),
                        'planned_names':sum(w>0 for w in desired.values()),'initial_cash_fraction':cash_fraction})
        previous=nav
    complete=not unresolved and all(r['nav'] is not None for r in records)
    return {'mode':mode,'monthly':records,'fees':fees,'turnover':turnover,'unfilled':unfilled,
            'unresolved':unresolved,'terminal_events':terminals,'complete_account':complete,
            'final_nav':records[-1]['nav'] if complete else None,
            'endpoint_recovered_events':recovered_events,
            'execution_capacity_verified':False,'terminal_cash_receipts_verified':not terminals}


def proxy_account(periods,series,mode):
    nav=START;records=[];fees=0.
    for i,h in enumerate(periods):
        previous=nav;fee=0.
        if mode=='market' and i==0:fee=nav*COST;nav-=fee
        nav*=1+series[h]
        if mode=='market' and i==len(periods)-1:
            endfee=nav*COST;nav-=endfee;fee+=endfee
        fees+=fee;records.append({'period':h,'nav':nav,'monthly_return':nav/previous-1,'fees':fee})
    return {'mode':mode,'monthly':records,'fees':fees,'complete_account':True,'final_nav':nav,
            'unfilled':[],'unresolved':[],'terminal_events':[],
            'execution_capacity_verified':False,'terminal_cash_receipts_verified':True}


def summary(account):
    rows=account['monthly'];complete=account['complete_account']
    result={'complete_account':complete,'final_nav':account['final_nav'],'fees':account['fees'],
            'unfilled_orders':len(account['unfilled']),'unresolved_records':len(account['unresolved']),
            'provider_delisting_events':len(account['terminal_events'])}
    result['endpoint_recovered_holding_events']=len(account.get('endpoint_recovered_events',[]))
    if not complete:
        result.update(total_return=None,cagr=None,annual_volatility=None,maximum_drawdown=None)
        return result
    values=[START]+[r['nav'] for r in rows];peak=START;drawdown=0.
    for value in values:
        peak=max(peak,value);drawdown=min(drawdown,value/peak-1)
    rets=[r['monthly_return'] for r in rows]
    result.update(total_return=values[-1]/START-1,cagr=(values[-1]/START)**(12/len(rows))-1,
                  annual_volatility=float(np.std(rets,ddof=1)*math.sqrt(12)),maximum_drawdown=drawdown)
    return result


def prepare_freeze():
    OUT.mkdir(exist_ok=True)
    p=OUT/'evaluation_freeze.json'
    if p.exists():raise ValueError('Preserve first evaluation freeze')
    formation=json.loads((SOURCE/'formation_freeze.json').read_text())
    audit=json.loads((SOURCE/'formation_independent_audit.json').read_text())
    recovery_audit=json.loads((RECOVERY/'endpoint_independent_audit.json').read_text())
    assert recovery_audit['passed'] and recovery_audit['ledger_sha256']==sha(RECOVERY/'endpoint_recovery_ledger.json')
    assert audit['passed'] and audit['formation_freeze_sha256']==sha(SOURCE/'formation_freeze.json')
    assert sha(SOURCE/'panel.duckdb')==formation['database_sha256']
    files=[Path(__file__),SOURCE/'formation_targets.parquet',SOURCE/'formation_freeze.json',
           SOURCE/'protocol_freeze.json',SOURCE/'formation_independent_audit.json',SOURCE/'panel.duckdb',
           SOURCE/'account_results.json',ROOT/'docs/wrds-customer-ciz-flag-correction.md',
           SOURCE/'accounts_ciz_v2/account_results.json',RECOVERY/'endpoint_recovery_ledger.json',
           RECOVERY/'endpoint_independent_audit.json',RECOVERY/'endpoint_protocol_freeze.json',
           ROOT/'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv']
    record={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'payoffs_scored':False,
            'hashes':{str(f.relative_to(ROOT)):sha(f) for f in files},
            'accounting_note':'Same frozen targets and corrected CIZ accounts, with 22 independently proved unchanged-share/no-distribution endpoint returns tagged EP. No formation or quote overrides. Remaining gaps and actual cash receipt/execution limits are preserved.'}
    p.write_text(json.dumps(record,indent=2)+'\n');print('Account code and inputs frozen before scoring.')


def evaluate():
    import duckdb
    if (OUT/'account_results.json').exists():raise ValueError('Preserve first account results')
    freeze=json.loads((OUT/'evaluation_freeze.json').read_text())
    for name,h in freeze['hashes'].items():
        if sha(ROOT/name)!=h:raise ValueError('Frozen account input changed: '+name)
    targets={};coverage={}
    with duckdb.connect(str(SOURCE/'panel.duckdb'),read_only=True) as db:
        for h,p,ew,cw,ow in db.execute('SELECT holding_period,permno,equal_weight,customer_weight,own_weight FROM formation_targets').fetchall():
            month=targets.setdefault(h,{'equal':{},'customer':{},'own':{}})
            for mode,w in (('equal',ew),('customer',cw),('own',ow)):
                if w>0:month[mode][p]=w
        for h,n,k,w in db.execute('''SELECT holding_period,count(*),count(*) FILTER(WHERE customer_weight>0),max(customer_weight)
                                   FROM formation_targets GROUP BY 1''').fetchall():coverage[h]=(n,k,w)
        returns={(p,h):(ret,flag,delflag,variants) for p,h,ret,flag,delflag,variants in db.execute('''SELECT r.* FROM monthly_returns r
          JOIN (SELECT DISTINCT permno,holding_period AS period FROM formation_targets) needed USING(permno,period)''').fetchall()}
        for row in json.loads((RECOVERY/'endpoint_recovery_ledger.json').read_text())['return_overrides']:
            key=(row['permno'],row['period'])
            assert key in returns
            returns[key]=(row['return'],'EP','N',1)
        quotes={(p,h):(price,flag,day.isoformat() if day else None,status,condition,variants)
          for p,h,price,flag,day,status,condition,variants in db.execute('''SELECT q.* FROM monthly_quotes q JOIN
           (SELECT permno,holding_period-1 AS period FROM formation_targets UNION SELECT permno,holding_period FROM formation_targets)
           needed USING(permno,period)''').fetchall()}
        sessions={h:day.isoformat() for h,day in db.execute('SELECT period,last_session FROM calendar').fetchall()}
        market=dict(db.execute('SELECT period,ret FROM market_returns').fetchall())
    rf={}
    with (ROOT/'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv').open(newline='',encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):rf[int(r['year'])*12+int(r['month'])-1]=float(r['R_F'])/100
    phase_summaries={};phase_accounts={}
    for phase,(first,last) in PHASES.items():
        periods=list(range(first,last+1))
        accounts={mode:equity_account(periods,targets,quotes,returns,sessions,rf,mode) for mode in ('customer','equal','own')}
        accounts.update(market=proxy_account(periods,market,'market'),cash=proxy_account(periods,rf,'cash'))
        phase_summaries[phase]={mode:summary(a) for mode,a in accounts.items()};phase_accounts[phase]=accounts
    evaluation=phase_accounts['evaluation'];periods=list(range(*[PHASES['evaluation'][0],PHASES['evaluation'][1]+1]))
    rng=np.random.default_rng(17);draws=[]
    for _ in range(5000):
        draw=[]
        while len(draw)<len(periods):
            start=int(rng.integers(0,len(periods)-12+1));draw+=list(range(start,start+12))
        draws.append(draw[:len(periods)])
    indices=np.array(draws);comparisons={}
    for mode in ('equal','own','market','cash'):
        if not evaluation['customer']['complete_account'] or not evaluation[mode]['complete_account']:
            comparisons[mode]={'assessable':False,'reason':'incomplete account'};continue
        difference=np.array([a['monthly_return']-b['monthly_return'] for a,b in zip(evaluation['customer']['monthly'],evaluation[mode]['monthly'])])
        comparisons[mode]={'assessable':True,'mean_monthly_improvement':float(np.mean(difference)),
                           'lower_one_sided_98_75':float(np.sort(np.mean(difference[indices],axis=1))[62]),
                           'higher_net_cagr':phase_summaries['evaluation']['customer']['cagr']>phase_summaries['evaluation'][mode]['cagr']}
    coverage_pass=all(h in coverage and coverage[h][0]>=200 and coverage[h][1]>=40 and coverage[h][2]<=.05 for h in periods)
    primary=phase_summaries['evaluation']['customer']
    passed=coverage_pass and primary['complete_account'] and primary['cagr']>0 and all(
        c.get('assessable') and c['higher_net_cagr'] and c['mean_monthly_improvement']>0 and c['lower_one_sided_98_75']>0
        for c in comparisons.values())
    files={}
    for phase,accounts in phase_accounts.items():
        path=OUT/(phase+'_accounts.json');path.write_text(json.dumps(accounts,indent=2,allow_nan=False)+'\n')
        files[phase]={'path':str(path.relative_to(ROOT)),'sha256':sha(path)}
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'evaluation_freeze_sha256':sha(OUT/'evaluation_freeze.json'),
            'phase_summaries':phase_summaries,'primary_comparisons':comparisons,'coverage_pass':coverage_pass,
            'numerical_candidate_screen_pass':bool(passed),'account_files':files,
            'independent_account_audit_pass':False,'actual_terminal_cash_receipt_timing_verified':False,
            'execution_capacity_verified':False,'working_trading_edge_verified':False}
    (OUT/'account_results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='account_files'},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=('freeze','evaluate'))
    args=parser.parse_args();(prepare_freeze if args.command=='freeze' else evaluate)()
