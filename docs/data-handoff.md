# Data handoff

Provide the original exports if available. Keep the raw files and their retrieval date, source table, filters, and checksum together. Use UTF-8 CSV and ISO dates (`YYYY-MM-DD`) for the analysis inputs.

| File to provide | Fields accepted by the project | Coverage |
|---|---|---|
| `crsp.csv` | `date,permno,ret` | Daily decimal total returns from CRSP CIZ `crsp.dsf_v2` for the securities in the local identifier map plus SPY (84398). The corresponding date and return fields are `DlyCalDt` and `DlyRet`. Request January 2016 through February 2026 to cover the original lookback and allow 21 sessions of follow-through after late December 2025 announcements. |
| `fundq.csv` | `gvkey,rdq` | Compustat quarterly announcement dates from `comp.fundq` for the mapped GVKEYs. Include the original study period and retain fiscal period identifiers in the raw export to check duplicate or revised releases. The adapter reads the reported date and emits `time=RDQ`. |
| `id_map.csv` | `ticker,permno,gvkey` | Historical CRSP and Compustat identifier mappings for the 15 tickers in `data/universe.csv`. Preserve leading zeroes and retain source link dates for review. |
| `nvda_revere.csv` | `start_,end_,rel_type,source_name,source_ticker,target_name,target_ticker,revenue_percent` | NVIDIA-centered FactSet Revere export used by the normalization step. |
| `edges.csv` | `supplier,customer,start_date,end_date,available_date` | Supply and customer relationships across the entire 15-company universe, including the history needed to determine which pre-existing links were active at the start of 2018. Leave `end_date` blank for an open interval. |

The supplied filename can differ if passed explicitly on the command line. The CRSP adapter expects normalized header names and decimal returns such as `0.02` for 2%. Check SPY dates against the U.S. exchange calendar and investigate firm coverage gaps before evaluation. Keep the 2016–2025 source event count separate from the 2018–2025 analysis sample.

For the date-only run, place the four vendor input CSVs under `data/raw/`, then run `python3 run.py --edges /path/to/edges.csv --output output/rdq`. Select a new or empty output directory. Use `python3 run.py --help` to see the source path options.

For the graph, supply the team's original `edges_v1.csv` and reviewed `graph_supply.csv`, or all dated preferred Revere records for relationships among the 15 issuers. Keep the raw entity identifiers or the reviewed issuer-to-security mapping, vendor direction and type, and source citation. In the normalized CSV, `supplier` and `customer` are the study tickers. The Revere CUSTOMER direction is source → target. A SUPPLIER record reverses that orientation. Keep manufacturing and competitor records in their respective raw exports. The current supply analysis consumes supply and customer edges.

For a historical announcement-date reconstruction, retain blank availability dates where evidence is missing and use the exploratory option. For a point-in-time forecast, fill `available_date` with the first known date supported by a timestamped filing, press release, or historical vendor snapshot. Retain document references, timestamps when available, and the evidence for when a termination or correction became known. If source or termination timing is ambiguous within a day, use conservative date alignment or supply a historical snapshot. Relationship effective dates and fiscal-period end dates cannot establish disclosure timing on their own. Audit time coverage across all 15 issuers before treating a missing relationship as unlinked.

For a timestamp-based forecast, provide `events.csv` with `ticker,date,time`, where `time` is `BMO` or `AMC` verified in the U.S. market timezone. Retain links or references to the underlying timestamps. The Compustat `rdq` export supports the date-only run.

The recovered NVIDIA file and the public relationship graph are available for exploratory runs once the returns and announcement dates arrive. Build the latter with `python3 src/build_public_graph.py`, then pass `data/public_graph/supply_edges.csv` to `--edges`. Its disclosures cover all 15 issuers, with incomplete pair and historical coverage. Reproducing the original study still requires its complete historical relationship extract.

[WRDS CIZ macro](https://wrds-www.wharton.upenn.edu/pages/wrds-research/macros/crsp-ciztosiz-macro/), [WRDS FactSet overview](https://wrds-www.wharton.upenn.edu/pages/about/data-vendors/factset/).
