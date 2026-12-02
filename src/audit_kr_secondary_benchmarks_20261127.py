"""Independently check retained web displays and prospective benchmark records."""
import datetime as dt
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'data/acquired/kr_secondary_benchmarks_20261127'
PAPER = ROOT/'output/paper_eps_forecasts'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def anchored(path):
    data = path.read_bytes()
    rows = [json.loads(v) for v in path.with_name(path.name+'.anchors.jsonl').read_text().splitlines()]
    for r in rows:
        if r['length_bytes'] > len(data) or hashlib.sha256(data[:r['length_bytes']]).hexdigest() != r['sha256']:
            raise ValueError('Invalid immutable ledger prefix')
    if not rows or rows[-1]['length_bytes'] != len(data):
        raise ValueError('Unanchored ledger suffix')
    return [json.loads(v) for v in data.splitlines()]


def main():
    plan = json.loads((SOURCE/'capture_plan.json').read_text())
    primary = PAPER/'forecast_ledger.jsonl'; scores = PAPER/'score_ledger.jsonl'
    if sha(primary) != plan['primary_forecast_ledger_sha256'] or sha(scores) != plan['primary_score_ledger_sha256']:
        raise ValueError('Original primary forecast or score changed during capture')
    if sha(ROOT/'docs/protocol-kr-secondary-benchmarks.md') != plan['protocol_sha256']:
        raise ValueError('Capture protocol changed')
    capture = SOURCE/'web_response_capture.json'
    if capture.stat().st_size > 2_000_000 or sha(capture) != plan['source_capture_sha256']:
        raise ValueError('Changed or oversized source capture')
    text = json.loads(capture.read_text())
    # Use only the upcoming EPS card, not the prior $1.05 estimate or year table.
    consensus = re.search(r'The consensus earnings estimate is \$(\d+\.\d+) per share',text)
    whisper = re.search(r'L48: Earnings Whisper\s+L49:\s+L50: \$(\d+\.\d+)',text)
    card = re.search(r'L319: ## Kroger Upcoming Earnings Consensus(.*?)L329:',text,re.S)
    if not consensus or not whisper or not card or 'December 3, 2026' not in card[1]:
        raise ValueError('Missing expected upcoming source context')
    market = re.search(r'Consensus EPS Estimate\s+L325:     \$(\d+\.\d+)',card[1])
    if not market or 'Pardon Our Interruption' not in text:
        raise ValueError('Missing source or retained failed-provider state')
    observed = {('earnings_whispers','consensus'):Decimal(consensus[1]),
                ('earnings_whispers','whisper'):Decimal(whisper[1]),
                ('marketbeat_fiscal_ai','consensus'):Decimal(market[1])}
    forecasts = anchored(primary)
    chosen = [r for r in forecasts if r['forecast_id']==plan['primary_forecast_id']]
    if len(chosen)!=1 or chosen[0]['ticker']!='KR' or chosen[0]['period_end']!='2026-10':
        raise ValueError('Primary target identity mismatch')
    f = chosen[0]; ledger = PAPER/'secondary_benchmark_ledger.jsonl'
    records = [r for r in anchored(ledger) if r['primary_forecast_id']==f['forecast_id']]
    if len(records)!=3 or {(r['provider'],r['measure']) for r in records} != observed.keys():
        raise ValueError('Missing, duplicated or invented provider benchmark')
    checks = []
    with localcontext() as ctx:
        ctx.prec=50
        for r in records:
            timestamp = dt.datetime.fromisoformat(r['recorded_at_utc'])
            release = dt.date.fromisoformat(f['scheduled_date'])
            if timestamp.tzinfo is None or timestamp.astimezone(ZoneInfo('America/New_York')).date()>=release:
                raise ValueError('Benchmark not captured on a prior calendar day')
            if timestamp.isoformat()!=plan['recorded_at_utc'] or r['scheduled_report_date']!=f['scheduled_date']:
                raise ValueError('Wrong event/capture clock')
            identity = '|'.join([f['forecast_id'],r['provider'],r['measure'],r['recorded_at_utc']])
            if hashlib.sha256(identity.encode()).hexdigest()!=r['benchmark_id']:
                raise ValueError('Benchmark identifier mismatch')
            value = observed[r['provider'],r['measure']]; model = Decimal(str(f['forecast_eps']))
            if Decimal(r['eps_decimal'])!=value or Decimal(r['model_eps_decimal'])!=model:
                raise ValueError('Captured number or model prediction differs')
            if (Decimal(r['model_minus_display_eps_decimal'])!=model-value or
                Decimal(r['equal_absolute_error_actual_eps_midpoint'])!=(model+value)/2):
                raise ValueError('Comparison arithmetic mismatch')
            if r['source_capture_sha256']!=sha(capture) or r['primary_forecast_ledger_sha256_at_capture']!=sha(primary):
                raise ValueError('Observation provenance mismatch')
            if r['eps_basis_verified'] or r['approved_for_scoring'] or r['publisher_update_timestamp_verified']:
                raise ValueError('Unverified display promoted to approved/latest compatible evidence')
            if r['upstream_analyst_population_independent_verified']:
                raise ValueError('Unsupported independent analyst-population claim')
            checks.append(dict(provider=r['provider'],measure=r['measure'],eps_decimal=str(value),
                               model_minus_display=str(model-value),equal_error_actual_midpoint=str((model+value)/2)))
    report = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,benchmarks=checks,
        source_values_independently_parsed=True,original_forecast_and_score_ledgers_unchanged=True,
        local_ledger_prefix_anchors_verified=True,new_accuracy_or_profit_result=False,
        scope='Independent source-display parsing, record identity, chronology, exact arithmetic and local byte integrity; not provider basis equivalence, latest estimates, independent upstream panels, trusted third-party timestamps or forecasting accuracy.',
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),capture,SOURCE/'capture_plan.json',
            primary,scores,ledger,ledger.with_name(ledger.name+'.anchors.jsonl')]})
    with (SOURCE/'independent_capture_audit.json').open('x') as stream:
        json.dump(report,stream,indent=2);stream.write('\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
