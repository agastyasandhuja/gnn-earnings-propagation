"""Pull fundamentals, daily returns, and SPY for the universe in id_map.csv.

data/raw/fundq.csv     Compustat quarterly from FUNDQ_START (incl. ajexq for split-adjusting)
data/raw/company.csv   Compustat company names
data/raw/dsf_v2.csv    CRSP daily returns from START
data/raw/bench_spy.csv SPY daily return (mkt_ret)
Then prints a coverage check per firm.
"""
import pandas as pd
import config as C
from common import announcements, connect, ids, raw, sql_in


def pull(db):
    m = ids()
    fundq = db.raw_sql(f"""
        select gvkey, datadate, fyearq, fqtr, rdq, saleq, cogsq, epspxq, niq, cshoq, prccq, ajexq
        from comp.fundq
        where gvkey in ({sql_in(m.gvkey.unique())}) and datadate >= '{C.FUNDQ_START}'
          and indfmt='INDL' and datafmt='STD' and popsrc='D' and consol='C'
    """)
    company = db.raw_sql(f"select gvkey, conm, sic, loc from comp.company where gvkey in ({sql_in(m.gvkey.unique())})")
    dsf = db.raw_sql(f"""
        select permno, dlycaldt as date, dlyret as ret, dlyprc as prc, dlyvol as vol
        from crsp.dsf_v2
        where permno in ({sql_in(m.permno.unique(), quote=False)}) and dlycaldt >= '{C.START}'
    """)
    spy = db.raw_sql(f"""
        select dlycaldt as date, dlyret as mkt_ret
        from crsp.dsf_v2 where permno = {C.SPY_PERMNO} and dlycaldt >= '{C.START}'
    """)
    for c in ["datadate", "rdq"]:
        fundq[c] = fundq[c].astype(str).replace({"None": "", "NaT": ""})
    dsf["date"] = dsf.date.astype(str)
    spy["date"] = spy.date.astype(str)
    for name, df in [("fundq", fundq), ("company", company), ("dsf_v2", dsf), ("bench_spy", spy)]:
        df.to_csv(raw(f"{name}.csv"), index=False)
        print(name, df.shape)


def coverage():
    """Every firm should have announcements and returns spanning START to the end of the data."""
    m = ids().drop_duplicates("ticker")[["ticker", "permno"]]
    fq = pd.read_csv(raw("fundq.csv"), dtype={"gvkey": str, "rdq": str, "datadate": str})
    dsf = pd.read_csv(raw("dsf_v2.csv"), dtype={"date": str})
    spy = pd.read_csv(raw("bench_spy.csv"), dtype={"date": str})
    a = announcements(fq)
    a = a[a.rdq >= C.START]
    r = a.groupby("announcer").rdq.agg(n_rdq="count", first_rdq="min", last_rdq="max")
    d = dsf.dropna(subset=["ret"]).groupby("permno").date.agg(n_days="count", first_ret="min", last_ret="max")
    cov = m.merge(r, left_on="ticker", right_index=True, how="left") \
           .merge(d, left_on="permno", right_index=True, how="left")
    end = spy.date.max()
    cov["note"] = ""
    cov.loc[cov.first_ret > "2016-01-31", "note"] += " returns start late (IPO?)"
    cov.loc[cov.last_ret < end, "note"] += " returns stop early"
    cov.loc[cov.n_rdq.fillna(0) < 8, "note"] += " few announcements"
    cov.loc[cov.last_rdq < "2025-06-01", "note"] += " rdq coverage ends early"
    print(f"\nCoverage (SPY {spy.date.min()} to {end}):")
    print(cov.sort_values("n_rdq").to_string(index=False))


def main(db=None):
    pull(db or connect())
    coverage()


if __name__ == "__main__":
    import sys
    coverage() if "--no-pull" in sys.argv else main()
