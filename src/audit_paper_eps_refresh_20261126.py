"""Independent raw-input arithmetic/chronology check of the new KR paper record.

No production forecast/calibration/ledger helper imports and no network access.
This validates issuance and arithmetic, not future accuracy or vendor truth.
"""
import csv
import datetime as dt
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/acquired/paper_eps_refresh_20261126'
LEDGER = ROOT / 'output/paper_eps_forecasts/forecast_ledger.jsonl'
HISTORY = ROOT / 'data/ecosystems/staples/bias_confirmation/independent_consensus_audit_20261119/fresh_history_date_corrected.csv'
NY = ZoneInfo('America/New_York')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def time(text):
    value = dt.datetime.fromisoformat(text.replace('Z', '+00:00'))
    return value.replace(tzinfo=dt.timezone.utc) if value.tzinfo is None else value


def decimal(text):
    try:
        value = Decimal(str(text))
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def main():
    issuance = json.loads((SOURCE / 'paper_forecast_issuance_plan.json').read_text())
    for name, expected in issuance['input_sha256'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('Changed issued forecast input')
    ledger_bytes = LEDGER.read_bytes()
    if hashlib.sha256(ledger_bytes[:issuance['prior_ledger_length']]).hexdigest() != issuance['prior_ledger_sha256']:
        raise ValueError('Earlier issued forecast bytes changed')
    anchors = [json.loads(line) for line in LEDGER.with_name(LEDGER.name + '.anchors.jsonl').read_text().splitlines()]
    for anchor in anchors:
        if hashlib.sha256(ledger_bytes[:anchor['length_bytes']]).hexdigest() != anchor['sha256']:
            raise ValueError('Ledger anchor mismatch')
    if anchors[-1]['length_bytes'] != len(ledger_bytes):
        raise ValueError('Unanchored ledger suffix')
    records = [json.loads(line) for line in ledger_bytes.splitlines()]
    selected = [r for r in records if r['ticker'] == 'KR' and r['period_end'] == '2026-10']
    if len(selected) != 1:
        raise ValueError('Missing/duplicate KR primary forecast')
    forecast = selected[0]
    candidate = json.loads((SOURCE / 'eligible_candidates.json').read_text())[0]
    if (forecast['commit_hash'] != candidate['commit_hash'] or
            decimal(forecast['consensus_eps']) != decimal(candidate['consensus'])):
        raise ValueError('Issued benchmark differs from source candidate')
    raw = json.loads((SOURCE / 'eps_estimate_snapshot.json').read_text())
    matches = [r for r in raw['rows'] if r['act_symbol'] == 'KR' and r['period'] == 'Current Quarter']
    if (len(matches) != 1 or matches[0]['date'] != forecast['snapshot_date'] or
            decimal(matches[0]['consensus']) != decimal(forecast['consensus_eps']) or
            matches[0]['period_end_date'][:7] != forecast['period_end']):
        raise ValueError('Issued source benchmark/quarter mismatch')
    issued, commit = time(forecast['issued_at']), time(forecast['commit_at'])
    report = dt.date.fromisoformat(forecast['scheduled_date'])
    age = (report - dt.date.fromisoformat(forecast['snapshot_date'])).days
    if not (commit <= issued and issued.astimezone(NY).date() < report and 0 < age <= 14):
        raise ValueError('Invalid prospective input chronology or age')
    if time(forecast['schedule_known_at']) > issued:
        raise ValueError('Schedule not yet known at issuance')
    available = []
    with HISTORY.open(newline='') as stream:
        for row in csv.DictReader(stream):
            if row['ticker'] != 'KR' or row.get('cutoff_days') != '1' or row.get('status') != 'matched':
                continue
            if row.get('release_date_verified', '').lower() != 'true' or row.get('eps_basis_verified', '').lower() != 'true':
                continue
            released = dt.date.fromisoformat(row['reported_date'])
            snapshot = dt.date.fromisoformat(row['snapshot_date'])
            observed = time(row['commit_at'])
            midnight = dt.datetime.combine(released, dt.time.min, NY)
            if not (0 < (released - snapshot).days <= 14 and observed < midnight):
                continue
            if released >= issued.astimezone(NY).date() or released >= commit.astimezone(NY).date():
                continue
            actual, consensus = decimal(row['actual_eps']), decimal(row['consensus'])
            if actual is None or consensus is None or abs(consensus) < Decimal('.01'):
                continue
            available.append((row['reported_date'], row['period_end'], (actual - consensus) / abs(consensus), row.get('actual_source_url', '')))
    if len(available) < 4 or len(available) != forecast['prior_count']:
        raise ValueError('Incorrect eligible prior-history count')
    chosen = sorted(available)[-8:]
    if [(a[0], a[1], a[3]) for a in chosen] != [(r['reported_date'], r['period_end'], r['actual_source_url']) for r in forecast['prior_periods']]:
        raise ValueError('Wrong latest eight original labels')
    for actual, stored in zip(chosen, forecast['prior_periods']):
        if abs(actual[2] - decimal(stored['relative_error'])) > Decimal('1e-12'):
            raise ValueError('Incorrect prior forecast error')
    ordered = sorted(r[2] for r in chosen)
    correction = (ordered[(len(ordered) - 1) // 2] + ordered[len(ordered) // 2]) / 2
    expected = decimal(forecast['consensus_eps']) + abs(decimal(forecast['consensus_eps'])) * correction
    if (abs(expected - decimal(forecast['forecast_eps'])) > Decimal('1e-12') or
            abs(correction - decimal(forecast['correction_relative'])) > Decimal('1e-12')):
        raise ValueError('Incorrect issued forecast')
    identity = '|'.join([forecast['ticker'], forecast['period_end'], forecast['commit_hash']])
    if hashlib.sha256(identity.encode()).hexdigest() != forecast['forecast_id']:
        raise ValueError('Forecast identifier changed')
    sources = [Path(__file__), SOURCE / 'paper_forecast_issuance_plan.json', SOURCE / 'paper_forecast_issuance_result.json',
               SOURCE / 'kr_issuer_schedule_verification.json', SOURCE / 'eligible_candidates.json',
               SOURCE / 'eps_estimate_snapshot.json', SOURCE / 'current_commit_inventory.json', HISTORY, LEDGER,
               LEDGER.with_name(LEDGER.name + '.anchors.jsonl')]
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), passed=True,
                  ticker='KR', forecast_id=forecast['forecast_id'], snapshot_age_at_scheduled_release_days=age,
                  eligible_historical_reports=len(available), correction_relative_decimal=str(correction),
                  forecast_eps_decimal=str(expected), issued_at=forecast['issued_at'], original_ledger_prefix_preserved=True,
                  actual_pending=True, new_accuracy_or_trading_result=False,
                  hashes={str(p.relative_to(ROOT)): sha(p) for p in sources},
                  scope='Independent source-candidate arithmetic, latest-eight availability, actual issuance ordering, identifier and local ledger integrity. Not trusted third-party timestamp, exhaustive provider-basis validation, future accuracy or an investment edge.')
    with (SOURCE / 'independent_forecast_issuance_audit.json').open('x') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
