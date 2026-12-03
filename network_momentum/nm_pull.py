"""Network momentum: pull the broad US universe from WRDS -> data_nm/raw/ (one connection, one Duo push).

msf.csv      CRSP monthly v2, US common stocks on NYSE/AMEX/Nasdaq, 2001-01 onward
             (permno, month, ret [incl. delisting], prc, cap, siccd, exch, cusip, hdrcusip)
revere.csv   FactSet Revere CUSTOMER/SUPPLIER/COMPETITOR rows where both CUSIPs match a CRSP stock
"""
from pathlib import Path
import pandas as pd
from common import connect

OUT = Path(__file__).resolve().parent / "data_nm" / "raw"
OUT.mkdir(parents=True, exist_ok=True)
db = connect()

msf = db.raw_sql("""
    select permno, mthcaldt as date, mthret as ret, mthprc as prc, mthcap as cap, siccd,
           primaryexch as exch, cusip, hdrcusip
    from crsp.msf_v2
    where mthcaldt >= '2001-01-01'
      and sharetype = 'NS' and securitytype = 'EQTY' and securitysubtype = 'COM'
      and usincflg = 'Y' and issuertype in ('ACOR', 'CORP') and primaryexch in ('N', 'A', 'Q')
""")
msf["date"] = msf.date.astype(str)
msf.to_csv(OUT / "msf.csv", index=False)
print("msf", msf.shape, msf.date.min(), "to", msf.date.max(), "| stocks", msf.permno.nunique())
print("stocks per month (every 5 years):")
c = msf.groupby(msf.date.str[:7]).permno.nunique()
print(c.iloc[::60].to_string())

rev = db.raw_sql("""
    with cus as (
        select distinct c from (
            select cusip as c from crsp.msf_v2 where mthcaldt >= '2001-01-01' and cusip is not null
            union select hdrcusip from crsp.msf_v2 where mthcaldt >= '2001-01-01' and hdrcusip is not null) u)
    select r.start_, r.end_, r.rel_type, left(r.source_cusip, 8) as s8, left(r.target_cusip, 8) as t8,
           r.revenue_percent
    from factset_revere_supply_chain.wrds_relationship r
    where r.rel_type in ('CUSTOMER', 'SUPPLIER', 'COMPETITOR')
      and r.end_ >= '2004-01-01'
      and left(r.source_cusip, 8) in (select c from cus)
      and left(r.target_cusip, 8) in (select c from cus)
""")
for col in ["start_", "end_"]:
    rev[col] = rev[col].astype(str)
rev.to_csv(OUT / "revere.csv", index=False)
print("\nrevere", rev.shape)
print(rev.rel_type.value_counts().to_string())
db.close()
