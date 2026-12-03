"""GNN v2 data pull (one WRDS connection) -> data_nm/raw/

msf_extra.csv   CRSP monthly v2 volume and shares outstanding for the same stocks as msf.csv
book.csv        Compustat quarterly book equity (ceqq) with report dates, linked to PERMNO
ff.csv          Fama-French monthly factors (5 factors + momentum + risk-free)
etf.csv         SPY and IEF monthly returns
"""
from pathlib import Path
import pandas as pd
from common import connect

OUT = Path(__file__).resolve().parent / "data_nm" / "raw"
db = connect()

x = db.raw_sql("""
    select permno, mthcaldt as date, mthvol as vol, shrout
    from crsp.msf_v2
    where mthcaldt >= '2001-01-01'
      and sharetype = 'NS' and securitytype = 'EQTY' and securitysubtype = 'COM'
      and usincflg = 'Y' and issuertype in ('ACOR', 'CORP') and primaryexch in ('N', 'A', 'Q')
""")
x["date"] = x.date.astype(str)
x.to_csv(OUT / "msf_extra.csv", index=False)
print("msf_extra", x.shape)

book = db.raw_sql("""
    select l.lpermno as permno, f.gvkey, f.datadate, f.rdq, f.ceqq, l.linkdt, l.linkenddt
    from comp.fundq f
    join crsp.ccmxpf_linktable l on f.gvkey = l.gvkey
    where f.datadate >= '2000-01-01' and f.indfmt = 'INDL' and f.datafmt = 'STD' and f.popsrc = 'D'
      and f.consol = 'C' and l.linktype in ('LU', 'LC') and l.linkprim in ('P', 'C')
      and f.datadate >= l.linkdt and (l.linkenddt is null or f.datadate <= l.linkenddt)
      and f.ceqq is not null
""")
for c in ["datadate", "rdq", "linkdt", "linkenddt"]:
    book[c] = book[c].astype(str)
book.to_csv(OUT / "book.csv", index=False)
print("book", book.shape, "permnos", book.permno.nunique())

ff = db.raw_sql("""
    select f.date, f.mktrf, f.smb, f.hml, f.rmw, f.cma, f.rf, m.umd
    from ff.fivefactors_monthly f left join ff.factors_monthly m on f.date = m.date
    where f.date >= '2004-01-01'
""")
ff["date"] = ff.date.astype(str)
ff.to_csv(OUT / "ff.csv", index=False)
print("ff", ff.shape, ff.date.min(), ff.date.max())

etf = db.raw_sql("""
    select permno, ticker, mthcaldt as date, mthret as ret
    from crsp.msf_v2
    where ticker in ('SPY', 'IEF') and mthcaldt >= '2004-01-01'
""")
etf["date"] = etf.date.astype(str)
print("etf permnos:", etf.groupby(["ticker", "permno"]).size().to_dict())
etf = etf[etf.permno.isin([84398]) | (etf.ticker == "IEF")]
etf.to_csv(OUT / "etf.csv", index=False)
print("etf", etf.shape)
db.close()
