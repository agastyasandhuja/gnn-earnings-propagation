"""Independent literal-field panel, forecast-loss and uncertainty reconstruction."""
from collections import defaultdict
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import random
from statistics import fmean

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/recent_estimate_screen'


def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def close(a,b):assert math.isclose(a,b,rel_tol=1e-11,abs_tol=1e-12),(a,b)


def company_mean(pairs):
    groups=defaultdict(list)
    for t,value in pairs:groups[t].append(value)
    return fmean(fmean(v) for v in groups.values())


def check(raw,selected,excluded,result):
    expected=[];missing=[]
    for row in raw:
        try:value=float(row['snapshot']['recent'])
        except (ValueError,TypeError):value=float('nan')
        (expected if math.isfinite(value) else missing).append(row)
    assert [(r['ticker'],r['period_end']) for r in selected]==[(r['ticker'],r['period_end']) for r in expected]
    assert [(r['ticker'],r['period_end']) for r in excluded]==[(r['ticker'],r['period_end']) for r in missing]
    assert all(r['certified_training_eligible'] is False for r in selected)
    for row,parent in zip(selected,expected):
        assert row['snapshot']==parent['snapshot']
        assert row['forecast_commit']==parent['forecast_commit'] and row['commit_at']==parent['commit_at']
        assert row['forecast_cutoff_date']==parent['forecast_cutoff_date']
        close(row['forecasts']['recent'],float(parent['snapshot']['recent']))
        close(row['normalizer'],abs(parent['consensus']));close(row['actual_eps'],float(parent['actual_eps']))
        for name in ['consensus','own_median','pooled_median']:
            close(row['forecasts'][name],parent['consensus']+abs(parent['consensus'])*parent['corrections'][name])
    assert result['n_reports']==len(selected)
    if not selected:
        assert result['screen_pass'] is False;return
    losses={}
    for name in ['recent','consensus','own_median','pooled_median']:
        absolute=[abs(r['forecasts'][name]-r['actual_eps']) for r in selected]
        losses[name]=[v/abs(p['consensus']) for v,p in zip(absolute,expected)]
        close(company_mean([(r['ticker'],v) for r,v in zip(selected,losses[name])]),result['models'][name]['equal_issuer_mae'])
        close(fmean(absolute),result['models'][name]['dollar_eps_mae'])
        close(fmean(losses[name]),result['models'][name]['pooled_relative_mae'])
        close(math.sqrt(fmean(v*v for v in losses[name])),result['models'][name]['relative_rmse'])
    for name in ['consensus','own_median','pooled_median']:
        groups=defaultdict(list)
        for i,row in enumerate(selected):
            d=dt.date.fromisoformat(row['filing_date']);key=(d.year,(d.month-1)//3+1)
            groups[key].append((row['ticker'],losses[name][i]-losses['recent'][i]))
        values=[groups[k] for k in sorted(groups)]
        close(company_mean([r for v in values for r in v]),result['comparisons'][name]['improvement'])
        rng=random.Random(17);draws=[]
        for _ in range(5000):
            indexes=rng.choices(range(len(values)),k=len(values))
            draws.append(company_mean([r for i in indexes for r in values[i]]))
        draws.sort();close(draws[83],result['comparisons'][name]['family_adjusted_one_sided_lower_bound'])
    enough=len(selected)>=100 and len({r['ticker'] for r in selected})>=20 and result['n_quarters']>=4
    assert result['screen_pass']==(enough and all(v['improvement']>0 and v['family_adjusted_one_sided_lower_bound']>0 for v in result['comparisons'].values()))
    assert result['verified_forecasting_or_trading_success'] is False


def main():
    frozen=read(OUT/'frozen_predictions.json');results=read(OUT/'results.json')
    parent_path=ROOT/'output/broad_archive_calibration/predictions.json';parent=read(parent_path)
    assert frozen['parent_sha256']==sha(parent_path)
    assert frozen['protocol_sha256']==sha(ROOT/'docs/protocol-recent-estimate-screen.md')
    assert frozen['implementation_sha256']==sha(ROOT/'src/recent_estimate_screen.py')
    assert frozen['publisher_documentation_sha256']==sha(ROOT/'data/acquired/recent_estimate_screen_20261120/publisher_documentation.json')
    assert results['frozen_sha256']==sha(OUT/'frozen_predictions.json')
    check(parent['primary'],frozen['primary'],frozen['excluded'],results['primary'])
    check(parent['same_report_filing_date'],frozen['same_report_filing_date'],frozen['same_report_filing_date_excluded'],results['same_report_filing_date'])
    summary={'status':'passed','primary_reports':len(frozen['primary']),'primary_companies':results['primary']['n_companies'],
             'missing_recent_reports':len(frozen['excluded']),'sensitivity_reports':len(frozen['same_report_filing_date']),
             'literal_forecasts_and_all_paired_losses_reproduced':True,'all_family_adjusted_lower_bounds_reproduced':True,
             'archive_field_mapping_certified':False,'verified_trading_edge':False,'result_sha256':sha(OUT/'results.json')}
    (OUT/'independent_audit.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
