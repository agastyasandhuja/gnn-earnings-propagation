"""Isolated paper source-transfer forecast; does not touch original ledgers."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
from statistics import median
from zoneinfo import ZoneInfo

from fresh_consensus_bias import known_before_release, normalized
from paper_eps_forecasts import append_unique, anchor_ledger, verify_ledger

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'data/acquired/costco_live_provider_forecast_20261127'
HISTORY = ROOT/'data/ecosystems/staples/bias_confirmation/independent_consensus_audit_20261119/fresh_history_date_corrected.csv'
LEDGER = ROOT/'output/paper_eps_live_provider_transfer/forecast_ledger.jsonl'
NY = ZoneInfo('America/New_York')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    freeze = json.loads((SOURCE/'pre_forecast_freeze.json').read_text())
    for name,want in freeze['hashes'].items():
        path = (ROOT/name).resolve()
        if not path.is_relative_to(ROOT) or sha(path)!=want:
            raise ValueError('Changed source-transfer input')
    model = json.loads((ROOT/'output/bias_confirmation_protocol/model_record.json').read_text())
    if sha(ROOT/model['model_source'])!=model['sha256']:
        raise ValueError('Original frozen model changed')
    raw = SOURCE/'public_provider_capture.json'
    if raw.stat().st_size>2_000_000:
        raise ValueError('Oversized provider capture')
    text = json.loads(raw.read_text())
    card = re.search(r'## Costco Wholesale Upcoming Earnings Consensus(.*?)## Costco Wholesale Analyst EPS Estimates',text,re.S)
    if not card or 'December 10, 2026' not in card[1]:
        raise ValueError('Missing dated upcoming Costco consensus')
    current = re.search(r'Consensus EPS Estimate\s+L326:     \$(\d+\.\d+)',card[1])
    alternate = re.search(r'The consensus earnings estimate is \$(\d+\.\d+) per share',text)
    if not current or not alternate or current[1]!='4.92' or alternate[1]!='4.89':
        raise ValueError('Displayed benchmark source changed')
    if 'L50: -' not in text:
        raise ValueError('Unresolved whisper availability')
    schedule = json.loads((SOURCE/'issuer_event_verification.json').read_text())
    now = dt.datetime.now(dt.timezone.utc); decision_date = now.astimezone(NY).date()
    observation = dt.datetime.fromisoformat(schedule['recorded_at_utc'])
    release = dt.date.fromisoformat(schedule['scheduled_date'])
    if not observation<=now or not decision_date<release or not 0<(release-observation.astimezone(NY).date()).days<=14:
        raise ValueError('Not a fresh prospective live capture')
    selected = []; coverage = []; seen = set()
    with HISTORY.open(newline='') as f:
        for row in csv.DictReader(f):
            if row['ticker']!='COST' or row['cutoff_days']!='1':
                continue
            reason = None
            if row['status']!='matched':
                reason='unmatched_snapshot'
            elif row['release_date_verified'].lower()!='true' or row['eps_basis_verified'].lower()!='true':
                reason='unverified_release_or_eps_basis'
            elif dt.date.fromisoformat(row['reported_date'])>=observation.astimezone(NY).date():
                reason='label_not_available_before_capture'
            elif not known_before_release(row,14):
                reason='history_not_fresh_before_its_release'
            value = normalized(row['actual_eps'],row['consensus']) if reason is None else None
            if reason is None and value is None:
                reason='invalid_or_nearzero_history'
            coverage.append(dict(period_end=row['period_end'],reported_date=row['reported_date'],
                                 state=reason or 'eligible'))
            if reason:
                continue
            if row['period_end'] in seen:
                raise ValueError('Duplicate eligible issuer quarter')
            seen.add(row['period_end'])
            selected.append(dict(period_end=row['period_end'],reported_date=row['reported_date'],
                relative_error=value,actual_eps=row['actual_eps'],historical_consensus=row['consensus'],
                snapshot_date=row['snapshot_date'],archive_commit_at=row['commit_at'],
                actual_source_url=row['actual_source_url']))
    selected.sort(key=lambda r:(r['reported_date'],r['period_end']))
    if len(selected)<4:
        raise ValueError('Insufficient verified history')
    count=len(selected); selected=selected[-8:]; correction=median(r['relative_error'] for r in selected)
    baseline=float(current[1]); forecast=baseline+abs(baseline)*correction
    identity='|'.join(['COST','FY2027Q1',sha(raw),'marketbeat_fiscal_ai'])
    record=dict(forecast_id=hashlib.sha256(identity.encode()).hexdigest(),ticker='COST',
        fiscal_event='FY2027Q1',standardized_vendor_period_key='2026-11',
        issuer_economic_period_end=None,issued_at_utc=now.isoformat(),
        source_observed_at_utc=observation.isoformat(),source_observation_lead_days=(release-observation.astimezone(NY).date()).days,
        scheduled_date=release.isoformat(),scheduled_release_at_utc=schedule['scheduled_release_at_utc'],
        primary_consensus_eps=baseline,primary_provider='marketbeat_fiscal_ai',
        primary_source_url='https://www.marketbeat.com/stocks/NASDAQ/COST/earnings/',
        secondary_consensus_eps=float(alternate[1]),secondary_provider='earnings_whispers',
        secondary_source_url='https://www.earningswhispers.com/stocks/COST',whisper_eps=None,
        forecast_eps=forecast,correction_relative=correction,eligible_history_count=count,selected_prior_periods=selected,
        model='unchanged_trailing8_median_min4',source_transfer=True,original_archive_protocol_observation=False,
        current_eps_basis_verified=False,approved_for_scoring=False,publisher_update_time_verified=False,
        provider_analyst_population_independence_verified=False,
        observation_time_is_local_capture_not_public_repository_commit=True,
        capture_sha256=sha(raw),historical_input_sha256=sha(HISTORY),
        protocol_sha256=sha(ROOT/'docs/protocol-costco-live-provider-forecast.md'),
        issuer_schedule_source_url=schedule['issuer_schedule_source_url'],
        note='Separate prospective paper source-transfer forecast; EPS basis/period need verification. No price forecast, trade, original-protocol accuracy claim or profit.')
    verify_ledger(LEDGER)
    if LEDGER.exists() and LEDGER.read_text().strip():
        raise ValueError('Preserve first issued source-transfer forecast; do not reissue')
    new=append_unique(LEDGER,[record],'forecast_id',list(record))
    anchor_ledger(LEDGER);verify_ledger(LEDGER)
    for name,field in [('forecast_ledger.jsonl','primary_forecast_ledger_sha256'),
                       ('score_ledger.jsonl','primary_score_ledger_sha256'),
                       ('secondary_benchmark_ledger.jsonl','prior_secondary_benchmark_ledger_sha256')]:
        if sha(ROOT/'output/paper_eps_forecasts'/name)!=schedule[field]:
            raise ValueError('Original paper evidence changed')
    with (SOURCE/'issuance_result.json').open('x') as f:
        json.dump(dict(new_forecasts=new,history_coverage=coverage,ledger_sha256=sha(LEDGER),
                       original_paper_ledgers_unchanged=True,new_accuracy_result=False),f,indent=2);f.write('\n')
    print(json.dumps(dict(forecast_eps=forecast,primary_consensus=baseline,secondary_consensus=float(alternate[1]),
        correction_relative=correction,eligible_history=count,selected_history=len(selected),
        observed_lead_days=record['source_observation_lead_days'],separate_source_transfer=True),indent=2))


if __name__=='__main__':
    main()
