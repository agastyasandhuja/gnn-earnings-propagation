"""Independent source membership/chronology and saved evidence checks."""
import datetime as dt
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/acquired/common_calibration_clock_followup_20261128'
OUT = ROOT/'output/common_calibration_periodic_clock_inventory'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    freeze = json.loads((DATA/'periodic_inventory_freeze.json').read_text())
    for path, value in freeze['sha256'].items():
        assert digest(ROOT/path) == value
    plan = json.loads((DATA/'source_plan.json').read_text())
    assert digest(ROOT/'output/common_calibration_diagnostic/all_clock_records.json') == plan['source_sha256']
    assert digest(ROOT/'data/acquired/common_calibration_diagnostic_20261128/source_clock_review.json') == plan['prior_review_sha256']
    full = json.loads((ROOT/'output/common_calibration_diagnostic/all_clock_records.json').read_text())
    flagged = [r for r in full if r['observed_minus_proxy_days'] > 14 or r['observed_minus_proxy_days'] < 0]
    assert flagged == plan['rows'] and len(flagged) == 36
    review = json.loads((DATA/'complete_flagged_source_review.json').read_text())
    for path, value in review['source_excerpt_sha256'].items():
        assert digest(ROOT/path) == value
    sections = []
    folders = [DATA, ROOT/'data/acquired/common_calibration_diagnostic_20261128']
    for folder in folders:
        for path in folder.glob('web*.json'):
            sections.extend(json.loads(path.read_text())['content'].split('--------------------------------------------------------------------------------'))
    reviewed = {(r['ticker'],r['period_end']):r for r in review['rows']}
    assert len(reviewed) == 36 and set(reviewed) == {(r['ticker'],r['period_end']) for r in flagged}
    for original in flagged:
        row = reviewed[(original['ticker'],original['period_end'])]
        assert all(row[k] == v for k,v in original.items())
        assert any(row['proxy_source_url'] in s and row['verbatim_evidence_anchor'] in s for s in sections)
        assert row['main_form_reviewed'] and not row['corrected_scoring_record_created']
        assert not row['consensus_eps_basis_approved'] and not row['exact_quarter_eps_clock_approved']
    types = [r['main_form_category'] for r in review['rows']]
    assert types.count('annual_results_quarter_bridge_unresolved') == 1
    assert types.count('quarterly_results_later_than_10q') == 1
    assert len(types)-2 == review['partial_or_other_nonfinal_updates'] == 34
    parent = json.loads((ROOT/'output/broad_archive_calibration/predictions.json').read_text())['primary']
    saved = json.loads((OUT/'all_records.json').read_text())
    summary = json.loads((OUT/'summary.json').read_text())
    assert len(parent) == len(saved) == 591
    flags = {k:0 for k in ('periodic_precedes_proxy','periodic_precedes_forecast_commit_date',
                           'periodic_same_forecast_commit_date','periodic_precedes_actual_observation_date')}
    candidate_total = 0
    for source, output in zip(parent, saved):
        assert (source['ticker'],source['period_end']) == (output['ticker'],output['vendor_period_end'])
        metadata = json.loads((ROOT/'data/acquired/broad_earnings_20261119/issuer_identity'/f"{source['ticker']}_submissions.json").read_text())
        filings = metadata['filings']['recent']
        target = dt.date.fromisoformat(source['period_end'])
        matched = {}
        for index in range(len(filings['form'])):
            form = filings['form'][index]
            if form.endswith('/A') or form not in ('10-K','10-Q'):
                continue
            period_text = filings['reportDate'][index]
            if not period_text:
                continue
            period = dt.date.fromisoformat(period_text)
            if not target-dt.timedelta(days=7) <= period <= target+dt.timedelta(days=7):
                continue
            date = dt.date.fromisoformat(filings['filingDate'][index])
            if date < period:
                continue
            accession = filings['accessionNumber'][index]
            assert accession not in matched
            matched[accession] = {'form':form,'report_date':str(period),'filing_date':str(date),
                                  'period_difference_days':(period-target).days,'accession':accession,
                                  'source_url':'https://www.sec.gov/Archives/edgar/data/'+str(int(metadata['cik']))+'/'+accession.replace('-','')+'/'+filings['primaryDocument'][index]}
        assert matched == {r['accession']:r for r in output['candidates']}
        assert output['candidate_count'] == len(matched)
        assert output['distinct_candidate_report_dates'] == sorted({r['report_date'] for r in matched.values()})
        assert output['ambiguous_distinct_report_dates'] == (len(output['distinct_candidate_report_dates']) > 1)
        first = min(r['filing_date'] for r in matched.values()) if matched else None
        assert first == output['earliest_periodic_filing_date']
        candidate_total += int(bool(matched))
        dates = []
        for field in ('commit_at','actual_known_at'):
            stamp = dt.datetime.fromisoformat(source[field].replace('Z','+00:00'))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=dt.timezone.utc)
            dates.append(stamp.astimezone(ZoneInfo('America/New_York')).date().isoformat())
        assert dates == [output['forecast_commit_ny_date'],output['actual_observation_ny_date']]
        expected = {'periodic_precedes_proxy':bool(first and first < source['filing_date']),
                    'periodic_precedes_forecast_commit_date':bool(first and first < dates[0]),
                    'periodic_same_forecast_commit_date':bool(first and first == dates[0]),
                    'periodic_precedes_actual_observation_date':bool(first and first < dates[1])}
        for key,value in expected.items():
            assert output[key] == value
            flags[key] += int(value)
        assert not output['exact_quarter_eps_clock_approved'] and not output['consensus_eps_basis_approved']
        assert not output['performance_exclusion_created']
    assert candidate_total == summary['with_periodic_candidates'] == 591
    assert summary['companies'] == len({r['ticker'] for r in parent}) == 84
    assert summary['without_periodic_candidates'] == 0
    assert summary['ambiguous_distinct_report_dates'] == sum(r['ambiguous_distinct_report_dates'] for r in saved) == 0
    for key,value in flags.items():
        assert summary[key] == value
    assert not summary['scores_changed'] and not summary['goal_achieved']
    goss = json.loads((DATA/'goss_prior_publication_bridge.json').read_text())
    source = next(r for r in parent if (r['ticker'],r['period_end']) == ('GOSS','2026-03-31'))
    assert Decimal(source['actual_eps']) == Decimal(goss['quarterly_gaap_eps'])
    assert goss['vendor_period_end'] == source['period_end']
    goss_inventory = next(r for r in saved if (r['ticker'],r['vendor_period_end']) == ('GOSS','2026-03-31'))
    periodic = next(r for r in goss_inventory['candidates'] if r['source_url'] == goss['periodic_source_url'])
    assert periodic['form'] == '10-Q' and periodic['report_date'] == '2026-03-31'
    assert periodic['filing_date'] == goss['periodic_filing_date'] == '2026-05-15'
    assert goss['results_press_release_date'] == source['filing_date'] == '2026-05-18'
    assert goss['archive_observation_at_utc'] == source['actual_known_at']
    assert goss['archive_observation_ny_date'] == goss_inventory['actual_observation_ny_date'] == '2026-05-17'
    assert goss['periodic_filing_date'] < '2026-05-17' < goss['results_press_release_date']
    assert any(goss['periodic_source_url'] in s and '(0.20)' in s and 'Three months ended March 31' in s for s in sections)
    assert any(goss['filing_index_url'] in s and '2026-05-15' in s and '2026-03-31' in s for s in sections)
    assert not goss['exhaustive_first_public_release_certified'] and not goss['consensus_basis_approved']
    result = {'passed':True,'all_primary_forecasts_checked':591,'flagged_source_forms_checked':36,
              'numerical_scores_changed':False,'earlier_periodic_value_bridge_checked':True,
              'manual_source_interpretations_independently_certified':False,
              'coverage_note':'Verifies deterministic membership, chronology, hashes and evidence anchors; not exhaustive public release or analyst EPS basis.',
              'summary_sha256':digest(OUT/'summary.json')}
    path = OUT/'independent_audit.json'
    if path.exists():
        assert json.loads(path.read_text()) == result
    else:
        path.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
