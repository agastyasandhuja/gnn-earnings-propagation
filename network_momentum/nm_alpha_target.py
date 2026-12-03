"""Factor- and industry-adjusted next-month returns (alpha version, pre-registered in docs/gnn_v2_preregistration.md)
-> data_nm/alpha_target.csv (month = formation month t, permno, alpha_next, sic2)

beta_i: OLS of stock i's excess return on the six Fama-French factors over months t-35..t (>= 30 observed).
alpha_next_i = (r_{i,t+1} - rf_{t+1}) - beta_i . f_{t+1}, then minus its mean within the 2-digit SIC industry.
"""
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parent / "data_nm"
F6 = ["mktrf", "smb", "hml", "rmw", "cma", "umd"]
msf = pd.read_csv(ROOT / "raw" / "msf.csv", dtype={"date": str}, usecols=["permno", "date", "ret", "siccd"])
msf["m"] = msf.date.str[:7]
R = msf.pivot_table(index="m", columns="permno", values="ret")
SIC = msf.pivot_table(index="m", columns="permno", values="siccd")
months = list(R.index)
ff = pd.read_csv(ROOT / "raw" / "ff.csv", dtype={"date": str}); ff["m"] = ff.date.str[:7]
ff = ff.set_index("m").reindex(months)
FX, RF = ff[F6].values, ff.rf.values
P = pd.read_csv(ROOT / "panel.csv", dtype={"month": str}, usecols=["month", "permno"])
Rv = R.values; col = {p: j for j, p in enumerate(R.columns)}
out = []
for m, g in P.groupby("month", sort=True):
    t = months.index(m)
    if t + 1 >= len(months) or t < 35 or np.isnan(FX[t + 1]).any():
        continue
    js = np.array([col[p] for p in g.permno])
    Y = Rv[t - 35:t + 1, js] - RF[t - 35:t + 1, None]
    X = np.column_stack([np.ones(36), FX[t - 35:t + 1]])
    ok = ~np.isnan(Y); nobs = ok.sum(0)
    B = np.full((len(js), 7), np.nan)
    full = nobs == 36
    if full.any():
        B[full] = np.linalg.lstsq(X, Y[:, full], rcond=None)[0].T
    for k in np.where((nobs >= 30) & ~full)[0]:
        B[k] = np.linalg.lstsq(X[ok[:, k]], Y[ok[:, k], k], rcond=None)[0]
    r_next = Rv[t + 1, js] - RF[t + 1]
    a = r_next - B[:, 1:] @ FX[t + 1]
    sic2 = np.floor(SIC.values[t, js] / 100)
    df = pd.DataFrame({"month": m, "permno": g.permno.values, "a": a, "sic2": sic2})
    df["alpha_next"] = df.a - df.groupby("sic2").a.transform("mean")
    out.append(df[["month", "permno", "alpha_next", "sic2"]])
A = pd.concat(out, ignore_index=True)
A.to_csv(ROOT / "alpha_target.csv", index=False)
print(f"{len(A)} rows, {A.month.nunique()} months, target available for {A.alpha_next.notna().mean():.0%} of stock-months")
print("alpha_next: mean %.4f, sd %.4f (raw next-month return sd for comparison %.4f)" %
      (A.alpha_next.mean(), A.alpha_next.std(), np.nanstd(Rv[1:])))
