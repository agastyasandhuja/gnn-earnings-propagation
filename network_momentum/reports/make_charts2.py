"""Charts for the GNN and the portfolio backtest -> reports/figures/ (MAIF maroon palette).
Needs matplotlib. Reads data_nm/portfolio_series.csv and data_nm/gnn2_preds.csv."""
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "figures"; OUT.mkdir(exist_ok=True)
INK, INK2, GRID, BG = "#212721", "#505759", "#E4E4E4", "#FFFFFF"
MAROON, GRAY, DARK, ROSE, GOLD = "#881C1C", "#A2AAAD", "#212721", "#C77B7B", "#B5892E"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Garamond", "EB Garamond", "Georgia", "DejaVu Serif"],
                     "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG, "font.size": 15,
                     "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                     "axes.axisbelow": True, "lines.linewidth": 2.2, "legend.frameon": False})
S = pd.read_csv(ROOT / "data_nm" / "portfolio_series.csv", index_col=0)
S.index = S.index.astype(str)


def ticks(ax, idx, every=2):
    pos = [i for i, m in enumerate(idx) if m.endswith("-01") and int(m[:4]) % every == 0]
    ax.set_xticks(pos, [idx[i][:4] for i in pos])


def endlabels(ax, items):
    """direct labels at line ends, nudged apart so they don't collide"""
    items = sorted(items, key=lambda t: t[1])
    ys, lo = [], ax.get_ylim()
    gap = (lo[1] - lo[0]) * 0.05
    for lab, y, c in items:
        y2 = max(y, ys[-1] + gap) if ys else y
        ys.append(y2)
        ax.annotate(lab, (len(S) - 1, y), xytext=(len(S) + 2, y2), textcoords="data", va="center", fontsize=14,
                    color=INK, annotation_clip=False)


def save(fig, name, note):
    fig.text(0.01, -0.03, note, fontsize=11, color=INK2, ha="left", va="top")
    fig.savefig(OUT / name, dpi=170, bbox_inches="tight"); plt.close(fig); print("wrote", name)


# 1. long-only wealth
lines = [("LO GNN v2", "GNN top decile", MAROON, 2.8), ("Equal-weight universe", "Equal-weight universe", GRAY, 2.0),
         ("SPY", "SPY", DARK, 2.0), ("60/40", "60/40", GOLD, 2.0)]
fig, ax = plt.subplots(figsize=(12, 6))
items = []
for col, lab, c, lw in lines:
    w = (1 + S[col].fillna(0)).cumprod()
    ax.plot(range(len(w)), w, color=c, lw=lw); items.append((f"{lab}  {w.iloc[-1]:.1f}x", w.iloc[-1], c))
ax.set_yscale("log"); ticks(ax, list(S.index))
ax.set_yticks([1, 2, 3, 4, 6, 8], ["$1", "$2", "$3", "$4", "$6", "$8"]); ax.minorticks_off()
ax.set_ylabel("Growth of $1 (log scale)"); ax.set_xlim(0, len(S) * 1.0)
endlabels(ax, items)
save(fig, "v2_longonly_wealth.png", f"Long-only, equal-weighted, held 3 months, net of 10 bp per trade. {S.index[0]} to {S.index[-1]}.")

# 2. long-short wealth by model
ls = [("LS GNN v2", "GNN", MAROON, 2.8), ("LS Linear same features", "Linear, same features", GRAY, 2.0),
      ("LS MLP no graph", "MLP, no graph", ROSE, 2.0), ("LS Momentum 12-2", "12-month momentum", DARK, 2.0)]
fig, ax = plt.subplots(figsize=(12, 6)); items = []
for col, lab, c, lw in ls:
    if col not in S:
        continue
    w = (1 + S[col].fillna(0)).cumprod()
    ax.plot(range(len(w)), w, color=c, lw=lw); items.append((f"{lab}  {w.iloc[-1]:.2f}x", w.iloc[-1], c))
ax.axhline(1, color=INK2, lw=1); ticks(ax, list(S.index)); ax.set_ylabel("Growth of $1, long-short")
endlabels(ax, items)
save(fig, "v2_longshort_wealth.png", "Top minus bottom decile of each model's prediction, held 3 months, net of 10 bp per trade. "
     "Market-neutral by construction.")

# 3. drawdowns
fig, ax = plt.subplots(figsize=(12, 4.8))
for col, lab, c, lw in [lines[0], lines[2], lines[3]]:
    w = (1 + S[col].fillna(0)).cumprod(); dd = (w / w.cummax() - 1) * 100
    ax.plot(range(len(dd)), dd, color=c, lw=lw, label=lab)
ticks(ax, list(S.index)); ax.set_ylabel("Drawdown (%)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=3, fontsize=13)
save(fig, "v2_drawdown.png", "Peak-to-trough decline of each strategy's value.")

# 4. IC comparison (2010-2025 and 2015-2025)
E = pd.read_csv(ROOT / "data_nm" / "gnn2_preds.csv", dtype={"month": str}).dropna(subset=["ret_next"])
MODELS = [("GNN v2", MAROON), ("Linear same features", GRAY), ("MLP no graph", ROSE), ("Momentum 12-2", DARK)]
LABEL = {"GNN v2": "GNN", "Linear same features": "Linear, same features", "MLP no graph": "Same network, no graph", "Momentum 12-2": "12-month momentum"}
ic = E.groupby("month").apply(lambda g: pd.Series({k: g[k].rank().corr(g.ret_next.rank()) for k, _ in MODELS}))


def nw_se(x, lags=6):
    x = np.asarray(x); e = x - x.mean(); n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return np.sqrt(v / n)


fig, axes = plt.subplots(1, 2, figsize=(13, 5.4), sharex=True)
for ax, (title, sub) in zip(axes, [("2010-2025", ic), ("2015-2025", ic[ic.index >= "2015"])]):
    for i, (k, c) in enumerate(MODELS):
        x = sub[k].dropna(); m, se = x.mean(), nw_se(x.values); y = len(MODELS) - 1 - i
        ax.errorbar(m * 100, y, xerr=1.96 * se * 100, fmt="o", color=c, ms=10, capsize=5, lw=2)
        ax.annotate(f"t {m / se:.1f}", (m * 100, y), xytext=(0, 12), textcoords="offset points", ha="center",
                    fontsize=12, color=INK2)
    ax.axvline(0, color=INK2, lw=1); ax.set_yticks(range(len(MODELS)), [LABEL[k] for k, _ in MODELS][::-1])
    ax.set_title(title, loc="left", fontsize=17, fontweight="bold", color=INK); ax.grid(axis="y", visible=False)
    ax.set_xlabel("Mean monthly rank IC (%), 95% interval")
axes[1].tick_params(labelleft=False)
save(fig, "v2_ic.png", "Rank IC: correlation between predicted and actual next-month return ranks across ~2,200 stocks.")


# 5. earlier results, redrawn in the MAIF palette
def hbars(name, title_note, rows, xlab, ref, reflab, xlim, fmt, colorfn):
    fig, ax = plt.subplots(figsize=(11, 0.62 * len(rows) + 1.6))
    for i, (lab, v) in enumerate(rows):
        y = len(rows) - 1 - i
        ax.barh(y, v, color=colorfn(v), height=0.6)
        ax.annotate(fmt(v), (v, y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=14, color=INK)
    ax.axvline(ref, color=MAROON, lw=1.6, ls="--")
    ax.annotate(reflab, (ref, -0.85), xytext=(6, 0), textcoords="offset points", va="center", color=MAROON, fontsize=12)
    ax.set_ylim(-1.1, len(rows) - 0.5); ax.set_xlim(*xlim)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1]); ax.grid(axis="y", visible=False); ax.set_xlabel(xlab)
    save(fig, name, title_note)


hbars("maif_earnings_placebo.png", "Partner return over days 2-21 vs the reporter's 2-day move. Maroon = beats at least 95% of random graphs.",
      [("15 chip firms (first pass)", 96.6), ("39 firms, all links", 53.2), ("39 firms, same-group", 21.8),
       ("Chip-to-chip, same-group", 96.8), ("Chip news to customers", 87.6), ("Small suppliers to chips", 12.4),
       ("Options-scaled surprise", 59.4), ("Healthcare (pre-registered)", 75.0)],
      "Share of random graphs the real graph beats (%)", 95, "95% bar", (0, 108), lambda v: f"{v:.0f}%",
      lambda v: MAROON if v >= 95 else GRAY)
hbars("maif_nm_tstats.png", "~2,200 US stocks/month, 2005-2025, controlling for own reversal, momentum and size. "
      "All real graphs beat 200 random graphs.",
      [("Industry peers", 3.76), ("Supply-chain partners (Revere)", 3.19), ("Price-similarity graph", 1.00),
       ("Supply chain, beyond the other two", 2.48)],
      "Fama-MacBeth t-statistic (Newey-West)", 2, "t = 2", (0, 4.6), lambda v: f"t = {v:.2f}",
      lambda v: MAROON if v >= 2 else GRAY)
