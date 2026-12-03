"""Shared loaders and helpers. All dates are YYYY-MM-DD strings, compared as text."""
import warnings; warnings.filterwarnings("ignore", category=FutureWarning)
from types import SimpleNamespace
import numpy as np, pandas as pd
import config as C


def data(name):
    C.DATA.mkdir(exist_ok=True)
    return C.DATA / name


def raw(name):
    C.RAW.mkdir(parents=True, exist_ok=True)
    return C.RAW / name


def connect():
    import wrds
    return wrds.Connection(wrds_username=C.WRDS_USER)


def sql_in(values, quote=True):
    """Comma list for SQL IN (...). Quotes are escaped."""
    if quote:
        return ",".join("'" + str(v).replace("'", "''") + "'" for v in values)
    return ",".join(str(int(v)) for v in values)


def ids():
    """Firms in the configured universe: ticker, permno, gvkey, linkdt, linkenddt.
    One row per (ticker, gvkey link); a merger can give one PERMNO two GVKEYs over time."""
    d = pd.read_csv(data("id_map.csv"), dtype={"gvkey": str, "permno": int})
    missing = sorted(set(C.TICKERS) - set(d.ticker))
    if missing:
        print(f"WARNING: not in id_map.csv, run idmap.py: {missing}")
    return d[d.ticker.isin(C.TICKERS)].reset_index(drop=True)


def announcements(fq):
    """Attach tickers to Compustat rows, keeping only rdq inside the GVKEY's link window."""
    m = ids()[["ticker", "gvkey", "linkdt", "linkenddt"]]
    a = fq.dropna(subset=["rdq"]).merge(m, on="gvkey")
    a = a[(a.rdq >= a.linkdt) & (a.rdq <= a.linkenddt)].rename(columns={"ticker": "announcer"})
    return a.drop(columns=["linkdt", "linkenddt"]).drop_duplicates(["announcer", "rdq"])


def abnormal_returns():
    """Daily return minus SPY. Returns dates (str array), A (dates x firms), cols, ci."""
    m = ids()
    tick = dict(zip(m.permno, m.ticker))
    dsf = pd.read_csv(raw("dsf_v2.csv"), dtype={"date": str})
    dsf = dsf[dsf.permno.isin(tick)]
    mkt = pd.read_csv(raw("bench_spy.csv"), dtype={"date": str}).set_index("date")["mkt_ret"]
    ret = dsf.pivot_table(index="date", columns="permno", values="ret").rename(columns=tick).sort_index()
    ar = ret.sub(mkt, axis=0)
    cols = list(ar.columns)
    return SimpleNamespace(dates=np.array(ar.index, dtype=str), A=ar.values,
                           cols=cols, ci={c: j for j, c in enumerate(cols)})


def window_sum(A, i, w, j=None):
    """Sum of abnormal returns over days i+w[0] .. i+w[1] (inclusive)."""
    block = A[i + w[0]:i + w[1] + 1]
    return block.sum(axis=0) if j is None else block[:, j].sum()


def events(ar, last_day, start=C.TEST_START):
    """Announcements with day 0 >= start and enough trading days after for last_day."""
    ev = pd.read_csv(data("events.csv"), dtype={"gvkey": str, "rdq": str, "datadate": str, "day0": str})
    ev = ev[ev.announcer.isin(ar.cols)].copy()
    ev["i0"] = np.searchsorted(ar.dates, np.array(ev.rdq, dtype=str))
    ev = ev[ev.i0 + last_day < len(ar.dates)].copy()
    ev["day0"] = ar.dates[ev.i0.values]
    return ev[ev.day0 >= start]


def edges():
    e = pd.read_csv(data("edges_v1.csv"), dtype={"start_": str, "end_": str})
    return e[e.source.isin(C.TICKERS) & e.target.isin(C.TICKERS)]


def supply_links(e=None):
    """Row-level supplier -> customer links: sup, cus, start_, end_, revenue_percent.
    CUSTOMER row: target buys from source. SUPPLIER row: target supplies source."""
    e = edges() if e is None else e
    c = e[e.rel_type == "CUSTOMER"].assign(sup=lambda d: d.source, cus=lambda d: d.target)
    s = e[e.rel_type == "SUPPLIER"].assign(sup=lambda d: d.target, cus=lambda d: d.source)
    return pd.concat([c, s])[["sup", "cus", "start_", "end_", "revenue_percent", "rel_type"]]


def intervals(pairs):
    """{(a, b): [(start, end), ...]} from an iterable of (a, b, start, end)."""
    iv = {}
    for a, b, s, t in pairs:
        iv.setdefault((a, b), []).append((s, t))
    return iv


def active(iv, a, b, day):
    return any(s <= day <= t for s, t in iv.get((a, b), []))


def ols(x, y):
    """Slope and t-stat of y on x with intercept."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    xm = x - x.mean()
    b = (xm * (y - y.mean())).sum() / (xm ** 2).sum()
    res = y - y.mean() - b * xm
    return b, b / np.sqrt((res ** 2).sum() / (len(x) - 2) / (xm ** 2).sum())


def backtest(ar, trades, label, years, W, cost):
    """trades: rows with i0, firm, sign (+1/-1, or a weight). Hold days W[0]..W[1] after day 0.
    Daily equal-weight across open positions; cash when none; `cost` per side per position."""
    d, A, ci = ar.dates, ar.A, ar.ci
    YEARS = years
    if len(trades) == 0:
        return   # nothing to trade (e.g. a group not in this universe)
    COST = cost
    T0 = np.searchsorted(d, f"{YEARS[0]}-01-01")
    T1 = np.searchsorted(d, f"{YEARS[-1] + 1}-01-01")
    tot = np.zeros(len(d)); n = np.zeros(len(d)); cost = np.zeros(len(d))
    per_trade = []
    for i, f, sg in zip(trades.i0, trades.firm, trades.sign):
        a0, a1 = i + W[0], i + W[1]
        r = A[a0:a1 + 1, ci[f]]
        if np.isnan(r).any():
            r = np.nan_to_num(r)
        tot[a0:a1 + 1] += sg * r
        n[a0:a1 + 1] += 1
        cost[a0] += COST; cost[a1] += COST
        per_trade.append(sg * r.sum() - 2 * COST)
    with np.errstate(invalid="ignore", divide="ignore"):
        daily = np.where(n > 0, (tot - cost) / np.maximum(n, 1), 0.0)[T0:T1]
    yrs = d[T0:T1]
    ann = daily.mean() * 252
    sd = daily.std() * np.sqrt(252)
    print(f"\n{label}: {len(trades)} trades, avg {np.mean(n[T0:T1]):.1f} open positions/day, "
          f"invested {np.mean(n[T0:T1] > 0) * 100:.0f}% of days")
    print(f"  per trade (net): mean {np.mean(per_trade) * 100:.2f}%, hit rate {np.mean(np.array(per_trade) > 0) * 100:.1f}%")
    print(f"  annual return {ann * 100:.1f}%, vol {sd * 100:.1f}%, Sharpe {ann / sd:.2f}, "
          f"t {daily.mean() / daily.std() * np.sqrt(len(daily)):.2f}")
    by = pd.Series(daily, index=[y[:4] for y in yrs]).groupby(level=0).agg(lambda x: x.mean() / x.std() * np.sqrt(252))
    print("  Sharpe by year: " + "  ".join(f"{k}:{v:.2f}" for k, v in by.items()))
