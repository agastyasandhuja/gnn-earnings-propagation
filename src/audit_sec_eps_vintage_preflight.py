"""Independent raw-JSON source quality audit; no selector or payoff-engine import."""
import datetime as dt
import hashlib
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/sec_eps_vintage_preflight_20261126_network_retry'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    output = DATA / 'independent_source_audit.json'
    if output.exists(): raise ValueError('Preserve first source audit')
    result_path = DATA / 'preflight_results.json'; result = json.loads(result_path.read_text())
    freeze_path = DATA / 'source_plan_freeze.json'; freeze = json.loads(freeze_path.read_text())
    assert result['source_plan_freeze_sha256'] == sha(freeze_path)
    assert sha(ROOT / 'src/sec_eps_vintage_preflight.py') == freeze['implementation_sha256']
    assert sha(ROOT / 'docs/sec-eps-vintage-preflight.md') == freeze['protocol_sha256']
    reports = {}; total_raw = total_periods = total_changed = total_delayed = 0
    for ticker, item in result['issuers'].items():
        assert item['status'] == 'acquired'
        source = DATA / (ticker + '_EarningsPerShareDiluted.json')
        assert sha(source) == item['sha256'] and source.stat().st_size == item['bytes']
        doc = json.loads(source.read_text())
        assert int(doc['cik']) == item['cik'] and doc['taxonomy'] == 'us-gaap' and doc['tag'] == 'EarningsPerShareDiluted'
        raw = doc['units']['USD/shares']; grouped = defaultdict(list)
        for fact in raw:
            if fact.get('form') != '10-Q': continue
            if not all(fact.get(k) for k in ('start', 'end', 'filed', 'accn')): continue
            start, end, filed = (dt.date.fromisoformat(fact[k]) for k in ('start', 'end', 'filed'))
            if end < start or filed < end: continue
            if 59 <= (end-start).days <= 119: grouped[fact['start'], fact['end']].append(fact)
        expected_rows = []; changed = []; ambiguous = []; delayed = []
        for (start, end), facts in sorted(grouped.items()):
            ordered = sorted(facts, key=lambda r: (r['filed'], r['accn'], r['val']))
            initial_date = ordered[0]['filed']
            initial = [r for r in ordered if r['filed'] == initial_date]
            values = {r['val'] for r in initial}
            if len(values) > 1:
                ambiguous.append((start, end)); continue
            value = next(iter(values)); lag = (dt.date.fromisoformat(initial_date)-dt.date.fromisoformat(end)).days
            later = {r['val'] for r in ordered if r['filed'] > initial_date and r['val'] != value}
            expected_rows.append({'start': start, 'end': end, 'first_filed': initial_date, 'first_eps': value,
                                  'first_accessions': sorted({r['accn'] for r in initial}),
                                  'days_after_period_end': lag, 'later_distinct_values': sorted(later)})
            if later: changed.append((start, end))
            if lag > 120: delayed.append({'start': start, 'end': end, 'first_available_10q_filed': initial_date,
                                         'days_after_period_end': lag,
                                         'limitation': 'Earliest available 10-Q-tagged observation is a late comparative; not evidence of the original quarter report date.'})
        qa = item['source_quality']
        assert qa['earliest_period_rows'] == expected_rows
        assert qa['raw_USD_per_share_facts'] == len(raw) and qa['distinct_direct_quarter_periods'] == len(grouped)
        assert qa['unambiguous_earliest_periods'] == len(expected_rows)
        assert qa['periods_with_later_different_values'] == len(changed)
        assert {(r['start'], r['end']) for r in qa['changed_period_evidence']} == set(changed)
        assert {(r['start'], r['end']) for r in qa['ambiguous_earliest_periods']} == set(ambiguous)
        for changed_row in qa['changed_period_evidence']:
            facts = grouped[changed_row['start'], changed_row['end']]
            evidence = sorted([{'filed': r['filed'], 'accession': r['accn'], 'eps': r['val']} for r in facts
                               if r['filed'] > changed_row['first_filed'] and r['val'] != changed_row['first_eps']],
                              key=lambda r: (r['filed'], r['accession'], r['eps']))
            assert evidence == changed_row['later_evidence']
        reports[ticker] = {'source_file_written_at_utc': dt.datetime.fromtimestamp(source.stat().st_mtime, dt.timezone.utc).isoformat(),
                           'raw_facts_verified': len(raw), 'periods_verified': len(expected_rows),
                           'changed_periods_verified': len(changed), 'late_comparatives': delayed,
                           'timely_10q_periods_within_120_days': len(expected_rows)-len(delayed)}
        total_raw += len(raw); total_periods += len(expected_rows); total_changed += len(changed); total_delayed += len(delayed)
    audit = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'passed': True,
             'results_sha256': sha(result_path), 'audit_implementation_sha256': sha(Path(__file__)), 'issuers': reports,
             'raw_facts_verified': total_raw, 'quarter_periods_verified': total_periods,
             'later_changed_periods_verified': total_changed, 'late_comparative_periods': total_delayed,
             'timely_10q_periods_within_120_days': total_periods-total_delayed,
             'all_original_filings_manually_verified': False, 'analyst_forecasts_available': False,
             'strategy_payoffs_scored': False, 'profitable_edge_verified': False,
             'scope': 'Independent grouping, date/duration filters, earliest unique values/accessions and every later changed-value observation from four retained official SEC concept JSON files. Late first-available comparatives explicitly counted. No source-selector import, stock return, forecasting evaluation or trading success claim.'}
    output.write_text(json.dumps(audit, indent=2)+'\n')
    print(json.dumps({k:v for k,v in audit.items() if k != 'issuers'}, indent=2))


if __name__ == '__main__': main()
