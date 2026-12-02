"""Independent original-CSV verification of every endpoint override and rejection."""
import csv
import datetime as dt
import gzip
import hashlib
import json
import re
from decimal import Decimal,InvalidOperation
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/acquired/wrds_customer_daily_recovery_20261125'


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def n(value):
    try:
        x=Decimal(value)
        return x if x.is_finite() else None
    except (InvalidOperation,ValueError):return None


def verify(rows,entry,final):
    if any(r is None for r in rows):return False
    first,last=rows[0],rows[-1]
    for r,p in ((first,entry),(last,final)):
        price=n(r['DlyPrc'])
        if price is None or price<=0 or r['DlyPrcFlg']!='TR' or r['TradingStatusFlg']!='A' or r['ConditionalType']!='RW':return False
        if p is None or abs(price-Decimal(str(p)))>max(Decimal('.000005'),abs(price)*Decimal('1e-8')):return False
    c=first['CUSIP'];identity=(first['PERMCO'],c.upper()[:8])
    if not re.fullmatch('[A-Za-z0-9]{8,9}',c) or not identity[0]:return False
    pricefac,sharefac=n(first['DlyCumFacPr']),n(first['DlyCumFacShr'])
    if pricefac is None or sharefac is None or min(pricefac,sharefac)<=0:return False
    for r in rows:
        if not re.fullmatch('[A-Za-z0-9]{8,9}',r['CUSIP']) or (r['PERMCO'],r['CUSIP'].upper()[:8])!=identity:return False
        if (r['SecurityType'],r['SecuritySubType'],r['ShareType'],r['DlyDistRetFlg'],r['DlyDelFlg'])!=('EQTY','COM','NS','NO','N'):return False
        if n(r['DlyOrdDivAmt'])!=0 or n(r['DlyNonOrdDivAmt'])!=0 or n(r['DlyFacPrc'])!=1:return False
        if n(r['DlyCumFacPr'])!=pricefac or n(r['DlyCumFacShr'])!=sharefac:return False
        if r['DlyRetI'] and n(r['DlyRetI'])!=0:return False
    return True


def run():
    import duckdb
    ledger_path=DATA/'endpoint_recovery_ledger.json';ledger=json.loads(ledger_path.read_text())
    assert sha(DATA/'daily_ciz.csv.gz')==ledger['source_sha256']
    assert sha(ROOT/'src/wrds_customer_endpoint_recovery.py')==ledger['code_sha256']
    assert sha(DATA/'endpoint_protocol_freeze.json')==ledger['protocol_freeze_sha256']
    daily={};cal=set();rows=0
    with gzip.open(DATA/'daily_ciz.csv.gz','rt',newline='',encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            rows+=1;p=int(r['PERMNO']);day=r['DlyCalDt']
            if p==84398:cal.add(day)
            if not r['SecInfoStartDt']<=day<=r['SecInfoEndDt']:continue
            key=p,day
            if key not in daily:daily[key]=r
            else:
                used=('PERMCO','CUSIP','SecurityType','SecuritySubType','ShareType','DlyPrc','DlyPrcFlg','TradingStatusFlg','ConditionalType','DlyOrdDivAmt','DlyNonOrdDivAmt','DlyDistRetFlg','DlyDelFlg','DlyFacPrc','DlyCumFacPr','DlyCumFacShr','DlyRetI')
                assert all(daily[key][f]==r[f] for f in used),'Conflicting recovery core needs explicit audit support'
    cal=sorted(cal);accepted={(r['permno'],r['period']):r for r in ledger['return_overrides']}
    rejected={(r['permno'],r['period']):r for r in ledger['unresolved_returns']}
    inventory=json.loads((ROOT/'output/wrds_customer_momentum_identity_v2/source_recovery_executable_inventory.json').read_text())
    checked=0
    with duckdb.connect(str(ROOT/'output/wrds_customer_momentum_identity_v2/panel.duckdb'),read_only=True) as db:
        for case in inventory['monthly_return_cases']:
            h,p=case[:2];key=p,h;prefix=f'{h//12:04}-{h%12+1:02}'
            dates=[d for d in cal if d.startswith(prefix)];prior=max(d for d in cal if d<dates[0]);window=[prior]+dates
            start=db.execute('SELECT price FROM monthly_quotes WHERE permno=? AND period=? AND variants=1',[p,h-1]).fetchone()
            end=db.execute('SELECT price FROM monthly_quotes WHERE permno=? AND period=? AND variants=1',[p,h]).fetchone()
            observations=[daily.get((p,d)) for d in window]
            valid=case[6]!='DE' and start is not None and end is not None and verify(observations,start[0],end[0])
            if not valid:assert key in rejected and key not in accepted;continue
            assert key in accepted and key not in rejected
            saved=accepted[key];value=n(observations[-1]['DlyPrc'])/n(observations[0]['DlyPrc'])-1
            assert saved['entry_date']==prior and saved['final_date']==dates[-1]
            assert Decimal(saved['decimal_return'])==value and abs(saved['return']-float(value))<1e-14
            assert len(saved['daily_source_observations'])==len(window)
            for record,raw,day in zip(saved['daily_source_observations'],observations,window):
                assert record['date']==day
                for f,value in record.items():
                    if f!='date':assert raw[f]==value
            checked+=1
    assert rows==151830 and checked==len(accepted)==22 and len(rejected)==16
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,'source_rows_verified':rows,
      'every_admitted_endpoint_return_verified':checked,'every_unresolved_case_retained':len(rejected),
      'ledger_sha256':sha(ledger_path),'scope':'Original CSV identity, every daily corporate-action record, exact endpoints and independent Decimal ratio; no recovery-engine import.',
      'portfolio_rescored':False,'working_trading_edge_verified':False}
    (DATA/'endpoint_independent_audit.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':run()
