"""Independent issuer/quarter matrix replay; no diagnostic imports."""
from collections import Counter
import datetime as dt
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import random
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/acquired/common_calibration_diagnostic_20261128'
OUT = ROOT/'output/common_calibration_diagnostic'


def close(a, b):
    assert abs(float(a)-float(b)) < 1e-11, (a,b)


def main():
    frozen = json.loads((DATA/'freeze.json').read_text())
    for name, expected in frozen['sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected
    parent = json.loads((ROOT/'output/broad_archive_calibration/predictions.json').read_text())
    results = json.loads((OUT/'results.json').read_text())
    for panel_name in ('primary', 'same_report_filing_date'):
        rows = parent[panel_name]
        firms = sorted({r['ticker'] for r in rows})
        def quarter(row):
            return str(row['filing_date'][:4])+'-Q'+str((int(row['filing_date'][5:7])+2)//3)
        blocks = sorted({quarter(r) for r in rows})
        counts = np.zeros((len(blocks),len(firms)), dtype=int)
        baseline = np.zeros_like(counts, dtype=float)
        corrected = np.zeros_like(counts, dtype=float)
        for row in rows:
            i, j = blocks.index(quarter(row)), firms.index(row['ticker'])
            target = Decimal(str(row['target']))
            correction = Decimal(str(row['corrections']['pooled_median']))
            counts[i,j] += 1
            baseline[i,j] += float(abs(target))
            corrected[i,j] += float(abs(target-correction))
        saved = results[panel_name]
        close(np.mean(baseline.sum(axis=0)/counts.sum(axis=0)), saved['consensus_equal_issuer_mae'])
        close(np.mean(corrected.sum(axis=0)/counts.sum(axis=0)), saved['common_equal_issuer_mae'])
        improvement = baseline-corrected
        close(np.mean(improvement.sum(axis=0)/counts.sum(axis=0)), saved['improvement'])
        for j, name in enumerate(firms):
            close(improvement[:,j].sum()/counts[:,j].sum(), saved['per_issuer_improvement'][name])
        for i, name in enumerate(blocks):
            ok = counts[i] > 0
            close(np.mean(improvement[i,ok]/counts[i,ok]), saved['per_quarter_improvement'][name])
        rng = random.Random(17)
        draws = []
        for _ in range(5000):
            selected = rng.choices(list(range(len(blocks))), k=len(blocks))
            multiplicity = np.bincount(selected, minlength=len(blocks))
            numerator = multiplicity@improvement
            denominator = multiplicity@counts
            admitted = denominator > 0
            draws.append(float(np.mean(numerator[admitted]/denominator[admitted])))
        draws.sort()
        close(draws[125], saved['ci95'][0]); close(draws[4874], saved['ci95'][1])
        close(draws[125], saved['one_sided_97_5_lower'])
        assert saved['reports'] == len(rows) and saved['companies'] == len(firms)
        assert saved['quarters'] == len(blocks)
        assert saved['status'] == 'POST_HOC_SOURCE_UNVERIFIED_NOT_A_SUCCESS_GATE'
    clocks = json.loads((OUT/'all_clock_records.json').read_text())
    assert len(clocks) == len(parent['primary']) == 591
    for original, recorded in zip(parent['primary'], clocks):
        assert (original['ticker'],original['period_end']) == (recorded['ticker'],recorded['period_end'])
        timestamp = dt.datetime.fromisoformat(original['actual_known_at'].replace('Z','+00:00'))
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=dt.timezone.utc)
        known_date = timestamp.astimezone(ZoneInfo('America/New_York')).date()
        lag = (known_date-dt.date.fromisoformat(original['filing_date'])).days
        assert lag == recorded['observed_minus_proxy_days']
        assert recorded['actual_observed_ny_date'] == str(known_date)
        assert recorded['review_flag_over_14_days'] == (lag > 14)
        assert not recorded['source_verified'] and not recorded['exclude_from_existing_scores']
        m = json.loads((ROOT/'data/acquired/broad_earnings_20261119/issuer_identity'/f"{original['ticker']}_submissions.json").read_text())
        f = original['filing_candidates'][0]
        expected = 'https://www.sec.gov/Archives/edgar/data/'+str(int(m['cik']))+'/'+f['accessionNumber'].replace('-','')+'/'+f['primaryDocument']
        assert recorded['proxy_source_url'] == expected
    counts = results['clock_review']
    assert counts['over_14_days'] == sum(r['observed_minus_proxy_days'] > 14 for r in clocks)
    assert counts['over_30_days'] == sum(r['observed_minus_proxy_days'] > 30 for r in clocks)
    assert counts['negative_lag'] == sum(r['observed_minus_proxy_days'] < 0 for r in clocks)
    queue = json.loads((OUT/'clock_review_queue.json').read_text())
    expected = sorted(clocks, key=lambda r: (-r['observed_minus_proxy_days'],r['ticker'],r['period_end']))[:12]
    assert queue == expected
    assert not results['verified_forecasting_or_trading_success'] and not results['goal_achieved']
    review = json.loads((DATA/'source_clock_review.json').read_text())
    for name, expected_hash in {**review['metadata_sha256'], **review['source_excerpt_sha256']}.items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected_hash
    source_sections = []
    for path in sorted(DATA.glob('web_source_batch_*.json')):
        capture = json.loads(path.read_text())
        assert isinstance(capture['content'], str)
        source_sections.extend(capture['content'].split('--------------------------------------------------------------------------------'))
    assert len(review['rows']) == 12
    for selected, reviewed in zip(queue, review['rows']):
        assert all(reviewed[k] == v for k,v in selected.items())
        assert any(reviewed['proxy_source_url'] in s and reviewed['verbatim_evidence_anchor'] in s
                   for s in source_sections), 'anchor must occur in the corresponding page excerpt'
        assert reviewed['main_form_reviewed'] and not reviewed['exact_quarter_eps_clock_approved']
        assert not reviewed['consensus_eps_basis_approved'] and not reviewed['corrected_scoring_record_created']
    audit = {'passed': True, 'panels': 2, 'bootstrap_draws_per_panel': 5000,
             'clock_records_checked': 591, 'source_queue_records_checked': 12,
             'manual_source_review_anchors_and_hashes_checked': 12,
             'method': 'Independent Decimal losses, issuer-quarter sum/count matrices and block multiplicities; no scorer imports.',
             'source_certification': False,
             'results_sha256': hashlib.sha256((OUT/'results.json').read_bytes()).hexdigest()}
    path = OUT/'independent_audit.json'
    # Additional source checks are a separate receipt; preserve the first numerical audit.
    path = OUT/'independent_source_and_metric_audit.json'
    if path.exists():
        assert json.loads(path.read_text()) == audit
    else:
        path.write_text(json.dumps(audit, indent=2)+'\n')
    print(json.dumps(audit, indent=2))


if __name__ == '__main__':
    main()
