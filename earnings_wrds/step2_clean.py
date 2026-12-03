"""edges_v1.csv -> pair-level graphs:
data/graph_supply.csv (supplier -> customer), graph_competitor.csv, graph_manufac.csv (undirected)."""
import pandas as pd
import config as C
from common import data, edges, supply_links

e = edges()

print(f"Sanity check, {C.SANITY_PAIR[0]}-{C.SANITY_PAIR[1]} rows ({C.SANITY_PAIR[0]} should be the supplier):")
pair = e[e.source.isin(C.SANITY_PAIR) & e.target.isin(C.SANITY_PAIR)]
print(pair[["rel_type", "source", "target", "start_", "end_", "revenue_percent"]].to_string(index=False))

sc = supply_links(e).groupby(["sup", "cus"]).agg(
    first_start=("start_", "min"), last_end=("end_", "max"),
    max_rev_pct=("revenue_percent", "max"),
    seen_as=("rel_type", lambda s: ",".join(sorted(set(s)))),
).reset_index().rename(columns={"sup": "supplier", "cus": "customer"})
sc.to_csv(data("graph_supply.csv"), index=False)


def undirected(df):
    df = df.copy()
    df["a"] = [min(s, t) for s, t in zip(df.source, df.target)]
    df["b"] = [max(s, t) for s, t in zip(df.source, df.target)]
    return df.groupby(["a", "b"]).agg(first_start=("start_", "min"), last_end=("end_", "max")).reset_index()


comp = undirected(e[e.rel_type == "COMPETITOR"])
manu = undirected(e[e.rel_type == "PARTNER-MANUFAC"])
comp.to_csv(data("graph_competitor.csv"), index=False)
manu.to_csv(data("graph_manufac.csv"), index=False)

print(f"\nSupplier-customer links: {len(sc)}")
print("  confirmed from both sides:", (sc.seen_as == "CUSTOMER,SUPPLIER").sum())
print("  with revenue_percent:", sc.max_rev_pct.notna().sum())
print(f"  active during {C.TEST_START[:4]}-2025:",
      ((sc.last_end >= C.TEST_START) & (sc.first_start <= "2025-12-31")).sum())
print(f"Competitor pairs: {len(comp)}")
print(f"Manufacturing pairs: {len(manu)}")

deg = pd.concat([sc.supplier, sc.customer]).value_counts().reindex(C.TICKERS, fill_value=0)
print("\nSupply links per firm:\n", deg.sort_values().to_string())

print("\nAll supplier -> customer links:")
print(sc.sort_values(["supplier", "customer"]).to_string(index=False))
