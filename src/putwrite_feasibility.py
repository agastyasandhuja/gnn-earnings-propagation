"""Frozen single-index feasibility screen; no option execution claims."""
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/putwrite_feasibility_20261128'
FACTORS = ROOT / 'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv'
OUTPUT = ROOT / 'output/putwrite_feasibility_fixed'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load():
    frozen = json.loads((DATA / 'evaluation_freeze.json').read_text())
    for path, expected in frozen['sha256'].items():
        if digest(ROOT / path) != expected:
            raise ValueError('changed frozen input: ' + path)
    levels = {}
    with (DATA / 'PUT_History.csv').open(newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            date = dt.datetime.strptime(row['DATE'], '%m/%d/%Y').date()
            if not dt.date(2007, 6, 1) <= date <= dt.date(2025, 12, 31):
                continue
            value = float(row['PUT'])
            if date in levels or not math.isfinite(value) or value <= 0:
                raise ValueError('duplicate/invalid daily index')
            levels[date] = value
    ordered = sorted(levels)
    if any((b-a).days > 7 for a, b in zip(ordered, ordered[1:])):
        raise ValueError('unexplained daily source gap')
    ends = {}
    for date in ordered:
        ends[date.strftime('%Y-%m')] = date
    months = [f'{y}-{m:02}' for y in range(2007, 2026) for m in range(1, 13)
              if '2007-07' <= f'{y}-{m:02}' <= '2025-12']
    required = ['2007-06'] + months
    if sorted(ends) != required:
        raise ValueError('incomplete monthly source coverage')
    for month, date in ends.items():
        next_month = dt.date(date.year+int(date.month == 12), date.month % 12+1, 1)
        if (next_month-date).days > 5:
            raise ValueError('month-end anchor too early: '+month)
    returns = np.array([levels[ends[b]]/levels[ends[a]]-1
                        for a, b in zip(required, required[1:])])
    factors = {}
    with FACTORS.open(newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            month = f"{int(row['year'])}-{int(row['month']):02}"
            if month not in months:
                continue
            vals = [float(row[k])/100 for k in ('R_F', 'R_MKT')]
            if month in factors or not all(math.isfinite(v) for v in vals):
                raise ValueError('invalid benchmark')
            factors[month] = vals
    if set(factors) != set(months):
        raise ValueError('benchmark coverage differs')
    bench = np.array([factors[m] for m in months])
    return months, returns, bench[:, 0], bench[:, 1], levels, ends


def metrics(returns, bills):
    wealth = np.cumprod(1+returns)
    excess = returns-bills
    peaks = np.maximum.accumulate(np.r_[1., wealth])[1:]
    return {'months': len(returns), 'total_return': float(wealth[-1]-1),
            'cagr': float(wealth[-1]**(12/len(returns))-1),
            'annualized_monthly_volatility': float(np.std(returns, ddof=1)*math.sqrt(12)),
            'excess_bills_sharpe': float(np.mean(excess)/np.std(excess, ddof=1)*math.sqrt(12))
            if np.std(excess, ddof=1) > 1e-12 else None,
            'month_end_drawdown': float(np.min(wealth/peaks-1))}


def comparisons(primary, bills, benchmark, market):
    def calculate(indices):
        excess = primary[indices]-bills[indices]
        x = np.column_stack([np.ones(len(indices)), market[indices]])
        alpha = np.linalg.lstsq(x, excess, rcond=None)[0][0]
        return [12*float(np.mean(excess)),
                12*float(np.mean(primary[indices]-benchmark[indices])), 12*float(alpha)]
    rng = np.random.default_rng(17)
    n = len(primary)
    draws = []
    for _ in range(5000):
        starts = rng.integers(0, n-11, size=math.ceil(n/12))
        indices = np.concatenate([np.arange(i, i+12) for i in starts])[:n]
        draws.append(calculate(indices))
    draws = np.sort(np.array(draws), axis=0)
    names = ['annualized_mean_over_bills', 'annualized_mean_over_fixed_beta',
             'annualized_contemporaneous_market_alpha']
    points = calculate(np.arange(n))
    return {name: {'point': points[j], 'ci95': [float(draws[125, j]), float(draws[4874, j])],
                   'one_sided_98_3333_lower': float(draws[83, j])}
            for j, name in enumerate(names)}


def main():
    if OUTPUT.exists():
        raise FileExistsError('preserve prior output')
    months, gross, bills, market, levels, ends = load()
    train = np.array([m <= '2014-12' for m in months])
    recent = ~train
    design = np.column_stack([np.ones(int(train.sum())), market[train]])
    coef = np.linalg.lstsq(design, gross[train]-bills[train], rcond=None)[0]
    weight = float(np.clip(coef[1], 0, 1))
    accounts = {'source_index_gross': gross,
                'primary_25bp': (1+gross)*(.9975**(1/12))-1,
                'stress_100bp': (1+gross)*(.99**(1/12))-1,
                'fixed_beta_stock_cash': bills+weight*market,
                'broad_market': bills+market, 'treasury_bill': bills}
    periods = {'training_2007_2014': train, 'recent_2015_2025': recent,
               'all_postlaunch_2007_2025': np.ones(len(months), dtype=bool)}
    results = {'trained_beta': float(coef[1]), 'clipped_benchmark_stock_weight': weight,
               'training_annualized_intercept': float(12*coef[0]),
               'training_months': int(train.sum()), 'recent_months': int(recent.sum()),
               'performance': {}, 'calendar_years': {}}
    for label, values in accounts.items():
        results['performance'][label] = {period: metrics(values[mask], bills[mask])
                                         for period, mask in periods.items()}
        results['calendar_years'][label] = {}
        for year in range(2007, 2026):
            mask = np.array([m.startswith(str(year)) for m in months])
            results['calendar_years'][label][str(year)] = {
                'months': int(mask.sum()), 'return': float(np.prod(1+values[mask])-1)}
    peak = levels[ends['2007-06']]
    daily_dd = 0.
    trough = None
    peak_date = ends['2007-06'].isoformat()
    worst_peak = None
    for date in sorted(levels):
        if date < ends['2007-06']:
            continue
        value = levels[date]
        if value > peak:
            peak, peak_date = value, date.isoformat()
        dd = value/peak-1
        if dd < daily_dd:
            daily_dd, trough, worst_peak = dd, date.isoformat(), peak_date
    results['source_daily_drawdown'] = {'return': daily_dd, 'peak_date': worst_peak,
                                       'trough_date': trough}
    compare = comparisons(accounts['primary_25bp'][recent], bills[recent],
                          accounts['fixed_beta_stock_cash'][recent], market[recent])
    results['recent_uncertainty'] = compare
    perf = results['performance']
    gates = {name: item['one_sided_98_3333_lower'] > 0 for name, item in compare.items()}
    for label in ('fixed_beta_stock_cash', 'treasury_bill'):
        gates['recent_cagr_above_'+label] = (perf['primary_25bp']['recent_2015_2025']['cagr']
                                            > perf[label]['recent_2015_2025']['cagr'])
    results.update(gates=gates, numerical_candidate=all(gates.values()), goal_achieved=False,
                   bootstrap={'draws': 5000, 'block_months': 12, 'seed': 17,
                              'lower_order_statistic_zero_based': 83},
                   limitations=['Revised source index, not actual bid-side executions.',
                                'Additional costs assumed, not measured.',
                                'Broad market differs from SPX; linear beta does not capture option tail risk.',
                                'Training/evaluation history already public; project-wide selection not adjusted.',
                                'No whole-contract, collateral, capacity or operational replication.'])
    OUTPUT.mkdir()
    with (OUTPUT/'monthly_accounts.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['month', 'month_end_source_date', 'prior_month_end_source_date']+list(accounts))
        all_months = ['2007-06']+months
        for i, month in enumerate(months):
            writer.writerow([month, ends[month], ends[all_months[i]]]
                            +[format(values[i], '.17g') for values in accounts.values()])
    (OUTPUT/'results.json').write_text(json.dumps(results, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'numerical_candidate': results['numerical_candidate'],
                      'trained_beta': results['trained_beta'], 'gates': gates,
                      'recent': {k: v['recent_2015_2025'] for k,v in perf.items()},
                      'uncertainty': compare}, indent=2))


if __name__ == '__main__':
    main()
