"""Independent closed-form/Decimal replay; imports no evaluator functions."""
import csv
import datetime as dt
from decimal import Decimal, getcontext
import hashlib
import json
import math
from pathlib import Path
import statistics

import numpy as np

getcontext().prec = 45
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/acquired/putwrite_feasibility_20261128'
OUT = ROOT/'output/putwrite_feasibility_fixed'
FACTOR = ROOT/'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv'


def close(a, b):
    if a is None or b is None:
        assert a is b
    else:
        assert abs(float(a)-float(b)) < 1e-10, (a, b)


def slope_intercept(x, y):
    mx, my = statistics.mean(x), statistics.mean(y)
    slope = sum((a-mx)*(b-my) for a, b in zip(x, y))/sum((a-mx)**2 for a in x)
    return slope, my-slope*mx


def main():
    frozen = json.loads((DATA/'evaluation_freeze.json').read_text())
    for name, expected in frozen['sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected
    result = json.loads((OUT/'results.json').read_text())
    levels = {}
    with (DATA/'PUT_History.csv').open(newline='') as stream:
        for row in csv.DictReader(stream):
            date = dt.datetime.strptime(row['DATE'], '%m/%d/%Y').date()
            if dt.date(2007, 6, 1) <= date <= dt.date(2025, 12, 31):
                assert date not in levels and Decimal(row['PUT']) > 0
                levels[date] = Decimal(row['PUT'])
    month_ends = {}
    for date in sorted(levels):
        month_ends[date.isoformat()[:7]] = date
    selected_months = sorted(month_ends)
    assert selected_months[0] == '2007-06' and selected_months[-1] == '2025-12'
    assert len(selected_months) == 223
    for a, b in zip(selected_months, selected_months[1:]):
        ay, am = map(int, a.split('-')); by, bm = map(int, b.split('-'))
        assert by*12+bm == ay*12+am+1
    gross = [float(levels[month_ends[b]]/levels[month_ends[a]]-1)
             for a, b in zip(selected_months, selected_months[1:])]
    months = selected_months[1:]
    benchmark = {}
    with FACTOR.open(newline='') as stream:
        for row in csv.DictReader(stream):
            month = f"{int(row['year'])}-{int(row['month']):02}"
            if month in months:
                assert month not in benchmark
                benchmark[month] = [float(Decimal(row[key])/100) for key in ('R_F', 'R_MKT')]
    bills = [benchmark[m][0] for m in months]
    market = [benchmark[m][1] for m in months]
    earlier = [i for i, m in enumerate(months) if m < '2015-01']
    recent = [i for i, m in enumerate(months) if m >= '2015-01']
    assert len(earlier) == 90 and len(recent) == 132
    beta, intercept = slope_intercept([market[i] for i in earlier],
                                     [gross[i]-bills[i] for i in earlier])
    close(beta, result['trained_beta']); close(intercept*12, result['training_annualized_intercept'])
    beta = min(1., max(0., beta))
    close(beta, result['clipped_benchmark_stock_weight'])
    primary_mult = float(Decimal('.9975')**(Decimal(1)/12))
    stress_mult = float(Decimal('.99')**(Decimal(1)/12))
    accounts = {'source_index_gross': gross,
                'primary_25bp': [(1+r)*primary_mult-1 for r in gross],
                'stress_100bp': [(1+r)*stress_mult-1 for r in gross],
                'fixed_beta_stock_cash': [r+beta*m for r,m in zip(bills, market)],
                'broad_market': [r+m for r,m in zip(bills, market)],
                'treasury_bill': bills}
    with (OUT/'monthly_accounts.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 222
    for i, row in enumerate(rows):
        assert row['month'] == months[i]
        assert row['month_end_source_date'] == str(month_ends[months[i]])
        assert row['prior_month_end_source_date'] == str(month_ends[selected_months[i]])
        for name, values in accounts.items():
            close(values[i], row[name])
    periods = {'training_2007_2014': earlier, 'recent_2015_2025': recent,
               'all_postlaunch_2007_2025': list(range(222))}
    for name, values in accounts.items():
        for label, indices in periods.items():
            nav = peak = 1.
            worst = 0.
            for i in indices:
                nav *= 1+values[i]
                peak = max(nav, peak)
                worst = min(worst, nav/peak-1)
            chosen = [values[i] for i in indices]
            excess = [values[i]-bills[i] for i in indices]
            saved = result['performance'][name][label]
            close(nav-1, saved['total_return'])
            close(nav**(12/len(indices))-1, saved['cagr'])
            close(worst, saved['month_end_drawdown'])
            close(statistics.stdev(chosen)*math.sqrt(12), saved['annualized_monthly_volatility'])
            dev = statistics.stdev(excess)
            close(statistics.mean(excess)/dev*math.sqrt(12) if dev > 1e-12 else None,
                  saved['excess_bills_sharpe'])
        for year in range(2007, 2026):
            vals = [values[i] for i,m in enumerate(months) if m.startswith(str(year))]
            assert len(vals) == result['calendar_years'][name][str(year)]['months']
            close(math.prod(1+r for r in vals)-1,
                  result['calendar_years'][name][str(year)]['return'])
    peak = levels[month_ends['2007-06']]
    peak_date = month_ends['2007-06']
    worst = Decimal(0); worst_dates = None
    for date in sorted(levels):
        if date < month_ends['2007-06']:
            continue
        if levels[date] > peak:
            peak, peak_date = levels[date], date
        dd = levels[date]/peak-1
        if dd < worst:
            worst, worst_dates = dd, (peak_date, date)
    close(worst, result['source_daily_drawdown']['return'])
    assert [str(d) for d in worst_dates] == [result['source_daily_drawdown'][k]
                                           for k in ('peak_date', 'trough_date')]
    primary = [accounts['primary_25bp'][i] for i in recent]
    cash = [bills[i] for i in recent]
    reference = [accounts['fixed_beta_stock_cash'][i] for i in recent]
    mkt = [market[i] for i in recent]

    def stats(ids):
        y = [primary[i]-cash[i] for i in ids]
        alpha = slope_intercept([mkt[i] for i in ids], y)[1]
        return [12*statistics.mean(y),
                12*statistics.mean(primary[i]-reference[i] for i in ids), 12*alpha]

    rng = np.random.default_rng(17)
    draws = [[], [], []]
    for _ in range(5000):
        starts = rng.integers(0, 121, size=11)
        ids = [i for start in starts for i in range(int(start), int(start)+12)]
        for j, value in enumerate(stats(ids)):
            draws[j].append(value)
    names = ['annualized_mean_over_bills', 'annualized_mean_over_fixed_beta',
             'annualized_contemporaneous_market_alpha']
    point = stats(list(range(132)))
    gates = {}
    for j, name in enumerate(names):
        draws[j].sort()
        saved = result['recent_uncertainty'][name]
        close(point[j], saved['point'])
        close(draws[j][125], saved['ci95'][0]); close(draws[j][4874], saved['ci95'][1])
        close(draws[j][83], saved['one_sided_98_3333_lower'])
        gates[name] = draws[j][83] > 0
    for label in ('fixed_beta_stock_cash', 'treasury_bill'):
        gates['recent_cagr_above_'+label] = math.prod(1+r for r in primary) > math.prod(
            1+accounts[label][i] for i in recent)
    assert gates == result['gates'] and all(gates.values()) == result['numerical_candidate']
    assert result['goal_achieved'] is False
    audit = {'passed': True, 'monthly_account_values_checked': 222*6,
             'period_account_panels_checked': 18, 'calendar_year_account_panels_checked': 114,
             'bootstrap_draws_independently_replayed': 5000,
             'bootstrap_comparisons': 3, 'source_hashes_verified': len(frozen['sha256']),
             'method': 'Decimal source returns and haircut roots; scalar cash compounding, closed-form beta/alpha, independent scalar bootstrap statistics; no evaluator imports',
             'limits': 'Same source series and pseudorandom generator; source accuracy and executable quotes not independently certified.',
             'results_sha256': hashlib.sha256((OUT/'results.json').read_bytes()).hexdigest()}
    receipt = OUT/'independent_audit.json'
    if receipt.exists():
        assert json.loads(receipt.read_text()) == audit, 'prior audit differs; preserve and investigate'
    else:
        with receipt.open('x') as stream:
            json.dump(audit, stream, indent=2)
    print(json.dumps(audit, indent=2))


if __name__ == '__main__':
    main()
