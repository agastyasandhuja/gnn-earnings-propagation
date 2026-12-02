import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from prepare_costco_quarterly_operating_panel_v2 import extract

FILES=Path(__file__).resolve().parents[1]/'data/ecosystems/staples/bias_confirmation/issuer_releases'


def extract_release(filename):
    path = FILES / filename
    if not path.is_file():
        pytest.skip(f"Local Costco earnings exhibit is unavailable: {filename}")
    return extract(path)


def test_older_separate_preopening_expense_is_preserved():
    r=extract_release('COST_2021-03-04_0001193125-21-069673.json')
    assert r['financial_rows']['separately_presented_preopening_expenses']['values']==['9','7','31','21']
    assert r['financial_rows']['selling_general_administrative']['values'][0]=='4342'
    assert r['preopening_presentation']=='explicit_separate_expense_row'
    assert r['fiscal_year']==2021 and r['fiscal_quarter']==2


def test_share_count_does_not_absorb_the_next_balance_sheet():
    r=extract_release('COST_2022-03-04_0001193125-22-065629.json')
    assert r['financial_rows']['diluted_shares_thousands']['values'][0]=='444916'
    assert r['financial_rows']['signed_nci_adjustment']['values'][0]=='-21'
    assert r['financial_rows']['diluted_eps']['values'][0]=='2.92'


def test_53_week_year_is_not_a_normal_length_quarter_or_year_to_date_target():
    r=extract_release('COST_2023-09-26_0000909832-23-000038.json')
    assert [v['fiscal_weeks'] for v in r['columns']]==[17,16,53,52]
    assert r['financial_rows']['net_sales']['values']==['77430','70764','237710','222730']
    assert r['financial_rows']['diluted_eps']['values']==['4.86','4.20','14.16','13.14']
    assert not r['analyst_compatible_eps_basis_verified']


def test_absent_separate_expense_is_not_imputed_as_an_economic_zero():
    r=extract_release('COST_2025-12-11_0000909832-25-000164.json')
    assert 'separately_presented_preopening_expenses' not in r['financial_rows']
    assert r['preopening_presentation']=='not_separately_presented_not_economic_zero'
    assert r['money_unit']=='USD_millions' and r['diluted_shares_unit']=='thousands'
