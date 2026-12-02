"""Independent exact-rational replay of the separately issued Costco paper rule."""
import csv
import datetime as dt
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data/acquired/costco_live_provider_forecast_20261127'
HISTORY=ROOT/'data/ecosystems/staples/bias_confirmation/independent_consensus_audit_20261119/fresh_history_date_corrected.csv'
LEDGER=ROOT/'output/paper_eps_live_provider_transfer/forecast_ledger.jsonl'
NY=ZoneInfo('America/New_York')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def stamp(value):
    t=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
    return t.replace(tzinfo=dt.timezone.utc) if t.tzinfo is None else t


def main():
    freeze=json.loads((SOURCE/'pre_forecast_freeze.json').read_text())
    for name,want in freeze['hashes'].items():
        if sha(ROOT/name)!=want:
            raise ValueError('Frozen transfer source changed')
    data=LEDGER.read_bytes();anchors=[json.loads(v) for v in LEDGER.with_name(LEDGER.name+'.anchors.jsonl').read_text().splitlines()]
    for a in anchors:
        if a['length_bytes']>len(data) or hashlib.sha256(data[:a['length_bytes']]).hexdigest()!=a['sha256']:
            raise ValueError('Invalid local issued-record anchor')
    if not anchors or anchors[-1]['length_bytes']!=len(data):
        raise ValueError('Unanchored record suffix')
    records=[json.loads(v) for v in data.splitlines()]
    if len(records)!=1:
        raise ValueError('Expected one first source-transfer forecast')
    f=records[0];schedule=json.loads((SOURCE/'issuer_event_verification.json').read_text())
    primary=ROOT/'output/paper_eps_forecasts'
    for name,field in [('forecast_ledger.jsonl','primary_forecast_ledger_sha256'),('score_ledger.jsonl','primary_score_ledger_sha256'),
                       ('secondary_benchmark_ledger.jsonl','prior_secondary_benchmark_ledger_sha256')]:
        if sha(primary/name)!=schedule[field]:
            raise ValueError('Prior paper records changed')
    source=json.loads((SOURCE/'public_provider_capture.json').read_text())
    card=re.search(r'## Costco Wholesale Upcoming Earnings Consensus(.*?)## Costco Wholesale Analyst EPS Estimates',source,re.S)
    if not card or 'December 10, 2026' not in card[1]:
        raise ValueError('Upcoming event mismatch')
    found=re.search(r'Consensus EPS Estimate\s+L326:     \$(\d+\.\d+)',card[1])
    other=re.search(r'The consensus earnings estimate is \$(\d+\.\d+) per share',source)
    if not found or not other:
        raise ValueError('Missing numerical provider evidence')
    baseline=Fraction(found[1]);secondary=Fraction(other[1])
    if baseline!=Fraction(str(f['primary_consensus_eps'])) or secondary!=Fraction(str(f['secondary_consensus_eps'])):
        raise ValueError('Wrong captured comparison')
    decision=stamp(f['source_observed_at_utc']);issued=stamp(f['issued_at_utc'])
    release=stamp(f['scheduled_release_at_utc'])
    if not stamp(freeze['at_utc'])<=issued or not decision<=issued<release:
        raise ValueError('Not a prospective issue')
    if f['scheduled_date']!=schedule['scheduled_date'] or f['scheduled_release_at_utc']!=schedule['scheduled_release_at_utc']:
        raise ValueError('Wrong issuer clock')
    age=(release.astimezone(NY).date()-decision.astimezone(NY).date()).days
    if not 0<age<=14 or age!=f['source_observation_lead_days']:
        raise ValueError('Capture not inside its disclosed observation horizon')
    eligible=[];seen=set()
    with HISTORY.open(newline='') as stream:
        for r in csv.DictReader(stream):
            if r['ticker']!='COST' or r['cutoff_days']!='1' or r['status']!='matched':
                continue
            if r['release_date_verified'].lower()!='true' or r['eps_basis_verified'].lower()!='true':
                continue
            day=dt.date.fromisoformat(r['reported_date']);snapshot=dt.date.fromisoformat(r['snapshot_date'])
            if not 0<(day-snapshot).days<=14:
                continue
            cutoff=dt.datetime.combine(day,dt.time.min,NY)
            if stamp(r['commit_at'])>=cutoff or day>=decision.astimezone(NY).date():
                continue
            try:
                actual=Fraction(r['actual_eps']);consensus=Fraction(r['consensus'])
            except (ValueError,ZeroDivisionError):
                continue
            if abs(consensus)<Fraction(1,100):
                continue
            if r['period_end'] in seen:
                raise ValueError('Duplicate historical quarter')
            seen.add(r['period_end'])
            eligible.append((r['reported_date'],r['period_end'],(actual-consensus)/abs(consensus),r['actual_source_url']))
    eligible.sort();chosen=eligible[-8:]
    if len(eligible)!=f['eligible_history_count'] or len(chosen)<4:
        raise ValueError('Invalid history count')
    stored=f['selected_prior_periods']
    if [(r[0],r[1],r[3]) for r in chosen]!=[(r['reported_date'],r['period_end'],r['actual_source_url']) for r in stored]:
        raise ValueError('Wrong last eight comparable historical labels')
    for r,s in zip(chosen,stored):
        if abs(float(r[2])-s['relative_error'])>1e-12:
            raise ValueError('Incorrect historical relative error')
    values=sorted(r[2] for r in chosen);correction=(values[(len(values)-1)//2]+values[len(values)//2])/2
    prediction=baseline+abs(baseline)*correction
    if abs(float(prediction)-f['forecast_eps'])>1e-12 or abs(float(correction)-f['correction_relative'])>1e-12:
        raise ValueError('Incorrect source-transfer forecast arithmetic')
    identity='|'.join(['COST','FY2027Q1',sha(SOURCE/'public_provider_capture.json'),'marketbeat_fiscal_ai'])
    if hashlib.sha256(identity.encode()).hexdigest()!=f['forecast_id']:
        raise ValueError('Forecast identity changed')
    if (f['original_archive_protocol_observation'] or f['approved_for_scoring'] or f['current_eps_basis_verified'] or
        f['publisher_update_time_verified'] or f['issuer_economic_period_end'] is not None or f['whisper_eps'] is not None):
        raise ValueError('Unsupported source/target approval or invented missing value')
    if 'commit_at' in f or 'commit_hash' in f:
        raise ValueError('A local capture is not a public archive commit')
    report=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,
        forecast_eps=float(prediction),exact_forecast_fraction=str(prediction),
        relative_correction=float(correction),eligible_reports=len(eligible),selected_reports=len(chosen),
        observation_lead_days=age,primary_and_secondary_sources_independently_parsed=True,
        original_paper_ledgers_unchanged=True,local_anchors_verified=True,actual_outcome_pending=True,
        publisher_update_time_and_basis_unverified=True,not_original_archive_protocol_observation=True,
        new_accuracy_or_trading_result=False,
        scope='Exact Fraction history/forecast replay, source contexts, disclosed observation clocks, issuer schedule and local integrity; no issuer-outcome, provider-basis, latest-update, cross-feed-equivalence or profit certificate.',
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),LEDGER,SOURCE/'issuance_result.json',HISTORY,SOURCE/'pre_forecast_freeze.json']})
    with (SOURCE/'independent_issuance_audit.json').open('x') as stream:
        json.dump(report,stream,indent=2);stream.write('\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
