"""Revere links among the universe -> data/edges_v1.csv (one row per Revere relationship row).

Names are matched by the prefixes in config.FIRMS. Every matched name is written to
data/edge_names.csv and printed; review it, and put wrong ones in config.EXCLUDE_NAMES.
`python step2_edges.py --no-pull` re-applies the matching to data/raw/revere_raw.csv.
"""
import sys
import pandas as pd
import config as C
from common import connect, data, raw


def pull(db):
    pats = ",".join("'" + p.replace("'", "''") + "%%'" for ps in C.FIRMS.values() for p in ps)
    e = db.raw_sql(f"""
        select id, start_, end_, rel_type, source_name, target_name, revenue_percent
        from factset_revere_supply_chain.wrds_relationship
        where rel_type in ('CUSTOMER', 'SUPPLIER', 'PARTNER-MANUFAC', 'COMPETITOR')
          and source_name ilike any (array[{pats}])
          and target_name ilike any (array[{pats}])
    """)
    for c in ["start_", "end_"]:
        e[c] = e[c].astype(str)
    e.to_csv(raw("revere_raw.csv"), index=False)


def match(name):
    """All tickers whose prefix matches this name."""
    n = str(name).lower()
    return [t for t, ps in C.FIRMS.items() if any(n.startswith(p) for p in ps)]


def build():
    e = pd.read_csv(raw("revere_raw.csv"), dtype={"start_": str, "end_": str})
    names = pd.concat([e.source_name, e.target_name]).value_counts().rename_axis("name").reset_index(name="n_rows")
    names["tickers"] = names.name.map(match)
    names["ticker"] = names.tickers.map(lambda ts: ts[0] if len(ts) == 1 else None)
    names["excluded"] = names.name.str.lower().isin(C.EXCLUDE_NAMES)
    names["flag"] = ""
    names.loc[names.tickers.map(len) > 1, "flag"] = "matches several tickers"
    per_t = names[~names.excluded].groupby("ticker").name.transform("count")
    names.loc[per_t.reindex(names.index, fill_value=0) > 1, "flag"] = "ticker has several names, check each"
    names.drop(columns="tickers").sort_values(["ticker", "n_rows"], ascending=[True, False]) \
         .to_csv(data("edge_names.csv"), index=False)

    t = dict(zip(names.name, names.ticker.where(~names.excluded)))
    e["source"] = e.source_name.map(t)
    e["target"] = e.target_name.map(t)
    e = e.dropna(subset=["source", "target"])
    e = e[e.source != e.target]
    e.to_csv(data("edges_v1.csv"), index=False)

    print("NAME CHECK (each name should belong to its ticker; full list in data/edge_names.csv):")
    print(names.sort_values("ticker")[["ticker", "name", "n_rows", "excluded", "flag"]].to_string(index=False))
    unmatched = sorted(set(C.TICKERS) - set(e.source) - set(e.target))
    if unmatched:
        print("\nNo links found for:", unmatched, "(check the Revere name prefix)")
    print("\nRows by type:\n", e.rel_type.value_counts().to_string())
    print("\nUnique directed pairs by type:\n",
          e.groupby("rel_type")[["source", "target"]].apply(lambda g: len(g.drop_duplicates())).to_string())
    act = e[(e.end_ >= C.TEST_START) & (e.start_ <= "2025-12-31")]
    print(f"\nRows active during {C.TEST_START[:4]} to 2025:", len(act))


def main(db=None):
    if "--no-pull" not in sys.argv:
        pull(db or connect())
    build()


if __name__ == "__main__":
    main()
