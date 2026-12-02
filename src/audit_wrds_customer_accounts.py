"""Independent original monthly CSV and Decimal replay of the recovered accounts."""
import csv
import datetime as dt
import gzip
import hashlib
import json
from collections import defaultdict
from decimal import Decimal,InvalidOperation
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FORM=ROOT/'output/wrds_customer_momentum_identity_v2'
OUT=FORM/'accounts_endpoint_v3'
D=Decimal
FEE=D('.0025')


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def number(text):
    try:
        x=D(text)
        return x if x.is_finite() else None
    except (InvalidOperation,ValueError):return None


def near(a,b):
    assert b is not None and abs(float(a)-b)<max(1e-5,abs(b)*1e-10),(a,b)


def trade_error(q,key,calendar):
    records=q.get(key)
    if not records:return 'missing_quote'
    if len(records)!=1:return 'ambiguous_quote'
    price,flag,date,status,condition=next(iter(records))
    if price is None or price<=0:return 'invalid_closing_price'
    if flag!='TR' or date!=calendar[key[1]]:return 'unavailable_current_closing_trade'
    if status!='A' or condition!='RW':return 'not_active_regular_way'
    return None


def independent_budget(assets,cash,weights):
    total=cash+sum(assets.values());post=total;keys=set(assets)|set(weights)
    for _ in range(200):
        signs={p:D(1) if weights.get(p,D(0))*post>=assets.get(p,D(0)) else D(-1) for p in keys}
        a=sum(signs[p]*weights.get(p,D(0)) for p in keys)
        b=sum(signs[p]*assets.get(p,D(0)) for p in keys)
        post_new=(total+FEE*b)/(1+FEE*a)
        fee=FEE*sum(abs(weights.get(p,D(0))*post_new-assets.get(p,D(0))) for p in keys)
        post=post_new
        if abs(post+fee-total)<D('1e-16'):break
    else:raise AssertionError('Independent piecewise-linear cash budget did not solve')
    positions={p:w*post for p,w in weights.items() if w>0}
    cash=max(D(0),post-sum(positions.values()))
    return positions,cash,fee


def run():
    import duckdb
    result_path=OUT/'account_results.json';results=json.loads(result_path.read_text())
    freeze=json.loads((OUT/'evaluation_freeze.json').read_text())
    for name,h in freeze['hashes'].items():assert sha(ROOT/name)==h
    assert results['evaluation_freeze_sha256']==sha(OUT/'evaluation_freeze.json')
    targets={};required=set()
    with duckdb.connect(str(FORM/'panel.duckdb'),read_only=True) as db:
        for h,p,ew,cw,ow in db.execute('SELECT holding_period,permno,equal_weight,customer_weight,own_weight FROM formation_targets').fetchall():
            m=targets.setdefault(h,{'equal':{},'customer':{},'own':{}})
            for mode,w in (('equal',ew),('customer',cw),('own',ow)):
                if w>0:m[mode][p]=D(str(w))
            required.add((p,h));required.add((p,h-1))
    quotes=defaultdict(set);returns=defaultdict(set);sessions={};market={};rows=0
    source=ROOT/'data/acquired/wrds_customer_momentum_20261125/crsp_monthly_ciz.csv.gz'
    with gzip.open(source,'rt',newline='',encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            rows+=1;date=dt.date.fromisoformat(r['MthCalDt']);h=date.year*12+date.month-1;p=int(r['PERMNO']);key=p,h
            value=number(r['vwretd'])
            assert h not in market or market[h]==value;market[h]=value
            if p==84398:
                assert h not in sessions or sessions[h]==r['MthPrcDt'];sessions[h]=r['MthPrcDt']
            if key not in required:continue
            quotes[key].add((number(r['MthPrc']),r['MthPrcFlg'],r['MthPrcDt'] or None,r['TradingStatusFlg'],r['ConditionalType']))
            returns[key].add((number(r['MthRet']),r['MthRetFlg'],r['MthDelFlg']))
    assert rows==2133140
    recovery=json.loads((ROOT/'data/acquired/wrds_customer_daily_recovery_20261125/endpoint_recovery_ledger.json').read_text())
    audit=json.loads((ROOT/'data/acquired/wrds_customer_daily_recovery_20261125/endpoint_independent_audit.json').read_text())
    assert audit['passed'] and audit['ledger_sha256']==sha(ROOT/'data/acquired/wrds_customer_daily_recovery_20261125/endpoint_recovery_ledger.json')
    for r in recovery['return_overrides']:returns[r['permno'],r['period']]={(D(r['decimal_return']),'EP','N')}
    rf={}
    with (ROOT/'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv').open(newline='',encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):rf[int(r['year'])*12+int(r['month'])-1]=D(r['R_F'])/100
    reports={};known_total=0
    phases={'development':(2005*12,2012*12+11),'validation':(2013*12,2018*12+11),'evaluation':(2019*12,2025*12+11)}
    for phase,(first,last) in phases.items():
        path=ROOT/results['account_files'][phase]['path'];assert sha(path)==results['account_files'][phase]['sha256']
        books=json.loads(path.read_text());reports[phase]={}
        for mode,book in books.items():
            cash=D(100000);assets={};fees=D(0);previous=D(100000);stopped=False
            unresolved=[];unfilled=[];terminal=[];recovered=[];known=0;max_error=0.
            for i,h in enumerate(range(first,last+1)):
                reference=book['monthly'][i];assert reference['period']==h
                if stopped:assert reference['nav'] is None;continue
                if mode in ('market','cash'):
                    start=cash;fee=D(0)
                    if mode=='market' and h==first:fee=cash*FEE;cash-=fee
                    cash*=1+(market[h] if mode=='market' else rf[h])
                    if mode=='market' and h==last:endfee=cash*FEE;cash-=endfee;fee+=endfee
                    fees+=fee;near(cash,reference['nav']);near(cash/start-1,reference['monthly_return']);known+=1
                    max_error=max(max_error,abs(float(cash)-reference['nav']));continue
                bad=[(p,trade_error(quotes,(p,h-1),sessions)) for p,v in assets.items() if v>D('1e-8')]
                bad=[(p,e) for p,e in bad if e]
                if bad:
                    unresolved += [(h,'rebalance_existing',p,e) for p,e in bad]
                    stopped=True;assert reference['nav'] is None;continue
                weights={}
                for p,w in targets.get(h,{}).get(mode,{}).items():
                    error=trade_error(quotes,(p,h-1),sessions)
                    if error:unfilled.append((h,p,error))
                    else:weights[p]=w
                assets,cash,fee=independent_budget(assets,cash,weights);fees+=fee
                invalid=[]
                for p in assets:
                    choices=returns.get((p,h))
                    if not choices:error='missing_return'
                    elif len(choices)!=1:error='ambiguous_return'
                    else:
                        r,flag,delisting=next(iter(choices));error=None
                        if r is None or r< -1:error='missing_or_invalid_return'
                        elif flag not in ('CR','DE','EP'):error='unverified_return_flag_'+flag
                        elif flag=='DE' and delisting not in ('A','P'):error='unverified_delisting_return_'+delisting
                    if error:invalid.append((p,error))
                if invalid:
                    unresolved += [(h,'held_outcome',p,e) for p,e in invalid]
                    stopped=True;assert reference['nav'] is None;continue
                cash*=1+rf[h];remaining={}
                for p,v in assets.items():
                    r,flag,_=next(iter(returns[p,h]));end=v*(1+r)
                    if flag=='DE':cash+=end;terminal.append((h,p))
                    elif end>0:remaining[p]=end
                    if flag=='EP':recovered.append((h,p))
                assets=remaining
                if h==last and assets:
                    bad=[(p,trade_error(quotes,(p,h),sessions)) for p in assets]
                    bad=[(p,e) for p,e in bad if e]
                    if bad:
                        unresolved += [(h,'final_liquidation',p,e) for p,e in bad]
                        stopped=True;assert reference['nav'] is None;continue
                    liquidation=FEE*sum(assets.values());fees+=liquidation
                    cash+=sum(assets.values())-liquidation;assets={}
                nav=cash+sum(assets.values());near(nav,reference['nav']);near(nav/previous-1,reference['monthly_return'])
                max_error=max(max_error,abs(float(nav)-reference['nav']));previous=nav;known+=1
            near(fees,book['fees'])
            assert set(unresolved)=={(r['period'],r['kind'],r['permno'],r['reason']) for r in book['unresolved']}
            assert set(unfilled)=={(r['period'],r['permno'],r['reason']) for r in book['unfilled']}
            assert terminal==[(r['period'],r['permno']) for r in book['terminal_events']]
            assert recovered==[(r['period'],r['permno']) for r in book.get('endpoint_recovered_events',[])]
            assert book['complete_account']==(not stopped)
            if stopped:assert book['final_nav'] is None
            else:near(cash+sum(assets.values()),book['final_nav'])
            reports[phase][mode]={'known_months_verified':known,'unresolved_records':len(unresolved),
                                  'complete_account':not stopped,'maximum_known_nav_difference':max_error}
            known_total+=known
    assert not results['numerical_candidate_screen_pass'] and all(not c['assessable'] for c in results['primary_comparisons'].values())
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,'source_csv_rows':rows,
      'known_account_months_verified':known_total,'accounts':reports,'results_sha256':sha(result_path),
      'scope':'Original monthly CSV, audited frozen formation/endpoint data, Decimal assets and independent piecewise-linear fee budget. Every known NAV, monthly return, unfilled order, terminal/recovered event and first unresolved stop is checked. No account-engine import.',
      'actual_cash_receipts_or_execution_verified':False,'working_trading_edge_verified':False}
    (OUT/'independent_account_audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':run()
