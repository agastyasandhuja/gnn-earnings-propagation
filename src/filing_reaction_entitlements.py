"""Source-backed proportional claims; deliberately not a cash/NAV account engine."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext
import re
from typing import Any, Mapping


_NUMBER = re.compile(r"(?:0|[1-9][0-9]{0,17})(?:\.[0-9]{1,18})?\Z")
_KINDS = {
    "cash", "stock", "mixed", "mixed_default", "mixed_non_tendered",
    "cash_and_contingent_right", "election_and_proration",
}


def quantity(value: Any) -> Decimal:
    """Allow bounded decimal strings, never floats or executable serialization."""
    if not isinstance(value, str) or not _NUMBER.fullmatch(value):
        raise ValueError("quantity must be a bounded nonnegative decimal string")
    return Decimal(value)


def positive_id(value: Any) -> int:
    if type(value) is not int or value <= 0:
        raise ValueError("security identifier must be a positive integer")
    return value


def label(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 2000:
        raise ValueError("missing or oversized source/security label")
    return value


@dataclass(frozen=True)
class Claim:
    kind: str
    identifier: str
    units_per_old_share: Decimal
    source_url: str

    def for_shares(self, old_shares: str) -> dict[str, Any]:
        with localcontext() as ctx:
            ctx.prec = 100  # Each operand has at most 36 decimal digits.
            units = quantity(old_shares) * self.units_per_old_share
        return {
            "kind": self.kind, "identifier": self.identifier,
            "units": format(units, "f"), "valuation": None,
            "payment_or_delivery_verified": False,
            "immediately_spendable": False, "source_url": self.source_url,
        }


@dataclass(frozen=True)
class Conversion:
    permno: int
    legal_date: str
    state: str
    components: tuple[Claim, ...]
    source_precision_note: str | None = None

    def for_shares(self, old_shares: str) -> dict[str, Any]:
        quantity(old_shares)  # Validate even when the source outcome is unresolved.
        return {
            "permno": self.permno, "legal_completion_date": self.legal_date,
            "state": self.state, "old_common_share_units": old_shares,
            "claims": [c.for_shares(old_shares) for c in self.components],
            "source_precision_note": self.source_precision_note,
            "fractional_share_delivery_or_cash_in_lieu_verified": False,
            "approved_for_account_override": False,
        }


def conversion(
    term: Mapping[str, Any], contingent: Mapping[str, Any] | None = None,
) -> Conversion:
    """Construct ordinary public, non-tendering, non-electing holder entitlements.

    This does not retire an old account position, apply a vendor delisting return,
    settle a cash claim, price a right or map a successor to a trading security.
    """
    permno = positive_id(term.get("permno"))
    legal_date = term.get("legal_completion_date")
    if not isinstance(legal_date, str) or date.fromisoformat(legal_date).isoformat() != legal_date:
        raise ValueError("a reviewed ISO legal completion date is required")
    if term.get("primary_common_share_terms_reviewed") is not True:
        raise ValueError("common-share clauses have not been reviewed")
    kind = term.get("consideration_type")
    if kind not in _KINDS:
        raise ValueError("unsupported consideration type")
    source = label(term.get("source_url"))
    cash = term.get("cash_per_common_share")
    ratio = term.get("successor_shares_per_common_share")
    successor = term.get("successor_legal_security")
    precision = None
    if kind == "election_and_proration":
        outcome = term.get("nonelection_allocation_observation")
        if outcome is None:
            return Conversion(permno, legal_date, "non_election_allocation_unresolved", ())
        if (outcome.get("primary_nonelection_allocation_reviewed") is not True
                or outcome.get("permno") != permno):
            raise ValueError("unreviewed or mismatched non-election allocation")
        source = label(outcome.get("source_url"))
        cash = outcome.get("cash_per_old_common_share")
        ratio = outcome.get("successor_shares_per_old_common_share")
        successor = outcome.get("successor_legal_security")
        precision = label(outcome.get("reported_precision"))
        if cash is None or ratio is None:
            raise ValueError("non-election outcome must state both cash and share quantities")

    if cash is None and kind != "stock":
        raise ValueError("cash component missing from a non-stock-only outcome")
    if kind in {"cash", "cash_and_contingent_right"} and (
            successor is not None or (ratio is not None and quantity(ratio) != 0)):
        raise ValueError("cash-only outcome has contradictory successor terms")
    if kind == "stock" and cash is not None and quantity(cash) != 0:
        raise ValueError("stock-only outcome has contradictory cash terms")
    if kind in {"stock", "mixed", "mixed_default", "mixed_non_tendered"} and ratio is None:
        raise ValueError("successor ratio missing")
    components = []
    if cash is not None:
        amount = quantity(cash)
        if amount > 0:
            components.append(Claim("cash_receivable", "USD", amount, source))
    if ratio is not None:
        amount = quantity(ratio)
        if kind in {"stock", "mixed", "mixed_default", "mixed_non_tendered"} and amount <= 0:
            raise ValueError("stock-bearing outcome requires positive successor units")
        if amount > 0:
            components.append(Claim("successor_share_entitlement", label(successor), amount, source))
        elif successor is not None:
            raise ValueError("zero share outcome must not assert a successor security")
    if kind == "cash_and_contingent_right":
        if contingent is None:
            return Conversion(permno, legal_date, "contingent_right_terms_unresolved", ())
        if contingent.get("permno") != permno:
            raise ValueError("contingent-right issuer mismatch")
        rights = contingent.get("rights")
        if not isinstance(rights, list) or not 1 <= len(rights) <= 20:
            raise ValueError("invalid contingent-right components")
        right_ids = set()
        for right in rights:
            identifier = label(right.get("identifier"))
            if identifier in right_ids:
                raise ValueError("duplicate contingent-right component")
            right_ids.add(identifier)
            units = quantity(right.get("units_per_old_common_share"))
            if units <= 0:
                raise ValueError("contingent-right quantity must be positive")
            components.append(Claim("contingent_right", identifier,
                                    units, label(contingent.get("source_url"))))
    elif contingent is not None:
        raise ValueError("unexpected contingent-right component")
    if not components:
        raise ValueError("empty consideration is not an approved zero payoff")
    return Conversion(permno, legal_date, "legal_claims_only_availability_unverified",
                      tuple(components), precision)


def reviewed_inventory(
    index: Mapping[str, Any], contingent_rows: list[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Keep every case, including unresolved ordinary quote and election states."""
    rows = index.get("rows")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 5000:
        raise ValueError("invalid case inventory")
    rights = {}
    for row in contingent_rows:
        permno = positive_id(row.get("permno"))
        if permno in rights:
            raise ValueError("duplicate contingent-right issuer")
        rights[permno] = row
    seen_ids, seen_cases, output = set(), set(), []
    for row in rows:
        permno = positive_id(row.get("permno"))
        case = row.get("case_index")
        if type(case) is not int or case < 0 or case in seen_cases or permno in seen_ids:
            raise ValueError("invalid or duplicated case/security identifier")
        seen_cases.add(case)
        seen_ids.add(permno)
        term = row.get("term_observation")
        if term is None:
            result = {"permno": permno, "state": "nonmerger_quote_case_unresolved",
                      "claims": [], "approved_for_account_override": False}
        else:
            if term.get("permno") != permno:
                raise ValueError("case/term issuer mismatch")
            # Unit basis for source reconciliation, not an actual funded position.
            result = conversion(term, rights.get(permno)).for_shares("1")
        output.append({"case_index": case, "gap_date": row.get("gap_date"), **result})
    if set(rights) - seen_ids:
        raise ValueError("contingent-right issuer absent from retained inventory")
    return output
