"""Fixed complete-case source convention comparison, not portfolio scoring."""
from datetime import datetime, timezone
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "output/filing_customer_reaction_v1/corporate_source_recovery_v1"
INPUT = REC / "received_asset_inputs_v1"
CONTROL = ROOT / "data/acquired/filing_customer_reaction_20261127"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def finite(value):
    if value is None or isinstance(value, (dict, bool)):
        return None
    try:
        d = Decimal(str(value))
        return d if d.is_finite() else None
    except Exception:
        return None


def main():
    freeze_path = CONTROL / "corporate_unit_reconciliation_pre_value_freeze.json"
    freeze = json.loads(freeze_path.read_text())
    for name, h in freeze["hashes"].items():
        p = (ROOT / name).resolve()
        if not p.is_relative_to(ROOT) or sha(p) != h:
            raise ValueError("changed unit reconciliation input: " + name)
    audit = json.loads((INPUT / "independent_daily_source_audit.json").read_text())
    if not audit["passed"]:
        raise ValueError("received-stock source replay required")
    with gzip.open(REC / "all_source_cases.jsonl.gz", "rt") as f:
        cases = {r["permno"]: r for r in map(json.loads, f)}
    claims = json.loads((INPUT / "per_old_share_claims.json").read_text())
    requests = {r["case_index"]: r for r in json.loads((INPUT / "successor_candidate_requests.json").read_text())}
    index = {r["case_index"]: r for r in json.loads((REC / "term_review_status_batch05.json").read_text())["rows"]}
    with duckdb.connect(str(INPUT / "daily_inputs.duckdb"), read_only=True) as db:
        cursor = db.execute("SELECT permno,date,cusip,price,priceflag,variants FROM daily")
        prices = {(r[0], str(r[1])): dict(cusip=r[2], price=r[3], priceflag=r[4], variants=r[5]) for r in cursor.fetchall()}
    output = []
    for item in claims:
        i, stock = item["case_index"], item["permno"]
        case = cases[stock]
        original = case["source_observation"]
        terminal = original.get("delisting_flag") == "Y"
        previous, ret = finite(original.get("previous_price")), finite(original.get("ret"))
        implied = previous * (1 + ret) if terminal and previous is not None and previous > 0 and ret is not None and ret >= -1 else None
        cash = sum((Decimal(c["units"]) for c in item["claims"] if c["kind"] == "cash_receivable"), Decimal(0))
        shares = [c for c in item["claims"] if c["kind"] == "successor_share_entitlement"]
        rights = [c for c in item["claims"] if c["kind"] == "contingent_right"]
        references = []
        if item["state"] == "legal_claims_only_availability_unverified":
            dates = [("legal_completion_close", item["legal_completion_date"]), ("source_gap_close", case["date"])]
            for label, day in dates:
                if not shares:
                    references.append(dict(clock=label, date=day, cash_component=str(cash), share_component=None,
                        candidate_permno=None, cash_plus_stock_reference=str(cash),
                        vendor_unit_minus_reference=str(implied - cash) if implied is not None else None))
                else:
                    if len(shares) != 1:
                        raise ValueError("unexpected multiple successor classes")
                    for candidate in sorted({int(c["permno"]) for c in requests[i]["candidates"]}):
                        observation = prices.get((candidate, day))
                        price = finite(observation["price"]) if observation else None
                        usable = observation and observation["priceflag"] == "TR" and observation["variants"] == 1 and price is not None and price > 0
                        component = Decimal(shares[0]["units"]) * price if usable else None
                        total = cash + component if component is not None else None
                        references.append(dict(clock=label, date=day, cash_component=str(cash),
                            candidate_permno=candidate, candidate_cusip=observation["cusip"] if observation else None,
                            share_component=str(component) if component is not None else None,
                            cash_plus_stock_reference=str(total) if total is not None else None,
                            vendor_unit_minus_reference=str(implied - total) if implied is not None and total is not None else None))
        row = dict(case_index=i, old_permno=stock, original_gap_date=case["date"],
            state=item["state"], original_vendor_terminal_flag=original.get("delisting_flag"),
            vendor_previous_date=original.get("previous_date"), vendor_previous_price=original.get("previous_price"),
            vendor_return=original.get("ret"), vendor_terminal_implied_unit=str(implied) if implied is not None else None,
            source_precision_note=item.get("source_precision_note"), references=references,
            unpriced_contingent_rights=rights,
            separately_described_dividend_requires_reconciliation=i == 2,
            complete_contractual_value_verified=False, candidate_mapping_approved=False,
            cash_or_delivery_verified=False, account_override_approved=False)
        if index[i]["term_observation"] is None:
            row["source_note"] = "Nonmerger quote case: no corporate consideration inferred."
        output.append(row)
    if len(output) != 101:
        raise ValueError("case loss in source reconciliation")
    out = REC / "corporate_unit_reconciliation_v1"
    out.mkdir(exist_ok=False)
    (out / "all_case_unit_references.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    result = dict(at_utc=datetime.now(timezone.utc).isoformat(), cases_retained=101,
        merger_cases_with_contractual_components=sum(bool(r["references"]) for r in output),
        terminal_vendor_unit_values=sum(r["vendor_terminal_implied_unit"] is not None for r in output),
        source_unit_values_computed=True, portfolio_returns_or_NAV_computed=False,
        approved_account_overrides=0,
        hashes={str(p.relative_to(ROOT)): sha(p) for p in [Path(__file__).resolve(), freeze_path, out / "all_case_unit_references.json"]})
    (out / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
