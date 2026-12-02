"""Replay every received-stock source key with Python CSV rather than DuckDB CSV."""
import csv
from collections import Counter
from datetime import date, datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "output/filing_customer_reaction_v1"
REC = BASE / "corporate_source_recovery_v1"
OUT = REC / "received_asset_inputs_v1"
DATA = ROOT / "data/acquired/wrds_customer_first_close_20261126"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def parsed_day(text):
    try:
        return date.fromisoformat(text[:10])
    except (ValueError, TypeError):
        return None


def number(text, cast):
    try:
        return cast(text)
    except (ValueError, TypeError):
        return None


def main():
    manifest = json.loads((OUT / "manifest.json").read_text())
    for name, h in manifest["hashes"].items():
        p = (ROOT / name).resolve()
        assert p.is_relative_to(ROOT) and sha(p) == h, name
    acquisition = json.loads((DATA / "acquisition.json").read_text())
    source = DATA / "daily_ciz.csv.gz"
    assert sha(source) == acquisition["sha256"]
    with gzip.open(REC / "all_source_cases.jsonl.gz", "rt") as f:
        cases = {r["permno"]: r for r in map(json.loads, f)}
    with (BASE / "calendar.csv").open() as f:
        cal = {date.fromisoformat(r["date"]): int(r["session_index"]) for r in csv.DictReader(f)}
    days = {i: d for d, i in cal.items()}
    requests = json.loads((OUT / "successor_candidate_requests.json").read_text())
    assert len(requests) == 23
    needed = set()
    for r in requests:
        first = cal[date.fromisoformat(r["legal_completion_date"]) ] - 2
        last = max(t["exit_index"] for t in cases[r["old_permno"]]["affected_planned_trades"])
        for candidate in r["candidates"]:
            for i in range(first, last + 1):
                needed.add((int(candidate["permno"]), days[i]))
        assert not r["approved_identity_override"] and not r["selected_using_future_prices"]
    with (OUT / "required_successor_stock_days.csv").open() as f:
        recorded = {(int(r["permno"]), date.fromisoformat(r["date"])) for r in csv.DictReader(f)}
    assert needed == recorded and len(needed) == 132
    raw, effective = [], []
    selected_permnos = {str(n) for n, _ in needed}
    fields = ["PERMNO", "DlyCalDt", "SecInfoStartDt", "SecInfoEndDt", "PERMCO", "CUSIP",
              "DlyPrc", "DlyPrcFlg", "TradingStatusFlg", "ConditionalType", "DlyPrevPrc",
              "DlyPrevPrcFlg", "DlyPrevDt", "DlyRet", "DlyRetMissFlg", "DlyRetDurFlg", "DlyDelFlg"]
    total = 0
    with gzip.open(source, "rt", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        column = {name: header.index(name) for name in fields}
        for line in reader:
            total += 1
            if line[column["PERMNO"]] not in selected_permnos:
                continue
            value = {name: line[column[name]] or None for name in fields}
            key = (int(value["PERMNO"]), parsed_day(value["DlyCalDt"]))
            if key not in needed:
                continue
            start, end = parsed_day(value["SecInfoStartDt"]), parsed_day(value["SecInfoEndDt"])
            core = (*key, number(value["PERMCO"], int), value["CUSIP"],
                    number(value["DlyPrc"], float), value["DlyPrcFlg"],
                    value["TradingStatusFlg"], value["ConditionalType"],
                    number(value["DlyPrevPrc"], float), value["DlyPrevPrcFlg"],
                    parsed_day(value["DlyPrevDt"]), number(value["DlyRet"], float),
                    value["DlyRetMissFlg"], value["DlyRetDurFlg"], value["DlyDelFlg"])
            raw.append((*key, start, end, *core[2:]))
            if start is not None and end is not None and start <= key[1] <= end:
                effective.append(core)
    assert total == acquisition["verified_source_rows"] == 40564664
    distinct = set(effective)
    variants = Counter(row[:2] for row in distinct)
    expected = Counter((*row, variants[row[:2]]) for row in distinct)
    with duckdb.connect(str(OUT / "daily_inputs.duckdb"), read_only=True) as db:
        actual_raw = Counter(db.execute("SELECT * FROM raw_selected").fetchall())
        actual = Counter(db.execute("SELECT * FROM daily").fetchall())
    assert Counter(raw) == actual_raw
    assert expected == actual
    assert {row[:2] for row in distinct} == needed
    result = dict(at_utc=datetime.now(timezone.utc).isoformat(), passed=True,
        original_csv_rows_scanned=total, fixed_stock_day_keys_verified=len(needed),
        raw_selected_rows_verified=len(raw), effective_used_field_rows_verified=len(distinct),
        separate_csv_parser_used=True, successor_legal_identity_approved=False,
        account_override_approved=False, financial_payoffs_computed=False,
        scope="Independent calendar/key reconstruction and Python CSV full-gzip exact multiset replay. Candidate legal issuer/class, receipt, delivery and execution are not certified.",
        hashes={str(p.relative_to(ROOT)): sha(p) for p in [Path(__file__).resolve(), source,
                    OUT / "manifest.json", OUT / "daily_inputs.duckdb",
                    OUT / "successor_candidate_requests.json", OUT / "required_successor_stock_days.csv"]})
    with (OUT / "independent_daily_source_audit.json").open("x") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
