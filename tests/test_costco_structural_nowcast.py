import copy
from decimal import Decimal
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from costco_structural_nowcast import predict


def inputs():
    seasonal=dict(fiscal_year=2025,fiscal_quarter=1,conservative_known_by_date='2024-12-12',
        money_unit='USD_millions',eps_unit='USD_per_share',diluted_shares_unit='thousands',
        columns=[dict(end='2024-11-24',fiscal_weeks=12)],
        financial_rows={k:dict(values=[v]) for k,v in dict(net_sales='100',membership_fees='10',
            operating_income='20',pretax_income='20',income_tax='5',diluted_eps='15',diluted_shares_thousands='1000').items()})
    latest=copy.deepcopy(seasonal);latest.update(fiscal_quarter=4,conservative_known_by_date='2025-09-25',
        columns=[dict(end='2025-08-31',fiscal_weeks=17),dict(end='2024-09-01',fiscal_weeks=16)])
    latest['financial_rows']['membership_fees']['values']=['17','16']
    latest['financial_rows']['pretax_income']['values']=['37']
    m=dict(stated_publication_date='2025-11-05',current_partial_net_sales_usd_billions='9',
        prior_comparable_partial_net_sales_usd_billions='9',source_url='https://issuer.example/sales')
    return [seasonal,latest],m


def test_extra_fiscal_week_is_not_membership_growth_and_nonoperating_income_is_scaled():
    rows,m=inputs();p=predict(rows,m,'2025-11-27',2026)['components_decimal']
    assert p['membership_fee_growth_per_week']=='1'
    assert p['membership_fees_usd_millions']=='10'
    assert p['nonoperating_income_usd_millions']=='12'
    assert Decimal(p['forecast_gaap_diluted_eps'])==Decimal('24')


def test_future_target_financial_values_are_not_read():
    class NeverRead(dict):
        def __getitem__(self,key):
            raise AssertionError('Future financial data was accessed')
    rows,m=inputs();baseline=predict(rows,m,'2025-11-27',2026)
    rows.append(dict(fiscal_year=2026,fiscal_quarter=1,conservative_known_by_date='2025-12-11',
                     financial_rows=NeverRead()))
    assert predict(rows,m,'2025-11-27',2026)==baseline


def test_wrong_share_units_rejected_before_publishing_a_forecast():
    rows,m=inputs();rows[-1]['diluted_shares_unit']='millions'
    with pytest.raises(ValueError,match='units'):predict(rows,m,'2025-11-27',2026)


def test_monthly_publication_must_precede_the_simulated_decision():
    rows,m=inputs();m['stated_publication_date']='2025-11-27'
    with pytest.raises(ValueError,match='unavailable'):predict(rows,m,'2025-11-27',2026)
