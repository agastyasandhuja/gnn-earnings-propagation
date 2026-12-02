import copy
import json
from decimal import Decimal
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from costco_adjusted_operating_nowcast import ROOT, CONTROL, adjusted_predict, bounded


def inputs():
    try:
        rows = json.loads((ROOT / 'output/costco_quarterly_operating_panel_v2/quarterly_operating_rows.json').read_text())
        monthly = json.loads((ROOT / 'output/costco_operating_pilot_v1/source_alignment.json').read_text())[-1]['monthly']
        adjustments = json.loads((CONTROL / 'normalization_sources.json').read_text())
    except FileNotFoundError as error:
        pytest.skip(f"Costco replay input is unavailable: {Path(error.filename).relative_to(ROOT)}")
    return rows, monthly, adjustments


def test_normalizes_known_tax_benefit_without_mutating_source():
    rows, monthly, adjustments = inputs()
    before = copy.deepcopy(rows)
    result = adjusted_predict(rows, monthly, '2026-11-27', 2027, adjustments)
    assert rows == before
    assert result['normalization_components']['tax_provision_adjustment_usd_millions'] == '72'
    seasonal = next(r for r in rows if (r['fiscal_year'], r['fiscal_quarter']) == (2026, 1))
    tax = Decimal(seasonal['financial_rows']['income_tax']['values'][0])
    pretax = Decimal(seasonal['financial_rows']['pretax_income']['values'][0])
    assert abs(Decimal(result['components_decimal']['seasonal_effective_tax_rate']) - (tax + 72) / pretax) < Decimal('1e-27')


def test_future_financial_values_are_never_read():
    rows, monthly, adjustments = inputs()
    original = adjusted_predict(rows, monthly, '2026-11-27', 2027, adjustments)
    rows.append(dict(fiscal_year=2027, fiscal_quarter=1, conservative_known_by_date='2026-12-10', financial_rows=None))
    assert adjusted_predict(rows, monthly, '2026-11-27', 2027, adjustments) == original


def test_rejects_unavailable_normalization():
    rows, monthly, adjustments = inputs()
    next(a for a in adjustments if a['fiscal_year'] == 2026)['known_by_date'] = '2026-12-10'
    with pytest.raises(ValueError, match='prior-known'):
        adjusted_predict(rows, monthly, '2026-11-27', 2027, adjustments)


def test_rejects_nonfinite_and_oversized_disclosures():
    for value in ['NaN', 'Infinity', '1e100']:
        with pytest.raises(ValueError):
            bounded(value)
