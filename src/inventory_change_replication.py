"""Single published Ivc portfolio screen with unchanged conditional costs."""
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from revision_replication import FACTORS, SCENARIOS, net_factor, performance, uncertainty

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/inventory_change_replication_20261128'
FACTORS_FILE = ROOT / 'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv'
OUT = ROOT / 'output/inventory_change_replication_fixed'
PERIODS = dict(earlier_2003H2_2014=('2003-07', '2014-12'),
               recent_2015_2025=('2015-01', '2025-12'),
               all_postpublication_2003H2_2025=('2003-07', '2025-12'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load():
    months = [f'{y}-{m:02}' for y in range(2003, 2026) for m in range(1, 13)
              if '2003-07' <= f'{y}-{m:02}' <= '2025-12']
    source = {}
    with (DATA / 'ivc_monthly.csv').open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ['year', 'month', 'rank_IVC', 'nstocks', 'ret_vw']:
            raise ValueError('Unexpected Ivc source schema')
        for row in reader:
            rank = int(row['rank_IVC'])
            if rank not in (1, 10):
                continue
            month = f"{int(row['year'])}-{int(row['month']):02}"
            if month not in months:
                continue
            key = month, rank
            if key in source:
                raise ValueError('Duplicate selected source month/rank')
            value = float(row['ret_vw']) / 100
            count = int(row['nstocks'])
            if not math.isfinite(value) or value < -1 or count <= 0:
                raise ValueError('Invalid selected portfolio return or count')
            source[key] = value, count
    benchmarks = {}
    with FACTORS_FILE.open(newline='', encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):
            month = f"{int(row['year'])}-{int(row['month']):02}"
            if month not in months:
                continue
            if month in benchmarks:
                raise ValueError('Duplicate factor month')
            values = [float(row[k]) / 100 for k in ('R_F',) + FACTORS]
            if not all(math.isfinite(v) for v in values):
                raise ValueError('Invalid factor source')
            benchmarks[month] = values
    if any((month, rank) not in source for month in months for rank in (1, 10)) or set(benchmarks) != set(months):
        raise ValueError('Fixed window incomplete; no month substitution')
    long = np.array([source[m, 1][0] for m in months])
    short = np.array([source[m, 10][0] for m in months])
    benchmark = np.array([benchmarks[m] for m in months])
    counts = {str(rank): dict(minimum=min(source[m, rank][1] for m in months), maximum=max(source[m, rank][1] for m in months)) for rank in (1, 10)}
    return months, long, short, benchmark[:, 0], benchmark[:, 1:], counts


def main():
    if OUT.exists():
        raise ValueError('Refusing to overwrite fixed Ivc experiment')
    freeze = json.loads((DATA / 'evaluation_freeze.json').read_text())
    for name, expected in freeze['hashes'].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or sha(path) != expected:
            raise ValueError('Frozen Ivc source/implementation changed')
    months, long, short, rf, factors, counts = load()
    strategies = dict(gross_half_spread=.5 * (long - short), treasury_bill=rf,
                      market_total=rf + factors[:, 0])
    for name, assumptions in SCENARIOS.items():
        values = np.array([net_factor(l, s, **assumptions) - 1 for l, s in zip(long, short)])
        values[0] = (1 + values[0]) / (1 + assumptions['fee']) - 1
        strategies[name] = values
    results = {}
    for name, values in strategies.items():
        panels = {}
        for period, (start, end) in PERIODS.items():
            indices = np.array([i for i, m in enumerate(months) if start <= m <= end])
            stats = performance(values[indices], rf[indices])
            if name not in ('treasury_bill', 'market_total'):
                stats['inference'] = uncertainty(values[indices], rf[indices], factors[indices])
            panels[period] = stats
        panels['calendar_years'] = {str(y): performance(values[[i for i, m in enumerate(months) if m.startswith(str(y))]],
                                                       rf[[i for i, m in enumerate(months) if m.startswith(str(y))]]) for y in range(2003, 2026)}
        results[name] = panels
    requirements = {}
    for period in ('recent_2015_2025', 'all_postpublication_2003H2_2025'):
        primary = results['primary'][period]
        requirements[period] = dict(cagr_above_bills=primary['cagr'] > results['treasury_bill'][period]['cagr'],
                                    excess_mean_lower_positive=primary['inference']['excess_mean_one_sided_97_5_lower'] > 0,
                                    q5_alpha_lower_positive=primary['inference']['q5_alpha_ci95'][0] > 0)
    candidate = all(all(r.values()) for r in requirements.values())
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), selected_signal='Ivc only',
                  long_rank=1, short_rank=10, source='Global-q July2026 published reconstruction',
                  months=len(months), selected_rank_counts=counts, periods=PERIODS,
                  scenarios=SCENARIOS, models=results, fixed_requirements=requirements,
                  numerical_candidate=bool(candidate), profitable_edge_verified=False, goal_achieved=False,
                  qualifications=['Conditional cost scenarios, not measured net implementation.',
                                  'Annual constituent formation with modeled monthly sleeve rebalancing.',
                                  'Holdings, actual turnover, borrow, collateral, capacity and intramonth survival unverified.',
                                  'Revised author history and project-wide searching; no sealed or prospective validation.'])
    OUT.mkdir(exist_ok=False)
    (OUT / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    with (OUT / 'monthly_scenarios.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['month', 'long_low_ivc', 'short_high_ivc', 'rf', *strategies])
        writer.writeheader()
        for i, month in enumerate(months):
            writer.writerow(dict(month=month, long_low_ivc=long[i], short_high_ivc=short[i], rf=rf[i],
                                 **{k: v[i] for k, v in strategies.items()}))
    print(json.dumps(dict(months=len(months), numerical_candidate=candidate, fixed_requirements=requirements,
                         recent_primary=results['primary']['recent_2015_2025'],
                         recent_bills=results['treasury_bill']['recent_2015_2025'],
                         recent_gross=results['gross_half_spread']['recent_2015_2025']), indent=2))


if __name__ == '__main__':
    main()
