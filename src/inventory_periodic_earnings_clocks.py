"""Source chronology inventory only; no model fit, EPS score or network."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/acquired/common_calibration_clock_followup_20261128'
OUT = ROOT/'output/common_calibration_periodic_clock_inventory'


def ny_date(value):
    timestamp = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=dt.timezone.utc)
    return str(timestamp.astimezone(ZoneInfo('America/New_York')).date())


def main():
    if OUT.exists():
        raise FileExistsError('preserve existing source inventory')
    freeze = json.loads((DATA/'periodic_inventory_freeze.json').read_text())
    for name, expected in freeze['sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected
    predictions = json.loads((ROOT/'output/broad_archive_calibration/predictions.json').read_text())['primary']
    assert len(predictions) == 591
    metadata = {}
    rows = []
    for original in predictions:
        ticker = original['ticker']
        if not re.fullmatch('[A-Z]{1,5}', ticker):
            raise ValueError('invalid frozen ticker')
        path = ROOT/'data/acquired/broad_earnings_20261119/issuer_identity'/f'{ticker}_submissions.json'
        if ticker not in metadata:
            metadata[ticker] = json.loads(path.read_text())
        document = metadata[ticker]
        recent = document['filings']['recent']
        target = dt.date.fromisoformat(original['period_end'])
        candidates = []
        for index, form in enumerate(recent['form']):
            if form not in ('10-Q', '10-K') or not recent['reportDate'][index]:
                continue
            period = dt.date.fromisoformat(recent['reportDate'][index])
            filed = dt.date.fromisoformat(recent['filingDate'][index])
            if abs((period-target).days) > 7 or filed < period:
                continue
            accession = recent['accessionNumber'][index]
            candidates.append({'form': form, 'report_date': str(period), 'filing_date': str(filed),
                               'period_difference_days': (period-target).days,
                               'accession': accession,
                               'source_url': f"https://www.sec.gov/Archives/edgar/data/{int(document['cik'])}/{accession.replace('-','')}/{recent['primaryDocument'][index]}"})
        candidates.sort(key=lambda r: (r['filing_date'],r['accession']))
        first = candidates[0]['filing_date'] if candidates else None
        commit_day = ny_date(original['commit_at'])
        observed_day = ny_date(original['actual_known_at'])
        rows.append({'ticker': ticker, 'vendor_period_end': original['period_end'],
                     'proxy_filing_date': original['filing_date'],
                     'forecast_commit_ny_date': commit_day, 'actual_observation_ny_date': observed_day,
                     'candidate_count': len(candidates), 'candidates': candidates,
                     'distinct_candidate_report_dates': sorted({r['report_date'] for r in candidates}),
                     'ambiguous_distinct_report_dates': len({r['report_date'] for r in candidates}) > 1,
                     'earliest_periodic_filing_date': first,
                     'periodic_precedes_proxy': bool(first and first < original['filing_date']),
                     'periodic_precedes_forecast_commit_date': bool(first and first < commit_day),
                     'periodic_same_forecast_commit_date': bool(first and first == commit_day),
                     'periodic_precedes_actual_observation_date': bool(first and first < observed_day),
                     'exact_quarter_eps_clock_approved': False, 'consensus_eps_basis_approved': False,
                     'performance_exclusion_created': False})
    summary = {'records': len(rows), 'companies': len(metadata),
               'with_periodic_candidates': sum(r['candidate_count'] > 0 for r in rows),
               'without_periodic_candidates': sum(r['candidate_count'] == 0 for r in rows),
               'ambiguous_distinct_report_dates': sum(r['ambiguous_distinct_report_dates'] for r in rows)}
    for field in ('periodic_precedes_proxy', 'periodic_precedes_forecast_commit_date',
                  'periodic_same_forecast_commit_date', 'periodic_precedes_actual_observation_date'):
        summary[field] = sum(r[field] for r in rows)
    summary.update(certified_eps_clocks=0, scores_changed=False, goal_achieved=False,
                   status='SOURCE_CANDIDATES_ONLY_NOT_CERTIFIED_EPS_RELEASES')
    OUT.mkdir()
    (OUT/'all_records.json').write_text(json.dumps(rows, indent=2)+'\n')
    (OUT/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
