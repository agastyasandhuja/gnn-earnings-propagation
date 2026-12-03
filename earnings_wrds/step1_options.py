"""OptionMetrics 30-day at-the-money implied vol for the universe -> data/raw/ivol.csv

Links PERMNO -> SECID with wrdsapps_link_crsp_optionm.opcrsphist (date-ranged).
Pulls optionm.vsurfd<year> (volatility surface), days = 30, delta = 50 call and -50 put,
and averages the two: columns permno, date, iv30.
"""
import re
import pandas as pd
import config as C
from common import connect, ids, raw, sql_in


def pull(db):
    m = ids().drop_duplicates("ticker")
    link = db.raw_sql(f"""
        select secid, permno, sdate, edate, score
        from wrdsapps_link_crsp_optionm.opcrsphist
        where permno in ({sql_in(m.permno.unique(), quote=False)})
    """)
    for c in ["sdate", "edate"]:
        link[c] = link[c].astype(str)
    link = link[link.edate >= C.START].sort_values(["permno", "score"])
    print("SECID links per PERMNO:", link.groupby("permno").size().to_dict())
    link.to_csv(raw("optionm_link.csv"), index=False)

    years = sorted(int(t[-4:]) for t in db.list_tables(library="optionm") if re.fullmatch(r"vsurfd\d{4}", t))
    years = [y for y in years if y >= int(C.START[:4])]
    print("vsurfd years available:", years[0], "to", years[-1])
    secids = sql_in(link.secid.astype(int).unique(), quote=False)
    out = []
    for y in years:
        v = db.raw_sql(f"""
            select secid, date, avg(impl_volatility) as iv30
            from optionm.vsurfd{y}
            where secid in ({secids}) and days = 30 and delta in (50, -50) and impl_volatility > 0
            group by secid, date
        """)
        v["date"] = v.date.astype(str)
        out.append(v)
        print(f"  {y}: {len(v)} rows")
    v = pd.concat(out)
    # attach permno using the date-ranged link (best score first)
    v = v.merge(link[["secid", "permno", "sdate", "edate", "score"]], on="secid")
    v = v[(v.date >= v.sdate) & (v.date <= v.edate)]
    v = v.sort_values("score").drop_duplicates(["permno", "date"])
    v[["permno", "date", "iv30"]].sort_values(["permno", "date"]).to_csv(raw("ivol.csv"), index=False)
    print("ivol", v.shape, v.date.min(), "to", v.date.max())


def main(db=None):
    pull(db or connect())


if __name__ == "__main__":
    main()
