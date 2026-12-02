"""Build a source-claims ledger in a new directory; never score an account."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from filing_reaction_entitlements import reviewed_inventory

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "output/filing_customer_reaction_v1/corporate_source_recovery_v1"
CONTROL = ROOT / "data/acquired/filing_customer_reaction_20261127"


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def local_path(name):
    path = (ROOT / name).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("source path outside project")
    return path


def read_json(path):
    if path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("source JSON exceeds ledger size limit")
    return json.loads(path.read_text())


def main():
    freeze_path = CONTROL / "entitlement_ledger_pre_implementation_freeze.json"
    freeze = read_json(freeze_path)
    for name, expected in freeze["input_hashes"].items():
        if sha(local_path(name)) != expected:
            raise ValueError(f"frozen source mismatch: {name}")
    index_path = REC / "term_review_status_batch04.json"
    rights_path = REC / "contingent_right_terms_observations.json"
    index = read_json(index_path)
    for name, expected in index["source_hashes"].items():
        if sha(local_path(name)) != expected:
            raise ValueError(f"reviewed source chain mismatch: {name}")
    rows = reviewed_inventory(index, read_json(rights_path)["rows"])
    if len(rows) != 101:
        raise ValueError("fixed source inventory no longer contains all101 cases")
    spendable = sum(c["immediately_spendable"] for r in rows for c in r["claims"])
    approved = sum(r["approved_for_account_override"] for r in rows)
    if spendable or approved:
        raise ValueError("a source-only ledger must not approve spending or account overrides")
    out = REC / "entitlement_ledger_v1"
    out.mkdir(exist_ok=False)  # Preserve previous runs, including partial failures.
    payload = out / "per_old_share_claims.json"
    with payload.open("x") as f:
        json.dump(rows, f, indent=2, allow_nan=False)
        f.write("\n")
    manifest = {
        "at_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "proportional_legal_claims_only",
        "cases_retained": len(rows),
        "states": dict(Counter(r["state"] for r in rows)),
        "component_counts": dict(Counter(c["kind"] for r in rows for c in r["claims"])),
        "immediately_spendable_claims": spendable,
        "approved_account_overrides": approved,
        "returns_or_NAV_computed": False,
        "source_precision_and_fractional_delivery_unresolved": True,
        "hashes": {str(p.relative_to(ROOT)): sha(p) for p in [
            freeze_path, index_path, rights_path, payload,
            ROOT / "src/filing_reaction_entitlements.py",
            ROOT / "src/build_filing_reaction_entitlements.py",
        ]},
    }
    with (out / "manifest.json").open("x") as f:
        json.dump(manifest, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({k: v for k, v in manifest.items() if k != "hashes"}))


if __name__ == "__main__":
    main()
