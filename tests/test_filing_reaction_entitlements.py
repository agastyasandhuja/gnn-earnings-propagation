from copy import deepcopy
from decimal import Decimal

import pytest

from src.filing_reaction_entitlements import conversion, quantity, reviewed_inventory


def term(kind="mixed"):
    return dict(permno=13314, legal_completion_date="2019-07-31",
                primary_common_share_terms_reviewed=True,
                consideration_type=kind, source_url="https://www.sec.gov/example",
                cash_per_common_share="11.00", successor_shares_per_common_share="0.9287",
                successor_legal_security="FIS common stock")


def test_worldpay_received_assets_are_claims_not_spendable_cash():
    result = conversion(term()).for_shares("100.125")
    assert [(c["kind"], c["units"]) for c in result["claims"]] == [
        ("cash_receivable", "1101.37500"),
        ("successor_share_entitlement", "92.9860875"),
    ]
    assert all(c["valuation"] is None and not c["immediately_spendable"]
               and not c["payment_or_delivery_verified"] for c in result["claims"])
    assert result["approved_for_account_override"] is False


def test_vmware_non_election_cash_overrides_dealwide_stock_alternative():
    t = term("election_and_proration")
    t["permno"] = 92257
    t["nonelection_allocation_observation"] = dict(
        permno=92257, primary_nonelection_allocation_reviewed=True,
        source_url="https://www.broadcom.com/example", reported_precision="Published cash term",
        cash_per_old_common_share="142.50", successor_shares_per_old_common_share="0",
        successor_legal_security=None,
    )
    r = conversion(t).for_shares("100")
    assert len(r["claims"]) == 1
    assert r["claims"][0]["units"] == "14250.00"
    assert r["claims"][0]["kind"] == "cash_receivable"


def test_unresolved_proration_never_falls_back_to_an_elected_or_average_outcome():
    r = conversion(term("election_and_proration")).for_shares("100")
    assert r["state"] == "non_election_allocation_unresolved"
    assert r["claims"] == []


def test_explicit_zero_cash_in_stock_only_source_is_not_a_cash_payment():
    t = term("stock")
    t.update(cash_per_common_share="0", successor_shares_per_common_share="0.485",
             successor_legal_security="Twilio Class A common stock")
    claims = conversion(t).for_shares("100")["claims"]
    assert len(claims) == 1 and claims[0]["units"] == "48.500"
    assert claims[0]["kind"] == "successor_share_entitlement"
    t["cash_per_common_share"] = "1"
    with pytest.raises(ValueError):
        conversion(t)


def test_contingent_right_keeps_quantity_without_a_zero_or_milestone_valuation():
    t = term("cash_and_contingent_right")
    t.update(permno=15282, cash_per_common_share="40.00",
             successor_shares_per_common_share=None, successor_legal_security=None)
    rights = dict(permno=15282, source_url="https://www.sec.gov/cvr",
                  rights=[dict(identifier="Chinook CVR", units_per_old_common_share="1",
                               nominal_future_milestone_maximum_per_right="4.00")])
    r = conversion(t, rights).for_shares("100")
    assert [c["units"] for c in r["claims"]] == ["4000.00", "100"]
    assert r["claims"][1]["kind"] == "contingent_right"
    assert r["claims"][1]["valuation"] is None
    assert conversion(t).for_shares("100")["state"] == "contingent_right_terms_unresolved"


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "-1", "1e10", "1;eval()", 1.0, True])
def test_quantities_reject_nonfinite_negative_executable_or_float_values(bad):
    with pytest.raises(ValueError):
        quantity(bad)


def test_inventory_preserves_quote_cases_and_rejects_issuer_mismatches_duplicates():
    t = term()
    rows = [dict(case_index=0, permno=13314, gap_date="2019-07-31", term_observation=t),
            dict(case_index=1, permno=12583, gap_date="2018-02-15", term_observation=None)]
    r = reviewed_inventory(dict(rows=rows), [])
    assert len(r) == 2 and r[1]["state"] == "nonmerger_quote_case_unresolved"
    assert all(not c["approved_for_account_override"] for c in r)
    with pytest.raises(ValueError):
        reviewed_inventory(dict(rows=rows + [deepcopy(rows[0])]), [])
    rows[0]["term_observation"]["permno"] = 99999
    with pytest.raises(ValueError):
        reviewed_inventory(dict(rows=rows), [])


def test_contradictory_cash_only_and_missing_mixed_share_terms_are_rejected():
    with pytest.raises(ValueError):
        conversion(term("cash"))
    t = term()
    t["successor_shares_per_common_share"] = None
    with pytest.raises(ValueError):
        conversion(t)
    t["successor_shares_per_common_share"] = "0"
    t["successor_legal_security"] = None
    with pytest.raises(ValueError):
        conversion(t)
    assert quantity("0.9287") == Decimal("0.9287")
