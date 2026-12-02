"""Separate source parser, SciPy regression and full time-kernel HAC replay."""
import datetime as dt
import hashlib
import json
import math
import re
import zipfile
from pathlib import Path
import numpy as np
from scipy.linalg import lstsq,solve,toeplitz
from scipy.stats import norm

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/acquired/fixed_account_factor_diagnostic_20261126'
OUT=ROOT/'output/fixed_account_factor_diagnostic_v1'
ACCOUNTS=ROOT/'output/sec_earnings_graph_income_screen_v3/accounts_v1'


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def equal(a,b):
    if not np.allclose(a,b,atol=1e-11,rtol=0):raise ValueError('Independent regression/score discrepancy')


def raw(path,columns):
    with zipfile.ZipFile(path) as archive:
        if len(archive.infolist())!=1 or archive.infolist()[0].file_size>4_000_000:raise ValueError('Archive structure')
        text=archive.read(archive.namelist()[0]).decode('utf-8-sig')
    result={}
    for line in text.splitlines():
        match=re.match(r'^(\d{4})(\d{2}),(.+)$',line)
        if not match:continue
        year,month=int(match[1]),int(match[2]);period=year*12+month-1
        values=[float(v.strip()) for v in match[3].split(',')]
        if len(values)!=columns or not 1<=month<=12 or period in result or any(v in (-99.99,-999.) or not math.isfinite(v) for v in values):raise ValueError('Source monthly values')
        result[period]=np.array(values)/100
    return result


def independent_model(returns,factors):
    design=np.concatenate([np.ones((len(returns),1)),factors],axis=1)
    coefficients,_,rank,_=lstsq(design,returns,cond=1e-12,lapack_driver='gelsd')
    if rank!=design.shape[1]:raise ValueError('Rank')
    residual=returns-design@coefficients
    projection=solve(design.T@design,design.T,assume_a='pos')
    errors={}
    for lag in (6,12):
        kernel=toeplitz(np.maximum(1-np.arange(len(returns))/(lag+1),0))
        covariance=projection@(residual[:,None]*kernel*residual[None,:])@projection.T
        se=math.sqrt(float(covariance[0,0]));alpha=float(coefficients[0])
        errors[str(lag)]=dict(alpha_se=se,lower_one_sided_99=alpha-float(norm.ppf(.99))*se,
                             lower_95=alpha-float(norm.ppf(.975))*se,upper_95=alpha+float(norm.ppf(.975))*se)
    return dict(coefficients=coefficients,monthly_alpha=coefficients[0],annual_arithmetic_alpha=12*coefficients[0],
                residual_mse=np.mean(residual**2),hac=errors,observations=len(returns))


def main():
    freeze=json.loads((DATA/'implementation_pre_regression_freeze.json').read_text())
    for path,value in freeze['hashes'].items():
        if sha(ROOT/path)!=value:raise ValueError('Frozen dependency changed')
    source_manifest=json.loads((DATA/'source_manifest.json').read_text())
    for source in source_manifest:
        if sha(DATA/source['name'])!=source['sha256']:raise ValueError('Raw source changed')
    ff,mom=raw(DATA/'ff5.zip',6),raw(DATA/'mom.zip',1)
    if any(p not in ff or p not in mom for p in range(2010*12,2026*12)):raise ValueError('Calendar coverage')
    previous=json.loads((ACCOUNTS/'independent_account_audit.json').read_text())
    if not previous['passed'] or sha(ACCOUNTS/'account_results.json')!=previous['results_sha256']:raise ValueError('Original account audit')
    result=json.loads((OUT/'results.json').read_text());checked={};candidate_modes=[];maximum=0
    for phase,start,end in [('development',2010*12,2013*12),('validation',2013*12,2019*12),('evaluation',2019*12,2026*12)]:
        books=json.loads((ACCOUNTS/(phase+'_accounts.json')).read_text());checked[phase]={}
        for mode,book in books.items():
            prefix=[];prior_nav=100000.;stopped=False
            for j,row in enumerate(book['monthly']):
                if row['period']!=start+j:raise ValueError('Account calendar')
                if row.get('monthly_return') is None:stopped=True;continue
                if stopped:raise ValueError('Return after unresolved account stop')
                equal(row['nav']/prior_nav-1,row['monthly_return']);prior_nav=row['nav'];prefix.append(row)
            values=np.array([r['monthly_return'] for r in prefix]);periods=[r['period'] for r in prefix]
            saved=result['phases'][phase][mode]
            complete=book['complete_account'] is True and periods==list(range(start,end))
            if complete!=saved['complete_fixed_period'] or len(periods)!=saved['months']:raise ValueError('Completeness')
            excess=values-np.array([ff[p][5] for p in periods]);factors=np.array([list(ff[p][:5])+[mom[p][0]] for p in periods])
            cagr=float((prior_nav/100000.)**(12/len(prefix))-1);equal(cagr,saved['net_cagr'])
            fits={}
            for name,columns in [('ff5_plus_momentum',6),('capm_diagnostic',1)]:
                fitted=independent_model(excess,factors[:,:columns]);fits[name]=fitted
                for field in ('coefficients','monthly_alpha','annual_arithmetic_alpha','residual_mse','observations'):equal(fitted[field],saved[name][field])
                maximum=max(maximum,float(np.max(np.abs(np.array(fitted['coefficients'])-saved[name]['coefficients']))))
                for lag,values_ in fitted['hac'].items():
                    for field,value in values_.items():equal(value,saved[name]['hac'][lag][field])
            fit=fits['ff5_plus_momentum']
            candidate=complete and len(prefix)==84 and cagr>0 and fit['annual_arithmetic_alpha']>=.02 and all(v['lower_one_sided_99']>0 for v in fit['hac'].values())
            if bool(candidate)!=saved['candidate']:raise ValueError('Candidate decision')
            if phase=='evaluation' and mode in ('customer','equal','own_earnings','own_price','customer_price') and candidate:candidate_modes.append(mode)
            checked[phase][mode]=dict(months=len(prefix),complete=complete,candidate=bool(candidate))
    if candidate_modes!=result['primary_equity_candidates']:raise ValueError('Candidate set')
    paths=[Path(__file__),OUT/'results.json',DATA/'implementation_pre_regression_freeze.json',DATA/'source_manifest.json',ACCOUNTS/'independent_account_audit.json']
    report=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,phase_book_regressions_verified=42,
        independent_source_calendar_verified=True,primary_equity_candidates_confirmed=candidate_modes,
        maximum_coefficient_difference=maximum,accounts=checked,hashes={str(p.relative_to(ROOT)):sha(p) for p in paths},
        scope='Independent regex source parsing, calendar/full-prefix/completeness, original audited NAV/returns, SciPy LAPACK fits and full time-kernel HAC covariance for both models/both lags/all21 accounts. Does not turn risk factors into tradable hedge returns or certify execution.')
    (OUT/'independent_audit.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
