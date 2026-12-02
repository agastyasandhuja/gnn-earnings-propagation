"""Discover received-stock candidates and compact fixed source windows, no payoff."""
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re

import duckdb
from filing_reaction_entitlements import reviewed_inventory

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "output/filing_customer_reaction_v1"
REC = BASE / "corporate_source_recovery_v1"
CONTROL = ROOT / "data/acquired/filing_customer_reaction_20261127"
OUT = REC / "received_asset_inputs_v1"
IDENTITY = ROOT / "output/wrds_sec_identity_preflight/historical_cik_intervals.csv.gz"
DATA = ROOT / "data/acquired/wrds_customer_first_close_20261126"
PATTERNS = {
    11: r"^SIRIUS XM HOLDINGS INC$", 12: r"^FIDELITY NATIONAL INFO SVCS$",
    17: r"^SALESFORCE", 19: r"^ACUREN CORP$", 25: r"^SALESFORCE",
    28: r"^TWILIO INC$", 32: r"^SALESFORCE", 36: r"^COSTAR GROUP INC$",
    43: r"^PEPSICO INC$", 44: r"^ACTAVIS PLC$", 46: r"^OCCIDENTAL PETROLEUM CORP$",
    49: r"^ALCOA INC$", 56: r"^ROVI CORP$", 58: r"^XEROX CORP$",
    59: r"^WESTERN DIGITAL CORP$", 68: r"^ALLEGHENY TECHNOLOGIES INC$",
    69: r"^BROADCOM LTD$", 70: r"^CENTURYLINK INC$", 74: r"^PEPSICO INC$",
    82: r"^PVH CORP$", 89: r"^GLOBAL PAYMENTS INC$", 91: r"^ENBRIDGE INC$",
    92: r"^EQUINIX INC$",
}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    freeze_path = CONTROL / "received_asset_inputs_pre_extraction_freeze.json"
    freeze = json.loads(freeze_path.read_text())
    for name, expected in freeze["hashes"].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or sha(path) != expected:
            raise ValueError("changed received-asset input: " + name)
    acquisition = json.loads((DATA / "acquisition.json").read_text())
    source = DATA / "daily_ciz.csv.gz"
    if sha(source) != acquisition["sha256"]:
        raise ValueError("raw WRDS gzip changed")
    index = json.loads((REC / "term_review_status_batch05.json").read_text())
    claims = reviewed_inventory(index, json.loads((REC / "contingent_right_terms_observations.json").read_text())["rows"])
    with gzip.open(REC / "all_source_cases.jsonl.gz", "rt") as f:
        cases = {r["permno"]: r for r in map(json.loads, f)}
    with (BASE / "calendar.csv").open() as f:
        calendar = list(csv.DictReader(f))
    sessions = {r["date"]: int(r["session_index"]) for r in calendar}
    dates = {int(r["session_index"]): r["date"] for r in calendar}
    requests = {}
    for row in claims:
        share_claims = [c for c in row["claims"] if c["kind"] == "successor_share_entitlement"]
        if not share_claims:
            continue
        i = row["case_index"]
        if i not in PATTERNS or len(share_claims) != 1:
            raise ValueError("unreviewed successor candidate discovery rule")
        first = sessions[row["legal_completion_date"]] - 2
        last = max(t["exit_index"] for t in cases[row["permno"]]["affected_planned_trades"])
        requests[i] = dict(case_index=i, old_permno=row["permno"],
            legal_completion_date=row["legal_completion_date"],
            successor_legal_name=share_claims[0]["identifier"],
            first_source_date=dates[first], last_original_exit=dates[last],
            first_index=first, last_index=last, candidates=[],
            approved_identity_override=False, selected_using_future_prices=False)
    with gzip.open(IDENTITY, "rt", newline="") as f:
        for row in csv.DictReader(f):
            if row["link_type"] not in ("LC", "LU") or row["primary_flag"] not in ("P", "C"):
                continue
            for i, request in requests.items():
                if row["start_date"] > request["last_original_exit"] or row["end_date"] < request["legal_completion_date"]:
                    continue
                name_match = re.search(PATTERNS[i], row["historical_name"], re.I)
                quarantined_old_acquirer = i == 69 and row["permno"] == "93002"
                if name_match or quarantined_old_acquirer:
                    request["candidates"].append(dict(**row,
                        discovery_status="legal_issuer_change_quarantined_old_acquirer" if quarantined_old_acquirer else "dated_historical_name_candidate_only"))
    needed = set()
    for request in requests.values():
        for candidate in request["candidates"]:
            for i in range(request["first_index"], request["last_index"] + 1):
                needed.add((int(candidate["permno"]), dates[i]))
    if len(claims) != 101 or len(requests) != 23:
        raise ValueError("fixed case/received-stock population changed")
    OUT.mkdir(exist_ok=False)
    (OUT / "per_old_share_claims.json").write_text(json.dumps(claims, indent=2) + "\n")
    (OUT / "successor_candidate_requests.json").write_text(json.dumps(list(requests.values()), indent=2) + "\n")
    with (OUT / "required_successor_stock_days.csv").open("x", newline="") as f:
        writer = csv.writer(f); writer.writerow(["permno", "date"]); writer.writerows(sorted(needed))
    print(json.dumps(dict(stage="received_stock_keys_fixed", cases=len(requests), required_stock_days=len(needed))), flush=True)
    database = OUT / "daily_inputs.duckdb"
    with duckdb.connect(str(database)) as db:
        db.execute("SET memory_limit='1GB'"); db.execute("SET threads=2")
        db.execute("CREATE TABLE needed AS SELECT * FROM read_csv(?, header=true, columns={permno:'BIGINT',date:'DATE'})", [str(OUT / "required_successor_stock_days.csv")])
        db.execute("""CREATE TABLE raw_selected AS SELECT n.permno,n.date,
            try_cast(r.SecInfoStartDt AS DATE) AS info_start,try_cast(r.SecInfoEndDt AS DATE) AS info_end,
            try_cast(r.PERMCO AS BIGINT) AS permco,r.CUSIP AS cusip,
            try_cast(r.DlyPrc AS DOUBLE) AS price,r.DlyPrcFlg AS priceflag,
            r.TradingStatusFlg AS trading_status,r.ConditionalType AS conditional_type,
            try_cast(r.DlyPrevPrc AS DOUBLE) AS previous_price,r.DlyPrevPrcFlg AS previous_priceflag,
            try_cast(r.DlyPrevDt AS DATE) AS previous_date,try_cast(r.DlyRet AS DOUBLE) AS ret,
            r.DlyRetMissFlg AS missing_flag,r.DlyRetDurFlg AS duration_flag,r.DlyDelFlg AS delisting_flag
            FROM read_csv(?,header=true,all_varchar=true,strict_mode=true,compression='gzip') r
            JOIN needed n ON try_cast(r.PERMNO AS BIGINT)=n.permno AND try_cast(r.DlyCalDt AS DATE)=n.date""", [str(source)])
        db.execute("""CREATE TABLE daily AS SELECT *, count(*) OVER(PARTITION BY permno,date) AS variants FROM (
            SELECT DISTINCT permno,date,permco,cusip,price,priceflag,trading_status,conditional_type,
                previous_price,previous_priceflag,previous_date,ret,missing_flag,duration_flag,delisting_flag
            FROM raw_selected WHERE info_start<=date AND date<=info_end)""")
        counts = dict(raw_rows=db.execute("SELECT count(*) FROM raw_selected").fetchone()[0],
            effective_rows=db.execute("SELECT count(*) FROM daily").fetchone()[0],
            missing_keys=db.execute("SELECT count(*) FROM needed n WHERE NOT EXISTS (SELECT 1 FROM daily d WHERE d.permno=n.permno AND d.date=n.date)").fetchone()[0],
            ambiguous_keys=db.execute("SELECT count(*) FROM (SELECT permno,date FROM daily WHERE variants>1 GROUP BY 1,2)").fetchone()[0])
        db.execute("CHECKPOINT")
    paths = [freeze_path, database, Path(__file__), OUT / "per_old_share_claims.json",
             OUT / "successor_candidate_requests.json", OUT / "required_successor_stock_days.csv"]
    result = dict(at_utc=datetime.now(timezone.utc).isoformat(), stage="received_asset_source_inputs",
        received_stock_cases=23, required_stock_days=len(needed), **counts,
        raw_source_sha256=acquisition["sha256"], prices_used_to_select_candidates=False,
        approved_identity_overrides=0, financial_payoffs_computed=False, independent_daily_source_replay_passed=False,
        hashes={str(p.relative_to(ROOT)): sha(p) for p in paths})
    (OUT / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
