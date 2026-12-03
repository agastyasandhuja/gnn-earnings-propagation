"""Ticker -> PERMNO -> GVKEY for the configured universe.

Writes data/raw/id_map_raw.csv (every matching name/link row, for audit)
and data/id_map.csv (one row per ticker). Flags tickers that need a look.
`python idmap.py --no-pull` rebuilds id_map.csv from the saved raw file.
"""
import sys
import pandas as pd
import config as C
from common import connect, data, raw, sql_in


def pull(db):
    names = db.raw_sql(f"""
        select distinct permno, ticker, comnam, namedt, nameenddt
        from crsp.stocknames
        where ticker in ({sql_in(C.TICKERS)}) and nameenddt >= '{C.START}'
    """)
    link = db.raw_sql("""
        select gvkey, lpermno as permno, linktype, linkprim, linkdt, linkenddt
        from crsp.ccmxpf_linktable
        where linktype in ('LU','LC') and linkprim in ('P','C')
    """)
    m = names.merge(link, on="permno", how="left")
    for c in ["namedt", "nameenddt", "linkdt", "linkenddt"]:
        m[c] = m[c].astype(str)
    m.to_csv(raw("id_map_raw.csv"), index=False)


def clean():
    m = pd.read_csv(raw("id_map_raw.csv"), dtype=str)
    m = m[m.ticker.isin(C.TICKERS)].copy()
    m["permno"] = m.permno.astype(float).astype(int).astype(str)
    m["linkenddt"] = m.linkenddt.fillna("9999-12-31").replace({"nan": "9999-12-31", "NaT": "9999-12-31", "None": "9999-12-31"})
    # keep only CCM links that overlap the sample
    m = m[m.linkenddt.isna() | (m.linkenddt >= C.START)]
    out, flags = [], []
    for t in C.TICKERS:
        g = m[m.ticker == t]
        if t in C.PERMNO_OVERRIDE:
            g = g[g.permno == str(C.PERMNO_OVERRIDE[t])]
        permnos = sorted(g.permno.unique())
        if len(permnos) != 1:
            flags.append(f"{t}: {len(permnos)} PERMNOs {permnos} "
                         f"{sorted(g.comnam.unique())} -> set PERMNO_OVERRIDE in config.py")
            continue
        # A PERMNO can link to different GVKEYs over time (mergers); keep each with its window.
        lk = g.dropna(subset=["gvkey"])[["gvkey", "linkdt", "linkenddt"]].drop_duplicates().sort_values("linkdt")
        if lk.empty:
            flags.append(f"{t}: no GVKEY link")
            continue
        if len(lk) > 1:
            overlap = (lk.linkdt.values[1:] <= lk.linkenddt.values[:-1]).any()
            flags.append(f"{t}: {len(lk)} GVKEY links " + "; ".join(
                f"{r.gvkey} {r.linkdt}..{r.linkenddt}" for r in lk.itertuples())
                + (" OVERLAPPING, check" if overlap else " (consecutive, ok)"))
        for r in lk.itertuples():
            out.append((t, int(permnos[0]), r.gvkey, r.linkdt, r.linkenddt, g.comnam.iloc[-1]))
    df = pd.DataFrame(out, columns=["ticker", "permno", "gvkey", "linkdt", "linkenddt", "comnam"])
    df.to_csv(data("id_map.csv"), index=False)
    print(df.to_string(index=False))
    print(f"\n{df.ticker.nunique()} of {len(C.TICKERS)} tickers mapped.")
    for f in flags:
        print("FLAG", f)


def main(db=None):
    if "--no-pull" not in sys.argv:
        pull(db or connect())
    clean()


if __name__ == "__main__":
    main()
