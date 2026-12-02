"""Post-hoc baseline comparison and full-panel clock review; no new forecasts."""
from collections import defaultdict
import datetime as dt
import hashlib
import json
from pathlib import Path
import random
from statistics import fmean
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'output/broad_archive_calibration/predictions.json'
DATA = ROOT/'data/acquired/common_calibration_diagnostic_20261128'
OUT = ROOT/'output/common_calibration_diagnostic'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def equal_issuer(rows):
    by_issuer = defaultdict(list)
    for ticker, value in rows:
        by_issuer[ticker].append(value)
    return fmean(fmean(v) for v in by_issuer.values())


def panel(rows):
    blocks = defaultdict(list)
    company = defaultdict(list)
    consensus = []; pooled = []
    for row in rows:
        a = abs(row['target'])
        b = abs(row['target']-row['corrections']['pooled_median'])
        date = dt.date.fromisoformat(row['filing_date'])
        quarter = f'{date.year}-Q{(date.month-1)//3+1}'
        blocks[quarter].append((row['ticker'], a-b))
        company[row['ticker']].append(a-b)
        consensus.append((row['ticker'], a)); pooled.append((row['ticker'], b))
    keys = sorted(blocks)
    rng = random.Random(17)
    draws = []
    for _ in range(5000):
        sampled = [item for key in rng.choices(keys, k=len(keys)) for item in blocks[key]]
        draws.append(equal_issuer(sampled))
    draws.sort()
    return {'reports': len(rows), 'companies': len(company), 'quarters': len(keys),
            'consensus_equal_issuer_mae': equal_issuer(consensus),
            'common_equal_issuer_mae': equal_issuer(pooled),
            'improvement': equal_issuer(consensus)-equal_issuer(pooled),
            'ci95': [draws[125], draws[4874]], 'one_sided_97_5_lower': draws[125],
            'per_issuer_improvement': {t: fmean(v) for t,v in sorted(company.items())},
            'per_quarter_improvement': {q: equal_issuer(v) for q,v in sorted(blocks.items())},
            'bootstrap': {'resamples': 5000, 'seed': 17, 'block': 'whole filing-calendar quarter'},
            'status': 'POST_HOC_SOURCE_UNVERIFIED_NOT_A_SUCCESS_GATE'}


def main():
    if OUT.exists():
        raise FileExistsError('preserve prior diagnostic')
    freeze = json.loads((DATA/'freeze.json').read_text())
    for name, expected in freeze['sha256'].items():
        assert sha(ROOT/name) == expected
    source = json.loads(SOURCE.read_text())
    results = {key: panel(source[key]) for key in ('primary', 'same_report_filing_date')}
    clocks = []
    for row in source['primary']:
        stamp = dt.datetime.fromisoformat(row['actual_known_at'].replace('Z', '+00:00'))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=dt.timezone.utc)
        observed = stamp.astimezone(ZoneInfo('America/New_York')).date()
        lag = (observed-dt.date.fromisoformat(row['filing_date'])).days
        metadata = ROOT/'data/acquired/broad_earnings_20261119/issuer_identity'/f"{row['ticker']}_submissions.json"
        cik = int(json.loads(metadata.read_text())['cik'])
        filing = row['filing_candidates'][0]
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{filing['accessionNumber'].replace('-', '')}/{filing['primaryDocument']}"
        clocks.append({'ticker': row['ticker'], 'period_end': row['period_end'],
                       'filing_proxy_date': row['filing_date'], 'actual_observed_at_utc': row['actual_known_at'],
                       'actual_observed_ny_date': str(observed), 'observed_minus_proxy_days': lag,
                       'same_event_and_filing_date': row['report_date_equals_filing_date'],
                       'proxy_source_url': url, 'review_flag_over_14_days': lag > 14,
                       'source_verified': False, 'exclude_from_existing_scores': False})
    queue = sorted(clocks, key=lambda r: (-r['observed_minus_proxy_days'], r['ticker'], r['period_end']))[:12]
    results.update(status='POST_HOC_NOT_INDEPENDENT_CONFIRMATION',
                   clock_review={'records': len(clocks),
                                 'over_14_days': sum(r['observed_minus_proxy_days'] > 14 for r in clocks),
                                 'over_30_days': sum(r['observed_minus_proxy_days'] > 30 for r in clocks),
                                 'negative_lag': sum(r['observed_minus_proxy_days'] < 0 for r in clocks),
                                 'max_lag_days': max(r['observed_minus_proxy_days'] for r in clocks),
                                 'note': 'Availability lag flags source review, not confirmed incorrect clocks.'},
                   source_predictions_sha256=sha(SOURCE), goal_achieved=False,
                   verified_forecasting_or_trading_success=False)
    OUT.mkdir()
    for name, value in [('results.json', results), ('all_clock_records.json', clocks),
                        ('clock_review_queue.json', queue)]:
        (OUT/name).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: {a:b for a,b in v.items() if not a.startswith('per_')} if isinstance(v,dict) else v
                      for k,v in results.items()}, indent=2))


if __name__ == '__main__':
    main()
