"""Independent source-field/Fraction replay, without importing the claim builder.

Verifies transcription and inventory preservation, not source interpretation,
broker cash, successor delivery, fair values or execution availability.
"""
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "output/filing_customer_reaction_v1/corporate_source_recovery_v1"
OUT = REC / "entitlement_ledger_v1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    source_path = REC / "term_review_status_batch04.json"
    right_path = REC / "contingent_right_terms_observations.json"
    output_path = OUT / "per_old_share_claims.json"
    manifest_path = OUT / "manifest.json"
    source = json.loads(source_path.read_text())["rows"]
    right_rows = json.loads(right_path.read_text())["rows"]
    records = json.loads(output_path.read_text())
    manifest = json.loads(manifest_path.read_text())
    for name, expected in manifest["hashes"].items():
        path = (ROOT / name).resolve()
        assert path.is_relative_to(ROOT) and sha(path) == expected, name
    assert len(source) == len(records) == 101
    assert len({r["case_index"] for r in records}) == 101
    assert len({r["permno"] for r in records}) == 101
    rights = {r["permno"]: r for r in right_rows}
    components_checked = 0
    unknown_quotes, unknown_elections = set(), set()
    for s, out in zip(source, records):
        for field in ["case_index", "permno", "gap_date"]:
            assert s[field] == out[field], (field, s["permno"])
        assert out["approved_for_account_override"] is False
        term = s["term_observation"]
        if term is None:
            unknown_quotes.add(s["permno"])
            assert out["state"] == "nonmerger_quote_case_unresolved" and not out["claims"]
            continue
        assert out["legal_completion_date"] == term["legal_completion_date"]
        assert out["old_common_share_units"] == "1"
        assert out["fractional_share_delivery_or_cash_in_lieu_verified"] is False
        if term["consideration_type"] == "election_and_proration":
            allocation = term.get("nonelection_allocation_observation")
            if allocation is None:
                unknown_elections.add(s["permno"])
                assert out["state"] == "non_election_allocation_unresolved" and not out["claims"]
                continue
            values = [allocation["cash_per_old_common_share"],
                      allocation["successor_shares_per_old_common_share"]]
            security = allocation["successor_legal_security"]
            url = allocation["source_url"]
            assert out["source_precision_note"] == allocation["reported_precision"]
        else:
            values = [term["cash_per_common_share"], term["successor_shares_per_common_share"]]
            security = term["successor_legal_security"]
            url = term["source_url"]
        expected = []
        for raw, kind, identifier in zip(values,
                ["cash_receivable", "successor_share_entitlement"], ["USD", security]):
            if raw is not None and Fraction(raw) > 0:
                expected.append((kind, identifier, Fraction(raw), url))
        if s["permno"] in rights:
            r = rights[s["permno"]]
            for item in r["rights"]:
                expected.append(("contingent_right", item["identifier"],
                                 Fraction(item["units_per_old_common_share"]), r["source_url"]))
        actual = [(c["kind"], c["identifier"], Fraction(c["units"]), c["source_url"])
                  for c in out["claims"]]
        assert actual == expected, s["permno"]
        assert out["state"] == "legal_claims_only_availability_unverified"
        for c in out["claims"]:
            assert c["valuation"] is None
            assert c["immediately_spendable"] is False
            assert c["payment_or_delivery_verified"] is False
        components_checked += len(actual)
    assert unknown_elections == {38973, 86756}
    assert unknown_quotes == {12583, 76661, 76744, 76841, 80560, 88545, 89960}
    assert components_checked == 109
    states = dict(Counter(r["state"] for r in records))
    counts = dict(Counter(c["kind"] for r in records for c in r["claims"]))
    assert states == manifest["states"] and counts == manifest["component_counts"]
    assert counts == {"cash_receivable": 87, "successor_share_entitlement": 21,
                      "contingent_right": 1}
    assert manifest["returns_or_NAV_computed"] is False
    result = {
        "at_utc": datetime.now(timezone.utc).isoformat(), "passed": True,
        "source_case_rows_checked": 101, "exact_fraction_component_rows_checked": components_checked,
        "cash_payment_or_asset_delivery_verified": False,
        "source_interpretation_or_broker_election_behavior_certified": False,
        "scope": "Independent source-field and rational-quantity reconstruction only; no production import, price, return, valuation, fill or account score.",
        "hashes": {str(p.relative_to(ROOT)): sha(p) for p in [source_path, right_path,
                    output_path, manifest_path, Path(__file__).resolve()]},
    }
    with (OUT / "independent_source_field_audit.json").open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "hashes"}))


if __name__ == "__main__":
    main()
