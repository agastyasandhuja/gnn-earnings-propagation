"""Network momentum: monthly universe, own controls, and the three graph signals -> data_nm/

panel.csv   one row per (formation month t, stock) in the main universe:
            ret_next (month t+1 return, incl. delisting), r1 (month t return), mom (t-11..t-1), logcap,
            large (cap above NYSE median), sig_learn / sig_ind / sig_econ (mean month-t return of the
            stock's neighbors in each graph) and neighbor counts
graphs.npz  the graph structure per month, so the placebo test can rebuild random versions

Everything uses information available at the end of month t. Dates stay as text.
"""
from pathlib import Path
import numpy as np, pandas as pd

import os
ROOT = Path(__file__).resolve().parent / "data_nm"
LIVE = os.environ.get("NM_LIVE") == "1"   # live mode: also build the latest month (no next-month return yet)
OUTD = ROOT.parent / "data_nm_live" if LIVE else ROOT
OUTD.mkdir(exist_ok=True)
K_LEARN, WIN, MIN_OBS = 10, 36, 24
FIRST_FORM = "2005-01"

msf = pd.read_csv(ROOT / "raw" / "msf.csv", dtype={"date": str, "cusip": str, "hdrcusip": str})
msf["m"] = msf.date.str[:7]
months = sorted(msf.m.unique())
mi = {m: i for i, m in enumerate(months)}
perms = np.sort(msf.permno.unique())
pi = {p: j for j, p in enumerate(perms)}
T, N = len(months), len(perms)
ti, pj = msf.m.map(mi).values, msf.permno.map(pi).values


def grid(col, fill=np.nan):
    g = np.full((T, N), fill, dtype=float)
    g[ti, pj] = msf[col].values
    return g


R, PRC, CAP = grid("ret"), np.abs(grid("prc")), grid("cap")
SIC = grid("siccd")
NYSE = np.zeros((T, N), bool)
NYSE[ti, pj] = (msf.exch == "N").values
print(f"months {months[0]}..{months[-1]} ({T}), stocks {N}")

# NYSE breakpoints and universes
p10 = np.array([np.nanpercentile(CAP[t][NYSE[t] & (CAP[t] > 0)], 10) for t in range(T)])
p50 = np.array([np.nanpercentile(CAP[t][NYSE[t] & (CAP[t] > 0)], 50) for t in range(T)])
MAIN = (PRC >= 5) & (CAP > p10[:, None]) & ~np.isnan(R)
LARGE = MAIN & (CAP > p50[:, None])

# own momentum t-11..t-1 (skip month t), at least 8 observed months
L1R = np.log1p(np.where(np.isnan(R), 0.0, R))
OBS = (~np.isnan(R)).astype(int)
cs, co = np.cumsum(L1R, 0), np.cumsum(OBS, 0)
MOM = np.full((T, N), np.nan)
for t in range(12, T):
    s = cs[t - 1] - cs[t - 12]; n = co[t - 1] - co[t - 12]
    MOM[t] = np.where(n >= 8, np.expm1(s), np.nan)

# economic graph: Revere rows -> permno pairs by 8-digit CUSIP
c2p = pd.concat([msf[["cusip", "permno"]].rename(columns={"cusip": "c"}),
                 msf[["hdrcusip", "permno"]].rename(columns={"hdrcusip": "c"})]).dropna()
c2p = c2p.groupby("c").permno.agg(lambda s: s.value_counts().index[0])
rev = pd.read_csv(ROOT / "raw" / "revere.csv", dtype={"start_": str, "end_": str, "s8": str, "t8": str})
rev["a"], rev["b"] = rev.s8.map(c2p), rev.t8.map(c2p)
rev = rev.dropna(subset=["a", "b"])
rev = rev[rev.a != rev.b]
rev["ia"], rev["ib"] = rev.a.map(pi).astype(int), rev.b.map(pi).astype(int)
rev["sm"], rev["em"] = rev.start_.str[:7], rev.end_.str[:7]
print(f"Revere rows matched to two different CRSP stocks: {len(rev)}")

rows, G_learn, G_econ = [], {}, {}
first = mi[FIRST_FORM]
for t in range(first, T if LIVE else T - 1):
    u = np.where(MAIN[t])[0]
    if len(u) < 100:
        continue
    r = R[t, u]
    # learned graph: top-10 correlations over the past 36 months (>= 24 shared observations)
    W = R[t - WIN + 1:t + 1, u]
    M = ~np.isnan(W)
    mu = np.nanmean(W, 0); sd = np.nanstd(W, 0)
    Z = np.where(M, (W - mu) / np.where(sd > 0, sd, np.nan), 0.0)
    Z = np.nan_to_num(Z)
    Mi = M.astype(float)
    cnt = Mi.T @ Mi
    C = (Z.T @ Z) / np.maximum(cnt, 1)
    C[cnt < MIN_OBS] = -np.inf
    np.fill_diagonal(C, -np.inf)
    ok_hist = M.sum(0) >= MIN_OBS
    C[:, ~ok_hist] = -np.inf
    nb = np.argpartition(-C, K_LEARN, axis=1)[:, :K_LEARN]
    valid = np.take_along_axis(C, nb, 1) > -np.inf
    s_learn = np.where(valid.sum(1) >= K_LEARN // 2,
                       (r[nb] * valid).sum(1) / np.maximum(valid.sum(1), 1), np.nan)
    s_learn[~ok_hist] = np.nan
    G_learn[t] = np.where(valid, u[nb], -1)
    # industry graph: same 3-digit SIC, excluding self
    sic3 = np.floor(SIC[t, u] / 10)
    df = pd.DataFrame({"g": sic3, "r": r})
    gs, gn = df.groupby("g").r.transform("sum").values, df.groupby("g").r.transform("count").values
    s_ind = np.where((gn > 1) & ~np.isnan(sic3), (gs - r) / np.maximum(gn - 1, 1), np.nan)
    # economic graph: Revere links active this month, both stocks in the universe (undirected)
    m = months[t]
    act = rev[(rev.sm <= m) & (rev.em >= m)]
    inu = MAIN[t]
    e = act[inu[act.ia.values] & inu[act.ib.values]][["ia", "ib"]].values
    e = np.unique(np.sort(e, 1), axis=0) if len(e) else e.reshape(0, 2)
    G_econ[t] = e
    src = np.concatenate([e[:, 0], e[:, 1]]); dst = np.concatenate([e[:, 1], e[:, 0]])
    loc = np.full(N, -1); loc[u] = np.arange(len(u))
    num = np.bincount(loc[src], weights=r[loc[dst]], minlength=len(u)) if len(src) else np.zeros(len(u))
    den = np.bincount(loc[src], minlength=len(u)) if len(src) else np.zeros(len(u))
    s_econ = np.where(den > 0, num / np.maximum(den, 1), np.nan)
    rows.append(pd.DataFrame({
        "month": m, "permno": perms[u], "ret_next": R[t + 1, u] if t + 1 < T else np.full(len(u), np.nan), "r1": r, "mom": MOM[t, u],
        "logcap": np.log(CAP[t, u]), "large": LARGE[t, u], "sic3": sic3,
        "sig_learn": s_learn, "sig_ind": s_ind, "sig_econ": s_econ,
        "n_ind": gn - 1, "n_econ": den}))
    if t % 60 == 0:
        print(f"  {m}: universe {len(u)}, econ links {len(e)}, stocks with econ link {(den > 0).sum()}", flush=True)

P = pd.concat(rows, ignore_index=True)
P.to_csv(OUTD / "panel.csv", index=False)
np.savez_compressed(OUTD / "graphs.npz", perms=perms, months=np.array(months),
                    learn_t=np.array(list(G_learn)), econ_t=np.array(list(G_econ)),
                    **{f"learn_{t}": v for t, v in G_learn.items()}, **{f"econ_{t}": v for t, v in G_econ.items()})

print(f"\npanel: {len(P)} stock-months, {P.month.nunique()} formation months ({P.month.min()}..{P.month.max()})")
print(f"universe per month: median {P.groupby('month').size().median():.0f}; large caps {P.large.mean() * 100:.0f}% of rows")
print("signal coverage (% of rows):", {c: round(P[c].notna().mean() * 100, 1) for c in ["sig_learn", "sig_ind", "sig_econ", "mom"]})
print(f"ret_next missing: {P.ret_next.isna().mean() * 100:.2f}%")
print("median econ neighbors when linked:", P.loc[P.n_econ > 0, "n_econ"].median())
print("correlation between signals:\n", P[["r1", "sig_learn", "sig_ind", "sig_econ"]].corr().round(2).to_string())
