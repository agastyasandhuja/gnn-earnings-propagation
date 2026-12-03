"""Quarterly graph snapshots -> data/snapshots.csv

For each quarter start (YYYY-01-01, -04-01, -07-01, -10-01) keep only Revere links whose
row was active on that date (start_ <= date <= end_), so a model trained on quarter Q only
sees relationships recorded by the start of Q.

Columns: quarter (e.g. 2019Q3), asof (quarter start date), src, dst, edge_type, revenue_percent
  edge_type "supplies":    src supplies dst (from CUSTOMER and SUPPLIER rows)
  edge_type "competitor":  undirected, written once with src < dst
  edge_type "manufac":     PARTNER-MANUFAC, undirected, src < dst
revenue_percent = share of the supplier's revenue from the customer, if disclosed on an active row.
"""
import pandas as pd
import config as C
from common import data, edges, supply_links


def quarter_starts(first="2016", last="2026"):
    return [f"{y}-{m}-01" for y in range(int(first), int(last) + 1) for m in ("01", "04", "07", "10")]


def qlabel(d):
    return f"{d[:4]}Q{(int(d[5:7]) - 1) // 3 + 1}"


e = edges()
sup = supply_links(e).rename(columns={"sup": "src", "cus": "dst"}).assign(edge_type="supplies")
und = []
for rel, name in [("COMPETITOR", "competitor"), ("PARTNER-MANUFAC", "manufac")]:
    x = e[e.rel_type == rel]
    und.append(pd.DataFrame({
        "src": [min(s, t) for s, t in zip(x.source, x.target)],
        "dst": [max(s, t) for s, t in zip(x.source, x.target)],
        "start_": x.start_.values, "end_": x.end_.values,
        "revenue_percent": float("nan"), "edge_type": name}))
rows = pd.concat([sup[["src", "dst", "start_", "end_", "revenue_percent", "edge_type"]], *und])

snaps = []
for q in quarter_starts():
    act = rows[(rows.start_ <= q) & (rows.end_ >= q)]
    s = act.groupby(["edge_type", "src", "dst"], as_index=False).revenue_percent.max()
    snaps.append(s.assign(quarter=qlabel(q), asof=q))
snap = pd.concat(snaps)[["quarter", "asof", "src", "dst", "edge_type", "revenue_percent"]]
snap.to_csv(data("snapshots.csv"), index=False)

print("Edges per snapshot (every 4th quarter):")
cnt = snap.pivot_table(index="quarter", columns="edge_type", values="src", aggfunc="count").fillna(0).astype(int)
print(cnt.iloc[::4].to_string())
print(f"\nFirms with at least one supply edge, 2025Q1: "
      f"{len(set(snap[(snap.quarter == '2025Q1') & (snap.edge_type == 'supplies')][['src', 'dst']].values.ravel()))}"
      f" of {len(C.TICKERS)}")
sup_, cus_ = C.SANITY_PAIR
q_ = snap[(snap.src == sup_) & (snap.dst == cus_) & (snap.edge_type == "supplies")].quarter
print(f"\nSanity check, {sup_} -> {cus_} 'supplies' edge present in:",
      f"{q_.iloc[0]}, {q_.iloc[-1]} (first, last)" if len(q_) else "NOT FOUND")
