from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from bridge_supplier_quarterly_revenue_v2 import extract


def test_units_before_heading_keep_quarter_before_annual():
    text = ('Amounts in Millions Except Per Share Amounts Consolidated Earnings Information '
            'Three Months Ended June 30 Fiscal Year Ended June 30 2025 2024 '
            'NET SALES $ 20,889 $ 20,532 2% $ 84,284 $ 84,039')
    result = extract(text, dict(ticker='PG', vendor_period='2025-06', issuer_period_end=''))
    assert len(result) == 1 and result[0]['original_revenue_usd'] == '20889000000'


def test_zero_width_cells_and_fourteen_week_quarter():
    text = ('Consolidated Statements of Operations (in millions) FOURTH QUARTER '
            'Fourteen Weeks Ended Thirteen Weeks Ended May 31, 2026 May 25, 2025 '
            'Net sales \u200b $ 2,882.1 \u200b $ 2,781.8')
    result = extract(text, dict(ticker='CAG', vendor_period='2026-05', issuer_period_end=''))
    assert len(result) == 1 and result[0]['original_revenue_usd'] == '2882100000.0'


def test_annual_statement_is_not_a_quarter_label():
    text = ('Consolidated Statements of Earnings (in millions) FOURTH QUARTER YEAR TO DATE '
            'Fifty-Two Weeks Ended May 25, 2025 May 26, 2024 Net sales $ 11,612.8 $ 12,050.9')
    assert extract(text, dict(ticker='CAG', vendor_period='2025-05', issuer_period_end='')) == []


def test_loss_heading_and_explicit_fiscal_bridge():
    text = ('Consolidated Statements of (Loss) Earnings and Supplementary Information '
            '(In Millions) Quarter Ended August 3, 2025 July 28, 2024 Net sales $ 2,321 $ 2,293')
    assert extract(text, dict(ticker='CPB', vendor_period='2025-07', issuer_period_end='')) == []
    result = extract(text, dict(ticker='CPB', vendor_period='2025-07', issuer_period_end='2025-08-03'))
    assert len(result) == 1 and result[0]['original_revenue_usd'] == '2321000000'
