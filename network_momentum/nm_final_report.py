"""One consolidated report of the full rerun -> data_nm/final_report.txt (compares with data_nm/prev_run/)."""
import re, json
from pathlib import Path
import numpy as np, pandas as pd

D = Path(__file__).resolve().parent / "data_nm"; PREV = D / "prev_run"
L = []


def nw_t(x, lags=6):
    x = np.asarray(x); m = x.mean(); e = x - m; n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return m / np.sqrt(v / n)


def grab(path, pattern):
    m = re.search(pattern, (path).read_text())
    return m.group(1) if m else "n/a"


# 1. data
P = pd.read_csv(D / "panel.csv", dtype={"month": str}, usecols=["month", "permno", "sig_econ"])
idx = pd.read_csv(D / "v2" / "index.csv", dtype={"month": str})
L += ["1. DATA", f"   {P.month.nunique()} formation months {P.month.min()}..{P.month.max()}, {P.permno.nunique()} distinct stocks, "
      f"median {int(P.groupby('month').size().median())} stocks/month",
      f"   stock-months with a supply-chain link: {P.sig_econ.notna().mean():.0%}; median links/month: customer {int(idx.e_customer.median())}, "
      f"competitor {int(idx.e_competitor.median())}, price-similar {int(idx.e_learned.median())}"]

# 2. network momentum
t = (D / "tests.txt").read_text(); e = (D / "extra.txt").read_text()
L += ["\n2. NETWORK MOMENTUM (Fama-MacBeth, 2005-2025, main universe)"]
for lab, pat in [("industry signal", r"MAIN.*?\n.*?\n  industry\s+([-\d.]+)\s+([-\d.]+)"),
                 ("supply-chain signal", r"MAIN.*?\n.*?\n.*?\n  economic\s+([-\d.]+)\s+([-\d.]+)"),
                 ("supply chain beyond industry + learned (T2)", r"T2 \(economic.*?\n  sig_econ\s+([-\d.]+)\s+([-\d.]+)")]:
    m = re.search(pat, t, re.S)
    L.append(f"   {lab:44s} slope {m.group(1)}%/sd, t {m.group(2)}" if m else f"   {lab}: n/a")
for lab in ["learned", "industry", "economic"]:
    m = re.search(rf"  {lab}\s+real\s+([-\d.]+).*?real beats\s+([\d.]+)%", t)
    if m: L.append(f"   placebo {lab:10s}: real graph beats {m.group(2)}% of 200 random graphs")
L.append("   T2 placebo: " + grab(D / "extra.txt", r"(real beats [\d.]+% of 200)"))

# 3. GNN validation and test
L += ["\n3. GNN TRAINING AND VALIDATION (each test year trained on earlier years; validation = the year before)"]
L.append(f"   {'test year':10s}{'GNN epochs':>11s}{'GNN val IC':>11s}{'no-graph epochs':>16s}{'no-graph val IC':>16s}")
rows = {}
for f in sorted((D / "gnn2_logs").glob("*.log")):
    for m in re.finditer(r"(\d{4}) (GNN v2|MLP no graph): epochs (\d+), validation IC ([-\d.]+)", f.read_text()):
        rows.setdefault(int(m.group(1)), {})[m.group(2)] = (int(m.group(3)), float(m.group(4)))
for y in sorted(rows):
    g, n = rows[y].get("GNN v2", (0, np.nan)), rows[y].get("MLP no graph", (0, np.nan))
    L.append(f"   {y:<10d}{g[0]:11d}{g[1]:11.4f}{n[0]:16d}{n[1]:16.4f}")
gv = [rows[y]["GNN v2"][1] for y in rows if "GNN v2" in rows[y]]
L.append(f"   mean validation IC: GNN {np.mean(gv):.4f}; positive in {sum(v > 0 for v in gv)} of {len(gv)} years")


def ic_table(preds):
    E = pd.read_csv(preds, dtype={"month": str}).dropna(subset=["ret_next"])
    ms = ["GNN v2", "MLP no graph", "Linear same features", "Momentum 12-2"]
    ic = E.groupby("month").apply(lambda g: pd.Series({k: g[k].rank().corr(g.ret_next.rank()) for k in ms}))
    return ic


ic, icp = ic_table(D / "gnn2_preds.csv"), ic_table(PREV / "gnn2_preds.csv")
name = {"GNN v2": "GNN", "MLP no graph": "same network, no graph", "Linear same features": "linear, same features", "Momentum 12-2": "12-month momentum"}
L += ["\n   OUT-OF-SAMPLE TEST 2010-2025 (191 months): mean monthly rank IC (t) | previous run"]
for k in name:
    L.append(f"   {name[k]:24s} {ic[k].mean():.4f} (t {nw_t(ic[k].dropna().values):.2f}) | {icp[k].mean():.4f} (t {nw_t(icp[k].dropna().values):.2f})")
for b in ["Linear same features", "MLP no graph", "Momentum 12-2"]:
    d, dp = (ic["GNN v2"] - ic[b]).dropna().values, (icp["GNN v2"] - icp[b]).dropna().values
    L.append(f"   GNN vs {name[b]:24s} t {nw_t(d):.2f} | {nw_t(dp):.2f}")

# 4. portfolios
F, Fp = json.load(open(D / "facts.json")), json.load(open(PREV / "facts.json"))
L += ["\n4. PORTFOLIOS (2010-2025, net of 10 bp per side) | previous run"]
lo, lop = F["lo"]["LO GNN v2"], Fp["lo"]["LO GNN v2"]
L.append(f"   long-only top 10%: Sharpe {lo['sharpe']:.2f}, max DD {lo['maxdd'] * 100:.0f}%, alpha t {F['lo_alpha']['t']:.2f} "
         f"| Sharpe {lop['sharpe']:.2f}, max DD {lop['maxdd'] * 100:.0f}%, alpha t {Fp['lo_alpha']['t']:.2f}")
L.append(f"   (benchmarks: equal-weight Sharpe {F['lo']['Equal-weight universe']['sharpe']:.2f}, SPY {F['lo']['SPY']['sharpe']:.2f}, 60/40 {F['lo']['60/40']['sharpe']:.2f})")
for k in ["GNN v2", "Linear same features", "MLP no graph", "Momentum 12-2"]:
    a, ap = F["ls"][k], Fp["ls"][k]
    L.append(f"   long-short {name[k]:24s} net {a['mean'] * 100:.2f}%/mo, alpha {a['alpha'] * 100:.2f}%/mo t {a['alpha_t']:.2f} "
             f"| net {ap['mean'] * 100:.2f}%/mo, alpha t {ap['alpha_t']:.2f}")

# 5. round 2
r2, r2p = (D / "round2.txt").read_text(), (PREV / "round2.txt").read_text()
L += ["\n5. ROUND-2 TESTS (pre-registered, Holm-corrected) | previous run"]
for lab, pat in [("A vol-managed long-short alpha", r"managed\s+:.*?alpha [-\d.]+%/mo t ([-\d.]+)"),
                 ("B customers -> supplier", r"customers' returns -> stock \(PRIMARY\)\s+slope [-\d.]+%/sd\s+NW t ([-\d.]+)")]:
    a, b = re.search(pat, r2), re.search(pat, r2p)
    L.append(f"   {lab:32s} t {a.group(1) if a else 'n/a'} | t {b.group(1) if b else 'n/a'}")
for k in ["A", "B"]:
    m = re.search(rf"Test {k}: t [-\d.]+ -> (\w+ ?\w*)", r2)
    L.append(f"   Test {k}: {m.group(1) if m else 'n/a'}")
txt = "\n".join(L); print(txt); (D / "final_report.txt").write_text(txt + "\n")
