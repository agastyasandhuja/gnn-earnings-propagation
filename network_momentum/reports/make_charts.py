"""Charts for the README and the deck -> reports/figures/*.png
Needs matplotlib (not part of the project venv). Reads data_nm/ and data/ outputs; no WRDS access needed."""
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(exist_ok=True)
SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
BLUE, ORANGE, AQUA, GRAY, RED = "#2a78d6", "#eb6834", "#1baf7a", "#8a8984", "#e34948"
plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "font.size": 15,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.titlesize": 19, "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 2.2})
MODELS = [("GNN", "GNN", BLUE), ("L2 linear, GNN inputs", "Linear, same inputs as GNN", AQUA),
          ("L1 linear network", "Linear network model", ORANGE), ("L0 own only", "Own features only", GRAY)]


def nw_se(x, lags=6):
    x = np.asarray(x); e = x - x.mean(); n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return np.sqrt(v / n)


def save(fig, name, note):
    fig.text(0.01, -0.03, note, fontsize=11, color=INK2, ha="left", va="top")
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT / name)


# ---------------- GNN vs benchmarks ----------------
E = pd.read_csv(ROOT / "data_nm" / "gnn_preds.csv", dtype={"month": str})
COST = 0.001


def ls_series(col):
    rows, prev = [], None
    for m, g in E.groupby("month"):
        q = pd.qcut(g[col].rank(method="first"), 10, labels=False)
        L, S = g.permno[q == 9].values, g.permno[q == 0].values
        w = pd.concat([pd.Series(1 / len(L), index=L), pd.Series(-1 / len(S), index=S)])
        gross = g.set_index("permno").ret_next.reindex(w.index).fillna(0).mul(w).sum()
        traded = w.abs().sum() if prev is None else w.sub(prev, fill_value=0).abs().sum()
        rows.append((m, gross, gross - COST * traded)); prev = w
    return pd.DataFrame(rows, columns=["month", "gross", "net"]).set_index("month")


LS = {k: ls_series(k) for k, _, _ in MODELS}
fig, ax = plt.subplots(figsize=(12, 6.2))
for k, label, c in MODELS[::-1]:
    cum = (1 + LS[k].net).cumprod() - 1
    x = np.arange(len(cum))
    ax.plot(x, cum * 100, color=c, lw=2.6 if k == "GNN" else 2.0)
    ax.annotate(f"{label}  {cum.iloc[-1] * 100:+.0f}%", (x[-1], cum.iloc[-1] * 100), xytext=(8, 0),
                textcoords="offset points", va="center", fontsize=13, color=INK)
yrs = [i for i, m in enumerate(LS["GNN"].index) if m.endswith("-01") and int(m[:4]) % 3 == 1]
ax.set_xticks(yrs, [LS["GNN"].index[i][:4] for i in yrs])
ax.axhline(0, color=INK2, lw=1)
ax.set_ylabel("Cumulative return (%)")
ax.set_title("Long-short portfolios after 10 bp costs, 2010-2025")
ax.set_xlim(0, len(x) * 1.33)
save(fig, "gnn_cumulative.png", "Top minus bottom 10% of each model's prediction, rebalanced monthly, equal-weighted. "
     "Trained only on earlier years. Source: CRSP, FactSet Revere via WRDS.")

ic = E.groupby("month").apply(lambda g: pd.Series({k: g[k].rank().corr(g.ret_next.rank()) for k, _, _ in MODELS}))
fig, axes = plt.subplots(1, 2, figsize=(13, 5.6), sharex=True)
for ax, (title, sub) in zip(axes, [("2010-2025", ic), ("2015-2025", ic[ic.index >= "2015"])]):
    for i, (k, label, c) in enumerate(MODELS):
        m, se = sub[k].mean(), nw_se(sub[k].values)
        y = len(MODELS) - 1 - i
        ax.errorbar(m * 100, y, xerr=1.96 * se * 100, fmt="o", color=c, ms=10, capsize=5, lw=2)
        ax.annotate(f"t {m / se:.1f}", (m * 100, y), xytext=(0, 13), textcoords="offset points",
                    ha="center", fontsize=12, color=INK2)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks(range(len(MODELS)), [l for _, l, _ in MODELS][::-1])
    ax.set_title(title)
    ax.set_xlabel("Mean monthly rank IC (%), 95% interval")
    ax.grid(axis="y", visible=False)
axes[1].tick_params(labelleft=False)
fig.suptitle("How well each model ranks next month's returns", x=0.01, ha="left", fontsize=20,
             fontweight="bold", color=INK, y=1.02)
save(fig, "gnn_ic.png", "Rank IC = correlation between predicted and actual next-month return ranks across ~2,200 "
     "stocks, averaged over months. Interval excludes 0 = reliably better than chance.")

roll = ic.rolling(36).mean().dropna()
fig, ax = plt.subplots(figsize=(12, 5.6))
for k, label, c in [MODELS[0], MODELS[2]]:
    x = np.arange(len(roll))
    ax.plot(x, roll[k] * 100, color=c)
    ax.annotate(label, (x[-1], roll[k].iloc[-1] * 100), xytext=(8, 0), textcoords="offset points",
                va="center", fontsize=13, color=INK)
ax.axhline(0, color=INK2, lw=1)
yrs = [i for i, m in enumerate(roll.index) if m.endswith("-01") and int(m[:4]) % 2 == 1]
ax.set_xticks(yrs, [roll.index[i][:4] for i in yrs])
ax.set_xlim(0, len(roll) * 1.25)
ax.set_ylabel("Rank IC, 3-year rolling mean (%)")
ax.set_title("GNN vs linear network model over time")
save(fig, "gnn_rolling_ic.png", "Each point averages the previous 36 months of out-of-sample rank IC.")

# ---------------- network momentum: Fama-MacBeth t-stats ----------------
fig, ax = plt.subplots(figsize=(11, 5.2))
rows = [("Industry peers", 3.76, BLUE), ("Supply-chain partners (Revere)", 3.19, BLUE),
        ("Price-similarity graph", 1.00, GRAY), ("Supply chain, beyond the other two", 2.48, BLUE)]
for i, (lab, t, c) in enumerate(rows):
    ax.barh(len(rows) - 1 - i, t, color=c, height=0.55)
    ax.annotate(f"t = {t:.2f}", (t, len(rows) - 1 - i), xytext=(8, 0), textcoords="offset points",
                va="center", fontsize=14, color=INK)
ax.axvline(2, color=RED, lw=1.6, ls="--")
ax.annotate("t = 2 (significance bar)", (2, -0.75), xytext=(6, 0), textcoords="offset points",
            color=RED, fontsize=12, va="center")
ax.set_ylim(-1.0, len(rows) - 0.5)
ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1])
ax.set_xlim(0, 4.6); ax.grid(axis="y", visible=False)
ax.set_xlabel("Fama-MacBeth t-statistic (Newey-West)")
ax.set_title("Do neighbors' returns predict next month's return?")
save(fig, "nm_tstats.png", "~2,200 US stocks/month, 2005-2025, controlling for own reversal, momentum and size. "
     "All three real graphs beat 200 random graphs.")

# ---------------- earnings idea: placebo percentiles ----------------
items = [("15 chip firms (first pass)", 96.6), ("39 firms, all links", 53.2), ("39 firms, same-group", 21.8),
         ("Chip-to-chip, same-group", 96.8), ("Chip news to customers", 87.6), ("Small suppliers to chips", 12.4),
         ("Options-scaled surprise", 59.4), ("Healthcare (pre-registered)", 75.0)]
fig, ax = plt.subplots(figsize=(11, 6))
for i, (lab, v) in enumerate(items):
    ax.barh(len(items) - 1 - i, v, color=BLUE if v >= 95 else GRAY, height=0.6)
    ax.annotate(f"{v:.0f}%", (v, len(items) - 1 - i), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=13, color=INK)
ax.axvline(95, color=RED, lw=1.6, ls="--"); ax.axvline(50, color=INK2, lw=1, ls=":")
ax.annotate("95% bar", (95, -0.8), xytext=(-4, 0), textcoords="offset points", ha="right", va="center", color=RED, fontsize=12)
ax.annotate("chance", (50, -0.8), xytext=(4, 0), textcoords="offset points", va="center", color=INK2, fontsize=12)
ax.set_ylim(-1.1, len(items) - 0.5)
ax.set_yticks(range(len(items)), [x[0] for x in items][::-1])
ax.set_xlim(0, 108); ax.grid(axis="y", visible=False)
ax.set_xlabel("Share of random graphs the real graph beats (%)")
ax.set_title("Earnings propagation: real graph vs random graphs")
save(fig, "earnings_placebo.png", "Partner return over days 2-21 after an announcement vs the reporter's 2-day move. "
     "Blue = beats at least 95% of random graphs.")

# ---------------- turnover test ----------------
TT = pd.read_csv(ROOT / "data_nm" / "turnover_series.csv", header=[0, 1], index_col=0)
rows = [("Supply-chain signal, rebalance monthly", "econ_h1"), ("Hold 3 months (pre-registered)", "econ_h3"),
        ("Signal smoothed over 3 months", "econ_smooth"), ("GNN, rebalance monthly", "gnn_h1"),
        ("GNN, hold 3 months", "gnn_h3")]
fig, ax = plt.subplots(figsize=(11, 5.4))
for i, (lab, k) in enumerate(rows):
    s = TT[k]["net"].dropna()
    sh = s.mean() / s.std() * np.sqrt(12)
    y = len(rows) - 1 - i
    ax.barh(y, sh, color=BLUE if "GNN" in lab else ORANGE, height=0.55)
    tr = TT[k]["traded"].dropna().mean() * 100
    ax.annotate(f"Sharpe {sh:.2f}  (net {s.mean() * 100:.2f}%/mo, trades {tr:.0f}% of book/mo)", (max(sh, 0), y),
                xytext=(6, 0), textcoords="offset points", va="center", fontsize=12, color=INK)
ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1])
ax.set_xlim(0, 1.3); ax.grid(axis="y", visible=False)
ax.set_xlabel("Annualized Sharpe ratio after 10 bp per trade")
ax.set_title("Trading less helps, but not enough to be significant")
save(fig, "turnover.png", "Decile long-short. Supply-chain signal 2005-2025, GNN 2010-2025. None reaches net t > 2.")
