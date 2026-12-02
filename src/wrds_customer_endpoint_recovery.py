"""Exact price-ratio recovery only for proved unchanged, distribution-free shares."""
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import re
from decimal import Decimal,InvalidOperation
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/acquired/wrds_customer_daily_recovery_20261125'
FORM=ROOT/'output/wrds_customer_momentum_identity_v2'
FIELDS=('PERMCO','CUSIP','SecurityType','SecuritySubType','ShareType','DlyPrc','DlyPrcFlg',
        'TradingStatusFlg','ConditionalType','DlyOrdDivAmt','DlyNonOrdDivAmt','DlyDistRetFlg',
        'DlyDelFlg','DlyFacPrc','DlyCumFacPr','DlyCumFacShr','DlyRetI')


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def number(value):
    try:
        n=Decimal(value)
        return n if n.is_finite() else None
    except (InvalidOperation,ValueError):return None


def normalized_cusip(value):
    return value.upper()[:8] if re.fullmatch('[A-Za-z0-9]{8,9}',value) else None


def endpoint_case(p,h,daily,sessions,original_entry,original_end):
    y,m=h//12,h%12+1;prefix=f'{y:04}-{m:02}'
    dates=[d for d in sessions if d.startswith(prefix)]
    prior=[d for d in sessions if d<dates[0]][-1];window=[prior]+dates
    observations=[]
    for d in window:
        row=daily.get((p,d))
        if row is None:return None,'missing_or_ambiguous_daily_source'
        observations.append({'date':d,**row})
    first,last=observations[0],observations[-1]
    for endpoint,original in ((first,original_entry),(last,original_end)):
        price=number(endpoint['DlyPrc'])
        if price is None or price<=0 or endpoint['DlyPrcFlg']!='TR' or endpoint['TradingStatusFlg']!='A' or endpoint['ConditionalType']!='RW':
            return None,'scheduled_endpoint_trade_unverified'
        if original is None or not math.isclose(float(price),original,rel_tol=1e-8,abs_tol=5e-6):
            return None,'monthly_daily_endpoint_price_conflict'
    cid=normalized_cusip(first['CUSIP']);permco=first['PERMCO']
    price_factor=number(first['DlyCumFacPr']);share_factor=number(first['DlyCumFacShr'])
    if cid is None or not permco or price_factor is None or share_factor is None or min(price_factor,share_factor)<=0:
        return None,'missing_identity_or_adjustment_baseline'
    for row in observations:
        if normalized_cusip(row['CUSIP'])!=cid or row['PERMCO']!=permco:
            return None,'changing_corporate_identity'
        if (row['SecurityType'],row['SecuritySubType'],row['ShareType'])!=('EQTY','COM','NS'):
            return None,'unverified_common_share'
        if row['DlyDelFlg']!='N':return None,'daily_delisting_event'
        if row['DlyDistRetFlg']!='NO':return None,'distribution_status_not_explicitly_none'
        if number(row['DlyOrdDivAmt'])!=0 or number(row['DlyNonOrdDivAmt'])!=0:
            return None,'nonzero_or_missing_distribution_amount'
        if number(row['DlyFacPrc'])!=1 or number(row['DlyCumFacPr'])!=price_factor or number(row['DlyCumFacShr'])!=share_factor:
            return None,'changing_or_missing_adjustment_factor'
        if row['DlyRetI'] and number(row['DlyRetI'])!=0:return None,'nonzero_or_invalid_income_return'
    value=Decimal(last['DlyPrc'])/Decimal(first['DlyPrc'])-1
    return {'return':float(value),'decimal_return':str(value),'entry_date':prior,'final_date':dates[-1],
            'entry_price':first['DlyPrc'],'final_price':last['DlyPrc'],'cusip8':cid,'permco':permco,
            'daily_source_observations':observations},None


def run():
    import duckdb
    target=DATA/'endpoint_recovery_ledger.json'
    if target.exists():raise ValueError('Preserve first endpoint ledger')
    proto=json.loads((DATA/'endpoint_protocol_freeze.json').read_text())
    for name,h in proto['hashes'].items():assert sha(ROOT/name)==h
    daily={};conflicts=set();sessions=set();count=0
    with gzip.open(DATA/'daily_ciz.csv.gz','rt',newline='',encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            count+=1;p=int(r['PERMNO']);day=r['DlyCalDt']
            if p==84398:sessions.add(day)
            if not r['SecInfoStartDt']<=day<=r['SecInfoEndDt']:continue
            key=p,day;core={k:r[k] for k in FIELDS}
            if key in daily and daily[key]!=core:conflicts.add(key)
            else:daily[key]=core
    assert count==151830
    for key in conflicts:daily.pop(key,None)
    sessions=sorted(sessions);inventory=json.loads((FORM/'source_recovery_executable_inventory.json').read_text())
    admitted=[];unknown=[]
    with duckdb.connect(str(FORM/'panel.duckdb'),read_only=True) as db:
        for case in inventory['monthly_return_cases']:
            h,p=case[:2];base={'period':h,'permno':p,'original_return':case[5],
                            'original_return_flag':case[6],'original_delisting_flag':case[7]}
            if case[6]=='DE':unknown.append({**base,'reason':'partial_or_unverified_delisting_not_overridden'});continue
            entry=db.execute('SELECT price FROM monthly_quotes WHERE permno=? AND period=? AND variants=1',[p,h-1]).fetchone()
            end=db.execute('SELECT price FROM monthly_quotes WHERE permno=? AND period=? AND variants=1',[p,h]).fetchone()
            if not entry or not end:unknown.append({**base,'reason':'missing_or_ambiguous_monthly_endpoint'});continue
            result,error=endpoint_case(p,h,daily,sessions,entry[0],end[0])
            if error:unknown.append({**base,'reason':error})
            else:admitted.append({**base,**result})
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'protocol_freeze_sha256':sha(DATA/'endpoint_protocol_freeze.json'),
            'source_sha256':sha(DATA/'daily_ciz.csv.gz'),'code_sha256':sha(Path(__file__)),
            'raw_daily_rows':count,'ambiguous_daily_keys':len(conflicts),'return_overrides':admitted,'unresolved_returns':unknown,
            'independent_audit_pass':False,'overrides_applied_to_accounts':False,'working_trading_edge_verified':False}
    target.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'admitted_returns':len(admitted),'unresolved_returns':len(unknown),'unresolved_reasons':{
      reason:sum(r['reason']==reason for r in unknown) for reason in sorted({r['reason'] for r in unknown})}}))


if __name__=='__main__':run()
