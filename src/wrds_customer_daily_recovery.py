"""Admit only complete daily chains; preserve every unresolved source exception."""
import calendar
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/acquired/wrds_customer_daily_recovery_20261125'
FORM=ROOT/'output/wrds_customer_momentum_identity_v2'
FIELDS=('DlyPrc','DlyPrcFlg','DlyPrevPrc','DlyPrevDt','DlyRet','DlyRetMissFlg',
        'DlyRetDurFlg','DlyDelFlg','TradingStatusFlg','ConditionalType','CUSIP')


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def month(period):
    y,m=period//12,period%12+1
    return f'{y:04}-{m:02}'


def valid_price(row):
    if row is None:return False
    try:return (math.isfinite(float(row['DlyPrc'])) and float(row['DlyPrc'])>0
                and row['DlyPrcFlg']=='TR' and row['TradingStatusFlg']=='A' and row['ConditionalType']=='RW')
    except ValueError:return False


def verify_chain(permno,h,daily,sessions,original_entry):
    dates=[d for d in sessions if d.startswith(month(h))]
    before=[d for d in sessions if d<dates[0]]
    if not before:return None,'missing_prior_calendar_session'
    previous=before[-1];entry=daily.get((permno,previous))
    if not valid_price(entry):return None,'daily_entry_close_unverified'
    if not math.isclose(float(entry['DlyPrc']),original_entry,rel_tol=1e-8,abs_tol=5e-6):
        return None,'monthly_daily_entry_price_conflict'
    growth=Decimal(1);used=[]
    for day in dates:
        r=daily.get((permno,day))
        if r is None:return None,'missing_or_ambiguous_daily_observation'
        if r['DlyRetMissFlg']!='NA':return None,'daily_missing_flag_'+r['DlyRetMissFlg']
        if r['DlyRetDurFlg'] not in ('D1','D2','D3','D4','DU'):return None,'daily_duration_'+r['DlyRetDurFlg']
        if r['DlyDelFlg']!='N':return None,'daily_delisting_requires_separate_settlement'
        if r['DlyPrevDt']!=previous:return None,'previous_price_calendar_gap'
        try:value=Decimal(r['DlyRet'])
        except Exception:return None,'invalid_daily_return'
        if not value.is_finite() or value< -1:return None,'invalid_daily_return'
        growth*=1+value;previous=day
        used.append({'date':day,'previous_date':r['DlyPrevDt'],'return':r['DlyRet'],
                     'missing_flag':r['DlyRetMissFlg'],'duration_flag':r['DlyRetDurFlg'],'delisting_flag':r['DlyDelFlg']})
    if not valid_price(daily.get((permno,dates[-1]))):return None,'daily_final_close_unverified'
    return {'return':float(growth-1),'decimal_return':str(growth-1),'entry_date':before[-1],
            'final_date':dates[-1],'daily_observations':used},None


def run():
    import duckdb
    result_path=DATA/'recovery_ledger.json'
    if result_path.exists():raise ValueError('Preserve first recovery ledger')
    protocol=json.loads((DATA/'protocol_freeze.json').read_text())
    for name,h in protocol['hashes'].items():assert sha(ROOT/name)==h
    acquisition=json.loads((DATA/'acquisition.json').read_text())
    path=DATA/'daily_ciz.csv.gz';assert sha(path)==acquisition['sha256']
    rows={};conflicts=set();calendar_days=set();count=0
    with gzip.open(path,'rt',newline='',encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            count+=1;p=int(r['PERMNO']);day=r['DlyCalDt'];dt.date.fromisoformat(day)
            if p==84398:
                assert valid_price(r),'Invalid SPY daily-calendar quote'
                calendar_days.add(day)
            if not r['SecInfoStartDt']<=day<=r['SecInfoEndDt']:continue
            key=p,day;core={k:r[k] for k in FIELDS}
            if key in rows and rows[key]!=core:conflicts.add(key)
            else:rows[key]=core
    assert count==151830
    for key in conflicts:rows.pop(key,None)
    sessions=sorted(calendar_days)
    inventory=json.loads((FORM/'source_recovery_executable_inventory.json').read_text())
    return_admitted=[];return_unknown=[];quote_admitted=[];quote_unknown=[]
    with duckdb.connect(str(FORM/'panel.duckdb'),read_only=True) as db:
        monthly_sessions={h:d.isoformat() for h,d in db.execute('SELECT period,last_session FROM calendar').fetchall()}
        daily_monthly={}
        for day in sessions:daily_monthly[day[:7]]=day
        assert all(daily_monthly[month(h)]==d for h,d in monthly_sessions.items())
        for case in inventory['monthly_return_cases']:
            h,p=case[:2];original={'period':h,'permno':p,'original_return':case[5],
                                  'original_return_flag':case[6],'original_delisting_flag':case[7]}
            if case[6]=='DE':return_unknown.append({**original,'reason':'partial_or_unverified_monthly_delisting_not_overridden'});continue
            entry=db.execute('SELECT price FROM monthly_quotes WHERE permno=? AND period=? AND variants=1',[p,h-1]).fetchone()
            assert entry
            recovered,error=verify_chain(p,h,rows,sessions,entry[0])
            if error:return_unknown.append({**original,'reason':error})
            else:return_admitted.append({**original,**recovered})
        for case in inventory['nonterminal_closing_quote_cases']:
            h,p=case[:2];day=monthly_sessions[h];daily=rows.get((p,day))
            original={'period':h,'permno':p,'date':day,'original_price':case[5],
                      'original_price_flag':case[6],'original_price_date':case[7]}
            if not valid_price(daily):quote_unknown.append({**original,'reason':'daily_scheduled_closing_trade_unverified'});continue
            if case[5] is not None and case[6]=='TR' and not math.isclose(float(daily['DlyPrc']),case[5],rel_tol=1e-8,abs_tol=5e-6):
                quote_unknown.append({**original,'reason':'monthly_daily_closing_price_conflict'});continue
            quote_admitted.append({**original,'daily_price':float(daily['DlyPrc']),
              'daily_price_flag':daily['DlyPrcFlg'],'daily_status':daily['TradingStatusFlg'],
              'daily_condition':daily['ConditionalType'],'cusip':daily['CUSIP']})
    ledger={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'raw_rows':count,
      'daily_calendar_sessions':len(sessions),'ambiguous_daily_core_keys':len(conflicts),
      'source_sha256':sha(path),'protocol_freeze_sha256':sha(DATA/'protocol_freeze.json'),
      'code_sha256':sha(Path(__file__)),'return_overrides':return_admitted,'unresolved_returns':return_unknown,
      'closing_quote_corroborations':quote_admitted,'unresolved_closing_quotes':quote_unknown,
      'overrides_applied_to_accounts':False,'independent_recovery_audit_pass':False,'working_trading_edge_verified':False}
    result_path.write_text(json.dumps(ledger,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:len(ledger[k]) for k in ('return_overrides','unresolved_returns','closing_quote_corroborations','unresolved_closing_quotes')}))
    print(json.dumps({'unresolved_returns':return_unknown,'unresolved_quotes':quote_unknown},indent=2))


if __name__=='__main__':run()
