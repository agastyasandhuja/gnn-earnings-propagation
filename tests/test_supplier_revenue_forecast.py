import copy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from supplier_revenue_forecast import ROOT, inputs_for, positive, fit, forecast, OWN, CUSTOMER


def test_future_and_current_target_amounts_are_not_read_for_features():
    try:
        labels = json.loads((ROOT / 'output/supplier_quarterly_revenue_release_bridge_v2/complete_132_revenue_label_panel.json').read_text())['labels']
        source = json.loads((ROOT / 'output/supplier_revenue_sources_v2/benchmark_matches_exact_window.json').read_text())['rows']
    except FileNotFoundError as error:
        pytest.skip(f"Supplier-revenue replay input is unavailable: {Path(error.filename).relative_to(ROOT)}")
    early = {(r['ticker'], r['vendor_period']): r for r in source if r['role'] == 'pre_customer' and r['state'] == 'matched_dated_exact_period_consensus'}
    target = next(r for r in labels if r['decision_date'] == '2025-02-20' and r['ticker'] == 'PG')
    want = inputs_for(target, labels, early, {})
    poisoned = copy.deepcopy(labels)
    for r in poisoned:
        if r['label_known_by_date'] >= target['decision_date']:
            r['original_revenue_usd'] = 'FUTURE_VALUE_MUST_NOT_BE_PARSED'
    assert inputs_for(target, poisoned, early, {}) == want


def test_latest_own_report_does_not_skip_to_an_older_growth_pair():
    labels = [dict(ticker='PG', period_end=p, issuer_period_end=p + '-30',
                   label_known_by_date=d, original_revenue_usd=v) for p, d, v in [
                       ('2024-09', '2024-10-20', '120'), ('2024-06', '2024-07-20', '110'),
                       ('2023-06', '2023-07-20', '100')]]
    target = dict(ticker='PG', period_end='2024-12', decision_date='2024-11-20')
    early = {('PG', '2024-12'): dict(consensus_raw='125', source_row=dict(year_ago='100'),
                                   source_commit='public', snapshot_date='2024-11-17')}
    result = inputs_for(target, labels, early, {})
    assert result['own_latest_key'] == ('PG', '2024-09')
    assert result['values']['own_growth'] is None


def test_prediction_does_not_change_training_transformations():
    values = {k: 0. for k in CUSTOMER}
    rows = [dict(features=dict(values=dict(values, bias=v)), training_target=v / 2) for v in [-.1, 0., .1]]
    spec = fit(rows, OWN); before = copy.deepcopy(spec)
    forecast(dict(values=dict(values, bias=1e4)), dict(own=spec))
    assert spec == before


def test_rejects_nonfinite_and_nonpositive_denominators():
    for value in ['NaN', 'Infinity', '-1', '0']:
        with pytest.raises(ValueError):
            positive(value)
