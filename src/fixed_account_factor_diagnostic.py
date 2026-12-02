"""Ex-post factor attribution of unchanged audited accounts, not a hedge simulation."""
import csv
import datetime as dt
import hashlib
import io
import json
import math
import re
import zipfile
from pathlib import Path
from statistics import NormalDist
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/acquired/fixed_account_factor_diagnostic_20261126'
ACCOUNTS=ROOT/'output/sec_earnings_graph_income_screen_v3/accounts_v1'
OUT=ROOT/'output/fixed_account_factor_diagnostic_v1'
EQUITIES=('customer','equal','own_earnings','own_price','customer_price')
FACTORS=('Mkt-RF','SMB','HML','RMW','CMA','Mom')


def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream,'sha256').hexdigest()


def parse_archive(path,expected):
    with zipfile.ZipFile(path) as archive:
        if len(archive.infolist())!=1 or archive.infolist()[0].file_size>4_000_000: raise ValueError('Unexpected archive')
        text=archive.read(archive.namelist()[0]).decode('utf-8-sig')
    header=False; result={}
    for cells in csv.reader(io.StringIO(text)):
        cells=[v.strip() for v in cells]
        if cells==['']+list(expected): header=True; continue
        if not cells or not re.fullmatch(r'\d{6}',cells[0]): continue
        if not header or len(cells)!=len(expected)+1: raise ValueError('Monthly schema mismatch')
        key=cells[0];year,month=int(key[:4]),int(key[4:])
        if not 1<=month<=12 or year<1900 or year*12+month-1 in result: raise ValueError('Invalid/duplicate month')
        raw=[float(v) for v in cells[1:]]
        if any(not math.isfinite(v) or v in (-99.99,-999.) for v in raw): raise ValueError('Missing/nonfinite factor')
        result[year*12+month-1]=dict(zip(expected,[v/100 for v in raw]))
    if not result: raise ValueError('Empty factor file')
    return result,text


def fit(y,factors):
    x=np.column_stack((np.ones(len(y)),factors))
    if not np.isfinite(y).all() or not np.isfinite(x).all() or len(y)<=max(13,x.shape[1]): raise ValueError('Invalid regression sample')
    beta,_,rank,_=np.linalg.lstsq(x,y,rcond=1e-12)
    if rank!=x.shape[1]: raise ValueError('Rank deficient factors')
    residual=y-x@beta; bread=np.linalg.inv(x.T@x);scores=x*residual[:,None]
    intervals={}
    for lag in (6,12):
        meat=scores.T@scores
        for offset in range(1,lag+1):
            gamma=scores[offset:].T@scores[:-offset]
            meat+=(1-offset/(lag+1))*(gamma+gamma.T)
        covariance=bread@meat@bread
        variance=float(covariance[0,0])
        if variance<0 or not np.isfinite(covariance).all(): raise ValueError('Invalid HAC covariance')
        se=math.sqrt(variance);alpha=float(beta[0])
        intervals[str(lag)]=dict(alpha_se=se,lower_one_sided_99=alpha-NormalDist().inv_cdf(.99)*se,
            lower_95=alpha-NormalDist().inv_cdf(.975)*se,upper_95=alpha+NormalDist().inv_cdf(.975)*se)
    return dict(observations=len(y),monthly_alpha=float(beta[0]),annual_arithmetic_alpha=float(beta[0]*12),
                coefficients=beta.tolist(),hac=intervals,residual_mse=float(np.mean(residual**2)))


def analyze(book,ff,mom,start,end):
    monthly=book['monthly'];periods=[r['period'] for r in monthly if r.get('monthly_return') is not None]
    if periods!=list(range(start,start+len(periods))) or len(periods)>end-start+1: raise ValueError('Not contiguous known prefix')
    complete=book['complete_account'] is True and periods==list(range(start,end+1))
    if not periods: return dict(complete_fixed_period=complete,status='no_known_returns',candidate=False)
    values=np.array([r['monthly_return'] for r in monthly[:len(periods)]],dtype=float)
    if not np.isfinite(values).all() or np.any(values<=-1): raise ValueError('Invalid account return')
    if any(p not in ff or p not in mom for p in periods): raise ValueError('Missing benchmark month')
    factors=np.array([[ff[p][k] if k!='Mom' else mom[p]['Mom'] for k in FACTORS] for p in periods])
    excess=values-np.array([ff[p]['RF'] for p in periods]);nav=np.prod(1+values)
    ff6=fit(excess,factors);capm=fit(excess,factors[:,:1])
    cagr=float(nav**(12/len(periods))-1)
    candidate=complete and len(periods)==84 and cagr>0 and ff6['annual_arithmetic_alpha']>=.02 and all(
        v['lower_one_sided_99']>0 for v in ff6['hac'].values())
    return dict(status='complete_fixed_period' if complete else 'descriptive_known_prefix_only',
        complete_fixed_period=complete,months=len(periods),first_period=periods[0],last_period=periods[-1],
        fixed_period_months=end-start+1,net_cagr=cagr,ff5_plus_momentum=ff6,capm_diagnostic=capm,candidate=bool(candidate))


def main():
    freeze=json.loads((DATA/'implementation_pre_regression_freeze.json').read_text())
    for name,expected in freeze['hashes'].items():
        if sha(ROOT/name)!=expected: raise ValueError('Changed frozen input')
    records=json.loads((DATA/'source_manifest.json').read_text())
    for record in records:
        if sha(DATA/record['name'])!=record['sha256']: raise ValueError('Changed factor source')
    ff,notes5=parse_archive(DATA/'ff5.zip',FACTORS[:5]+('RF',));mom,notesmom=parse_archive(DATA/'mom.zip',('Mom',))
    if any(p not in ff or p not in mom for p in range(2010*12,2026*12)): raise ValueError('Full factor calendar missing')
    if not json.loads((ACCOUNTS/'independent_account_audit.json').read_text())['passed']: raise ValueError('Account audit required')
    account_result=json.loads((ACCOUNTS/'account_results.json').read_text())
    OUT.mkdir(exist_ok=False)
    (OUT/'source_notes.txt').write_text(notes5.split(',Mkt-RF')[0]+'\n'+notesmom.split(',Mom')[0])
    phases={}
    for phase,start,end in [('development',2010*12,2013*12-1),('validation',2013*12,2019*12-1),('evaluation',2019*12,2026*12-1)]:
        path=ACCOUNTS/(phase+'_accounts.json')
        if sha(path)!=account_result['account_files'][phase]['sha256']: raise ValueError('Changed audited account')
        books=json.loads(path.read_text())
        phases[phase]={mode:analyze(book,ff,mom,start,end) for mode,book in books.items()}
    candidates=[k for k in EQUITIES if phases['evaluation'][k]['candidate']]
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),phases=phases,primary_equity_candidates=candidates,
        historical_outcomes_already_inspected=True,explanatory_factors_not_tradable_signals=True,
        profitable_edge_verified=False,independent_audit_complete=False,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),DATA/'implementation_pre_regression_freeze.json',DATA/'source_manifest.json',ACCOUNTS/'independent_account_audit.json']})
    (OUT/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:dict(status=v['status'],months=v.get('months'),annual_alpha=v.get('ff5_plus_momentum',{}).get('annual_arithmetic_alpha'),candidate=v['candidate']) for k,v in phases['evaluation'].items()},indent=2))


if __name__=='__main__':main()
