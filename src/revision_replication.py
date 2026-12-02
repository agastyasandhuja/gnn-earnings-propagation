"""One frozen published revision signal, with explicitly assumed friction.

No network or anomaly selection. Academic portfolio returns are not holdings,
borrow quotes, timestamped original forecasts, or verified executable fills.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

FACTORS = ('R_MKT', 'R_ME', 'R_IA', 'R_ROE', 'R_EG')
SCENARIOS = {
    'optimistic': {'replacement': .10, 'fee': .001, 'borrow': .005},
    'primary': {'replacement': .25, 'fee': .0025, 'borrow': .02},
    'stress': {'replacement': 1.0, 'fee': .005, 'borrow': .05},
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def net_factor(high, low, *, replacement, fee, borrow):
    """End-month cost funding for one-gross 50/50 long/short equity.

    Turnover is a declared fraction of old+new gross security values, not
    measured holdings turnover. Borrow uses average opening/closing notional.
    """
    if not all(math.isfinite(x) for x in (high, low, replacement, fee, borrow)):
        raise ValueError('nonfinite return or friction')
    if min(high, low) < -1 or not 0 <= replacement <= 1 or min(fee, borrow) < 0:
        raise ValueError('invalid return or friction')
    marked = 1 + .5*(high-low)
    borrowed = borrow*.25*(2+low)/12
    old_gross = 1+.5*(high+low)
    after = (marked-borrowed-fee*replacement*old_gross)/(1+fee*replacement)
    if after <= 0:
        raise ValueError('monthly equity exhausted; intramonth margin not modeled')
    return after


def required_months(start=1997, end=2025):
    return [f'{year}-{month:02}' for year in range(start, end+1) for month in range(1, 13)]


def load(data):
    portfolios = {}
    with (data/'re1_monthly.csv').open(newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            rank = int(row['rank_RE_1'])
            if rank not in (1, 10):
                continue
            month = f"{int(row['year'])}-{int(row['month']):02}"
            if not '1997-01' <= month <= '2025-12':
                continue
            key = (month, rank)
            if key in portfolios:
                raise ValueError('duplicate portfolio month/rank')
            count = int(row['nstocks'])
            ret = float(row['ret_vw'])/100
            if count <= 0 or not math.isfinite(ret) or ret < -1:
                raise ValueError('missing or invalid selected portfolio')
            portfolios[key] = (ret, count)
    benchmarks = {}
    with (data/'q5_factors_monthly_2025.csv').open(newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            month = f"{int(row['year'])}-{int(row['month']):02}"
            if not '1997-01' <= month <= '2025-12':
                continue
            if month in benchmarks:
                raise ValueError('duplicate benchmark month')
            vals = [float(row[k])/100 for k in ('R_F',)+FACTORS]
            if not all(math.isfinite(x) for x in vals):
                raise ValueError('nonfinite benchmark')
            benchmarks[month] = vals
    months = required_months()
    missing = [m for m in months if m not in benchmarks or any((m,r) not in portfolios for r in (1,10))]
    if missing:
        raise ValueError('fixed-window month coverage fails: '+str(missing))
    high = np.array([portfolios[(m,10)][0] for m in months])
    low = np.array([portfolios[(m,1)][0] for m in months])
    bench = np.array([benchmarks[m] for m in months])
    counts = {str(rank): {'min': min(portfolios[(m,rank)][1] for m in months),
                         'max': max(portfolios[(m,rank)][1] for m in months)} for rank in (1,10)}
    return months, high, low, bench[:,0], bench[:,1:], counts


def performance(returns, rf):
    returns = np.asarray(returns)
    if np.any(returns <= -1):
        return {'ruin': True}
    nav = np.cumprod(1+returns)
    excess = returns-rf
    deviation = float(np.std(excess, ddof=1))
    peak = np.maximum.accumulate(np.r_[1.0, nav])[1:]
    return {'months': len(returns), 'total_return': float(nav[-1]-1),
            'cagr': float(nav[-1]**(12/len(returns))-1),
            'annualized_monthly_volatility': float(np.std(returns,ddof=1)*math.sqrt(12)),
            'excess_rf_sharpe': float(np.mean(excess)/deviation*math.sqrt(12)) if deviation > 1e-12 else None,
            'month_end_max_drawdown': float(np.min(nav/peak-1)),
            'annualized_arithmetic_excess': float(12*np.mean(excess))}


def uncertainty(returns, rf, factors):
    y = np.asarray(returns)-rf
    x = np.column_stack([np.ones(len(y)), factors])
    if np.linalg.matrix_rank(x) != 6:
        raise ValueError('rank-deficient factor regression')
    coef = np.linalg.lstsq(x,y,rcond=None)[0]
    rng = np.random.default_rng(17)
    means = []
    alphas = []
    for _ in range(5000):
        starts = rng.integers(0,len(y)-11,size=math.ceil(len(y)/12))
        indices = np.concatenate([np.arange(i,i+12) for i in starts])[:len(y)]
        means.append(float(12*np.mean(y[indices])))
        alphas.append(float(12*np.linalg.lstsq(x[indices],y[indices],rcond=None)[0][0]))
    means.sort()
    alphas.sort()
    return {'block_months': 12, 'resamples': 5000,
            'annualized_excess_mean': float(12*np.mean(y)),
            'excess_mean_ci95': [means[125],means[4874]],
            'excess_mean_one_sided_97_5_lower': means[125],
            'q5_alpha_annualized': float(12*coef[0]),
            'q5_alpha_ci95': [alphas[125],alphas[4874]],
            'q5_loadings': dict(zip(FACTORS,[float(v) for v in coef[1:]])),
            'note': 'Conditional on author reconstruction, chosen signal, and assumed friction; not project-wide multiplicity-adjusted or proof of short availability.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output directory must be new')
    frozen = json.loads(args.freeze.read_text())
    for path,digest in frozen['sha256'].items():
        if sha(path) != digest:
            raise ValueError('frozen input changed: '+path)
    months, high, low, rf, factors, counts = load(args.data)
    periods = {'validation_1997_2014': ('1997-01','2014-12'),
               'recent_2015_2025': ('2015-01','2025-12'),
               'all_postpublication_1997_2025': ('1997-01','2025-12')}
    models = {'gross_half_spread': .5*(high-low), 'treasury_bill': rf}
    for name, scenario in SCENARIOS.items():
        values = np.array([net_factor(h,l,**scenario)-1 for h,l in zip(high,low)])
        values[0] = (1+values[0])/(1+scenario['fee'])-1
        models[name] = values
    results = {}
    for name,values in models.items():
        result = {}
        for label,(start,end) in periods.items():
            indices = np.array([i for i,m in enumerate(months) if start <= m <= end])
            row = performance(values[indices], rf[indices])
            if name != 'treasury_bill':
                row['inference'] = uncertainty(values[indices],rf[indices],factors[indices])
            result[label] = row
        result['calendar_years'] = {str(year): performance(values[[i for i,m in enumerate(months) if m.startswith(str(year))]],
                                                         rf[[i for i,m in enumerate(months) if m.startswith(str(year))]])
                                   for year in range(1997,2026)}
        results[name] = result
    primary = results['primary']
    required = ['recent_2015_2025','all_postpublication_1997_2025']
    passes = all(primary[k]['inference']['excess_mean_one_sided_97_5_lower'] > 0 for k in required)
    passes &= primary['recent_2015_2025']['cagr'] > results['treasury_bill']['recent_2015_2025']['cagr']
    output = {'selected_signal': 'Re1 only', 'source': 'Global-q July2026 one-way monthly published reconstruction',
              'periods': periods, 'selected_rank_constituent_counts': counts,
              'scenarios': SCENARIOS, 'models': results, 'passes_fixed_feasibility_screen': bool(passes),
              'trading_goal_achieved': False,
              'limitations': ['Unknown actual holdings turnover, borrow/financing, custody, capacity and timestamped implementation.',
                              'Author reconstruction and anomaly-library selection/revisions; not a sealed holdout.',
                              'Month-end drawdowns exclude intramonth margin risk; short stock availability not established.',
                              'Positive modeled returns cannot be called verified net trading returns.']}
    args.output.mkdir(parents=True)
    (args.output/'results.json').write_text(json.dumps(output,indent=2)+'\n')
    with (args.output/'monthly_scenarios.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['month','high','low','rf',*models.keys()])
        writer.writeheader()
        for i,month in enumerate(months):
            writer.writerow({'month':month,'high':high[i],'low':low[i],'rf':rf[i],**{k:v[i] for k,v in models.items()}})
    (args.output/'input_hashes.json').write_text(json.dumps({'freeze_sha256':sha(args.freeze),**frozen},indent=2)+'\n')
    print(json.dumps({'passes_feasibility_screen':bool(passes),'recent_primary':primary['recent_2015_2025'],
                      'recent_bill':results['treasury_bill']['recent_2015_2025']},indent=2))


if __name__ == '__main__':
    main()
