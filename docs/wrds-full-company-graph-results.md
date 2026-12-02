# Full WRDS company graph built and independently checked

The full relationship export is now local, rather than a download waiting on sign-in. It contains **6,652,216 records** from FactSet Revere. The graph uses **727,019 stable company IDs** observed as relationship endpoints, **3,561,755 oriented supplier–customer date intervals**, and **1,592,078 distinct supplier–customer pairs across the complete history**. These are global counterparties, including private/unpriced entities, not that many exchange-traded stocks.

The separate historical company export has 4,351,347 records for 818,086 company IDs. Its union with relationship counterparties supplies **818,087 company IDs**, including **91,068 with no observed relationship in the export**. One relationship counterparty lacks a matching historical-company record and remains explicitly flagged. IDs with no observed edge remain identifiable rather than being dropped. Their missing edges do not prove economic isolation. Both exports retain their original fields and hashes under `data/acquired/wrds_graph_20261125/`; licensed output remains local.

## What the graph preserves

Nodes use Revere company IDs. Tickers and names are metadata, not identity keys. Customer records are oriented source → target; Supplier records target → source. Reciprocal/repeated claims for the same ordered pair and date interval support one supply interval. Competitor and partner records remain separate typed relationships; they do not create extra supply weight. Reported revenue percentages and estimated flags stay in raw claims and are not fabricated or averaged into an observed exposure.

There are 6,629,574 distinct claim/version keys; 22 self-relationship versions are quarantined, with their raw records preserved. All 2,571,634 zero-day raw versions remain visible. [WRDS documentation](https://wrds-www.wharton.upenn.edu/pages/support/manuals-and-overviews/factset/revere/wrds-overview-factset-revere/) explains that equal-start/end records represent termination records, that active records use year 4000 as an end sentinel, and that historical identifier tables differ from the current-company table. Strict-interior snapshots avoid treating termination records as active links. Those are vendor-record snapshots, not independently certified first-public-disclosure timestamps.

The 2025 year-end strict-interior snapshot has 552,311 distinct supply pairs. Snapshot counts are provided for all 23 years from 2003 through 2025; full-history pair counts must not be described as one simultaneously active graph.

## Independent checks

The independent auditor parses every original CSV row with the standard library, deduplicates claims/edges separately in SQLite, and compares every sorted supply interval against the DuckDB build. It reproduces all 727,019 relationship-node IDs, all 3,561,755 supply intervals, the 1,592,078 all-history pairs and all 23 snapshot counts. The audit passes. A tested empty-year counting correction is recorded with the original source/manifest preserved; it changes none of the actual 23 snapshot counts.

Private artifacts are `output/wrds_full_company_graph/company_graph.duckdb`, `manifest.json` and `independent_audit.json`. The expanded node-universe Parquet and its independently checked manifest sit alongside them. Historical company identifiers were acquired separately to support dated price mappings; the raw relationship query's repeated current ticker columns are not used as historical identifiers.

## What this means for the strategy

The graph is a data foundation, not evidence of profit. The [new customer-momentum test](protocol-wrds-customer-momentum.md) freezes a delayed, industry-controlled long-only strategy and four benchmarks before the full stock-return request. Its [calendar/identity correction](protocol-wrds-customer-momentum-identity-erratum.md) is preserved transparently. A separate source reconstruction verifies every historical mapping, supplier signal, rank and weight for the 252-month formation panel.

The [account/source status](wrds-customer-momentum-status.md) still has unresolved corporate-action/closing observations. No GNN or profitable trading edge is established by the completed graph build.
