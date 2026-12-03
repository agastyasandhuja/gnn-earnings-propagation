"""GNN v2 inputs (design in docs/gnn_v2_preregistration.md) -> data_nm/v2/

For every formation month t (same rows as data_nm/panel.csv), a file m<t>.npz with:
  X       node features (z-scored): r1, mom12_2, mom6_2, mom3_0, vol12, logcap, turnover, log_bm, bm_missing
  y       next-month return (raw), permno
  rel_<r>_src / _dst / _w   edge lists for r in learned, customer, supplier, competitor (dst receives from src)
  sic     3-digit SIC code (industry relation = mean over same code)
  agg     neighbor-average of every feature for each relation (for the linear benchmark)
Also data_nm/v2/index.csv (month, file, n).
"""
from pathlib import Path
import numpy as np, pandas as pd

import os
ROOT = Path(__file__).resolve().parent / "data_nm"
LIVE = os.environ.get("NM_LIVE") == "1"
SRC = ROOT.parent / "data_nm_live" if LIVE else ROOT   # panel and graphs
OUT = SRC / "v2"
OUT.mkdir(exist_ok=True)

msf = pd.read_csv(ROOT / "raw" / "msf.csv", dtype={"date": str, "cusip": str, "hdrcusip": str})
ext = pd.read_csv(ROOT / "raw" / "msf_extra.csv", dtype={"date": str})
msf = msf.merge(ext, on=["permno", "date"], how="left")
msf["m"] = msf.date.str[:7]
months = sorted(msf.m.unique()); mi = {m: i for i, m in enumerate(months)}
perms = np.sort(msf.permno.unique()); pi = {p: j for j, p in enumerate(perms)}
T, N = len(months), len(perms)
ti, pj = msf.m.map(mi).values, msf.permno.map(pi).values


def grid(col):
    g = np.full((T, N), np.nan); g[ti, pj] = msf[col].values.astype(float); return g


R, CAP, VOL, SHR = grid("ret"), grid("cap"), grid("vol"), grid("shrout")
L = np.log1p(np.nan_to_num(R)); O = (~np.isnan(R)).astype(int)
cL, cO = np.cumsum(L, 0), np.cumsum(O, 0)


def cum(t, a, b, minobs):
    """compound return over months t-a..t-b (a >= b)."""
    lo, hi = t - a - 1, t - b
    s = cL[hi] - (cL[lo] if lo >= 0 else 0); n = cO[hi] - (cO[lo] if lo >= 0 else 0)
    return np.where(n >= minobs, np.expm1(s), np.nan)


TURN = VOL / np.where(SHR > 0, SHR, np.nan)

# book equity, point in time: usable from the month after rdq (else 4 months after the quarter end)
bk = pd.read_csv(ROOT / "raw" / "book.csv", dtype={"datadate": str, "rdq": str})
bk = bk[bk.permno.isin(pi)]


def add_months(ym, k):
    y, m = int(ym[:4]), int(ym[5:7]) + k
    y += (m - 1) // 12; m = (m - 1) % 12 + 1
    return f"{y:04d}-{m:02d}"


bk["avail"] = [add_months(r[:7], 1) if isinstance(r, str) and r[:2] in ("19", "20") else add_months(d[:7], 4)
               for r, d in zip(bk.rdq, bk.datadate)]
bk = bk.sort_values(["permno", "avail", "datadate"]).drop_duplicates(["permno", "avail"], keep="last")
BOOK = np.full((T, N), np.nan)
for p, g in bk.groupby("permno"):
    j = pi[p]
    for a, v in zip(g.avail, g.ceqq):
        if a in mi:
            BOOK[mi[a], j] = v
        elif a < months[0]:
            BOOK[0, j] = v
BOOK = pd.DataFrame(BOOK).ffill(limit=15).values      # carry the latest quarter forward up to 15 months

# Revere links with types
c2p = pd.concat([msf[["cusip", "permno"]].rename(columns={"cusip": "c"}),
                 msf[["hdrcusip", "permno"]].rename(columns={"hdrcusip": "c"})]).dropna()
c2p = c2p.groupby("c").permno.agg(lambda s: s.value_counts().index[0])
rev = pd.read_csv(ROOT / "raw" / "revere.csv", dtype={"start_": str, "end_": str, "s8": str, "t8": str})
rev["a"], rev["b"] = rev.s8.map(c2p), rev.t8.map(c2p)
rev = rev.dropna(subset=["a", "b"]); rev = rev[rev.a != rev.b]
rev["ia"], rev["ib"] = rev.a.map(pi).astype(int), rev.b.map(pi).astype(int)
rev["sm"], rev["em"] = rev.start_.str[:7], rev.end_.str[:7]
rev["w"] = 1 + rev.revenue_percent.fillna(0) / 10
# supplier -> customer pairs: CUSTOMER row: source supplies target; SUPPLIER row: target supplies source
cu = rev[rev.rel_type == "CUSTOMER"]; su = rev[rev.rel_type == "SUPPLIER"]
SC = pd.concat([pd.DataFrame({"sup": cu.ia, "cus": cu.ib, "sm": cu.sm, "em": cu.em, "w": cu.w}),
                pd.DataFrame({"sup": su.ib, "cus": su.ia, "sm": su.sm, "em": su.em, "w": su.w})])
CO = rev[rev.rel_type == "COMPETITOR"][["ia", "ib", "sm", "em"]]

P = pd.read_csv(SRC / "panel.csv", dtype={"month": str})
G = np.load(SRC / "graphs.npz")
FEATS = ["r1", "mom12_2", "mom6_2", "mom3_0", "vol12", "logcap", "turnover", "log_bm", "bm_missing"]


def zw(x):
    x = np.asarray(x, float)
    ok = ~np.isnan(x)
    if ok.sum() < 10:
        return np.zeros_like(x)
    lo, hi = np.nanpercentile(x, [1, 99]); x = np.clip(x, lo, hi)
    s = np.nanstd(x)
    return np.nan_to_num((x - np.nanmean(x)) / (s if s > 0 else 1))


def mean_agg(src, dst, w, X, n):
    if len(src) == 0:
        return np.zeros((n, X.shape[1])), np.zeros(n)
    num = np.zeros((n, X.shape[1])); np.add.at(num, dst, X[src] * w[:, None])
    den = np.bincount(dst, weights=w, minlength=n)
    return num / np.maximum(den, 1e-9)[:, None] * (den > 0)[:, None], den


index = []
for m, g in P.groupby("month", sort=True):
    t = mi[m]; u = np.searchsorted(perms, g.permno.values); n = len(u)
    loc = np.full(N, -1); loc[u] = np.arange(n)
    vol12 = np.nanstd(np.where(O[t - 11:t + 1, u] > 0, R[t - 11:t + 1, u], np.nan), axis=0)
    turn = np.nanmean(TURN[t - 2:t + 1, u], axis=0)
    bm = BOOK[t, u] / CAP[t, u] * 1000
    raw = {"r1": R[t, u], "mom12_2": cum(t, 11, 1, 8)[u], "mom6_2": cum(t, 5, 1, 4)[u], "mom3_0": cum(t, 2, 0, 2)[u],
           "vol12": vol12, "logcap": np.log(CAP[t, u]), "turnover": np.log(np.where(turn > 0, turn, np.nan)),
           "log_bm": np.log(np.where(bm > 0, bm, np.nan))}
    X = np.column_stack([zw(raw[f]) for f in FEATS[:-1]] + [np.isnan(raw["log_bm"]).astype(float)])
    rels = {}
    nb = G[f"learn_{t}"]                                   # rows align with this month's panel rows
    k = np.where(nb >= 0, loc[np.maximum(nb, 0)], -1)
    dst, col = np.nonzero(k >= 0)
    rels["learned"] = (k[dst, col], dst, np.ones(len(dst)))
    act = (SC.sm <= m) & (SC.em >= m)
    s = SC[act]; a, b = loc[s.sup.values], loc[s.cus.values]; ok = (a >= 0) & (b >= 0)
    e = pd.DataFrame({"sup": a[ok], "cus": b[ok], "w": s.w.values[ok]}).groupby(["sup", "cus"]).w.max().reset_index()
    rels["supplier"] = (e.sup.values, e.cus.values, e.w.values)    # a stock receives from its suppliers
    rels["customer"] = (e.cus.values, e.sup.values, e.w.values)    # a stock receives from its customers
    c = CO[(CO.sm <= m) & (CO.em >= m)]; a, b = loc[c.ia.values], loc[c.ib.values]; ok = (a >= 0) & (b >= 0)
    pr = np.unique(np.sort(np.column_stack([a[ok], b[ok]]), 1), axis=0) if ok.any() else np.zeros((0, 2), int)
    rels["competitor"] = (np.concatenate([pr[:, 0], pr[:, 1]]), np.concatenate([pr[:, 1], pr[:, 0]]),
                          np.ones(2 * len(pr)))
    sic = np.nan_to_num(g.sic3.values, nan=-1).astype(int)
    codes, inv = np.unique(sic, return_inverse=True); cnt = np.bincount(inv)
    S = np.zeros((len(codes), X.shape[1])); np.add.at(S, inv, X)
    ind = (S[inv] - X) / np.maximum(cnt[inv] - 1, 1)[:, None]; ind[(cnt[inv] <= 1) | (sic < 0)] = 0
    aggs = [mean_agg(*rels[r], X, n)[0] for r in ["learned", "customer", "supplier", "competitor"]] + [ind]
    out = {"X": X.astype(np.float32), "y": g.ret_next.values.astype(np.float32), "permno": g.permno.values,
           "sic": sic, "agg": np.hstack(aggs).astype(np.float32)}
    for r, (s_, d_, w_) in rels.items():
        out[f"rel_{r}_src"], out[f"rel_{r}_dst"], out[f"rel_{r}_w"] = s_.astype(np.int64), d_.astype(np.int64), w_.astype(np.float32)
    np.savez_compressed(OUT / f"m{m}.npz", **out)
    index.append((m, f"m{m}.npz", n, *[len(rels[r][0]) for r in ["learned", "customer", "supplier", "competitor"]],
                  float(np.isnan(raw["log_bm"]).mean())))
    if m.endswith("-01") and int(m[:4]) % 5 == 0:
        print(f"  {m}: n={n} edges learned/customer/supplier/competitor = {index[-1][3:7]}, bm missing {index[-1][7]:.0%}", flush=True)
I = pd.DataFrame(index, columns=["month", "file", "n", "e_learned", "e_customer", "e_supplier", "e_competitor", "bm_missing"])
I.to_csv(OUT / "index.csv", index=False)
print(f"\n{len(I)} months written; median stocks {I.n.median():.0f}; median edges/month: "
      f"learned {I.e_learned.median():.0f}, customer {I.e_customer.median():.0f}, supplier {I.e_supplier.median():.0f}, "
      f"competitor {I.e_competitor.median():.0f}; book-to-market missing {I.bm_missing.mean():.0%}")
