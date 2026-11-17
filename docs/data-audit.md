# Recovered WRDS exports

This audit describes three WRDS exports reviewed during the semiconductor pilot. The exports belong in the local `data/raw/` directory.

| Export | Data rows | Verified scope |
|---|---:|---|
| `id_map.csv` | 20 | One PERMNO and GVKEY per ticker across 15 tickers; five additional rows repeat those keys with different name or link histories. |
| `nvda_revere.csv` | 3,989 | Every record has NVDA as an endpoint. Includes 1,689 CUSTOMER and 869 SUPPLIER records across all entities. |
| `nvda_seglink.csv` | 29 | NVIDIA customer-segment records, with seller, customer, fiscal-period source date and sales amount. |

`data/universe.csv` lists the 15 study tickers. Supply the PERMNO and GVKEY mappings in your local `data/raw/id_map.csv`, retaining leading zeroes on GVKEY. Keep the raw map for effective link dates. The source CRSP name history ends in 2024 and cannot establish 2025 quote coverage. SPY is a separately documented benchmark (PERMNO 84398) outside the study universe.

The Revere export has vendor company names and tickers, relationship type, start and end dates, and optional revenue percentage. There are 17 CUSTOMER/SUPPLIER rows where both vendor tickers directly match study tickers before time filtering. The normalizer includes 10 additional TSMC records using the exact issuer name and local ticker `2330` for the U.S. listed security `TSM`. It includes two Marvell records with blank vendor tickers by matching the historical company name and its effective dates to `MRVL` in the raw ID map. The 29 normalized rows retain the original names and tickers. A CUSTOMER row identifies the target as the customer. A SUPPLIER row identifies the target as the supplier. Partner and competitor rows require their own direction conventions. The export contains no company/entity IDs.

The Revere export has 794 records ending on `4000-01-01`; treat this as a potential open-end sentinel and confirm its documented meaning before rewriting raw fields. Some records start and end on the same day. The export has no independent publication or observation date. Do not treat its effective start as verified knowability or treat missing edges from this NVIDIA-only extract as unrelated controls. The segment file’s `srcdate` is a fiscal-period date; use the filing’s actual publication date for historical availability.

## Inputs still required for the full reproduction

- Daily CRSP CIZ total returns for the mapped PERMNOs and SPY (PERMNO 84398), including enough trading history before the first event and follow-through through January 2026 for late 2025 events. WRDS calls this `crsp.dsf_v2`; the WRDS CIZ macro identifies the daily calendar date as `DlyCalDt` and the return as `DlyRet`.
- Compustat quarterly `comp.fundq` with the 15 GVKEYs, fiscal end (`datadate`), earnings release date (`rdq`), and consistent fiscal-period identifiers. Include EPS and `ajexq` if checking the discontinued earnings surprise proxy. The prior report used release date only; preserve missing intraday timing.
- Full dated Revere relationships between the 15 issuers and the CRSP–FactSet entity mapping, or the original reviewed `edges_v1.csv` and graph exports. Include evidence for when each edge became known if testing an actionable graph model.

Exact reproduction requires authorized access to the original project exports or equivalent datasets with matching table layouts.

[WRDS CRSP CIZ macro](https://wrds-www.wharton.upenn.edu/pages/wrds-research/macros/crsp-ciztosiz-macro/), [WRDS FactSet overview](https://wrds-www.wharton.upenn.edu/pages/about/data-vendors/factset/).
