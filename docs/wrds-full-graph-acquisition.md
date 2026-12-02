# Full relationship-history acquisition

Authenticated UMass WRDS access permits FactSet Revere Relationships. Query **11951808** successfully completed on November 25, 2026, returning **6,652,216 rows** and a compressed result reported as **221.2 MiB**. This is a full-database relationship-history export, not millions of distinct directed economic edges or proof of a working strategy.

The verified server request uses library `revere`, file `wrds_relationship`, search-entire-database method 3, all 16 relationship-type choices and all 33 available fields. The month-based form expands the requested April 2003–November 2026 interval to April 1, 2003–November 30, 2026. The dictionary reports its most recent update as November 21, 2026, weekly updates, and start-date coverage beginning April 3, 2003 with a year-4000 sentinel. Export fields preserve both Revere company IDs, counterpart names and security identifiers, relation ID/type, revenue exposure flags/percentages, keywords and start/end dates.

The [completed query](https://wrds-www.wharton.upenn.edu/query-manager/query/11951808/) exposes output document 29907714 and SQL document 29907715. The first gzip download failed and the SQL download timed out; subsequent browser checks encountered automatic-review timeouts and an expired sign-in. After access returned, the original completed gzip export was downloaded and independently verified locally without resubmitting the query. The generated SQL attachment was subsequently found in Downloads, copied and hashed in the project, and its verified duplicate removed. It confirms the complete interval-overlap query and the same 16 relationship types; the SQL was read, not executed. Server parameters and raw schema/counts were also verified directly. See [completed graph results](wrds-full-company-graph-results.md).

The official methodology guide was successfully saved locally under `data/acquired/wrds_graph_20261125/`. This folder also contains the acquisition status. Any subsequent export must be verified there before removing its byte-identical Downloads duplicate.

## Requirements before graph-based inference

The guide defines a Customer record as the source selling to the target, and a Supplier record as the source purchasing from the target. Direct and reverse relationships are both captured, and several partner types are deliberately duplicated as customer/supplier relationships. Preserve raw claims and types; normalize supply flow as supplier → customer without double-counting reverse or partner records. Use company IDs for nodes rather than merging firms with matching tickers. Determine whether repeated relation IDs reflect intervals, identifiers or other joins before deduplication.

The guide describes historical feed records as point-in-time data, but this does not by itself certify that the WRDS `start_` field is the earliest public disclosure time or that all exported ticker mappings are historically effective. Confirm those semantics before forming causal signals. Preserve intervals and missing/sentinel dates explicitly, account for revisions and expired relationships, and never use a current full-history graph as if every edge were known in an earlier year. Revenue percentages are selectively disclosed; missing exposure must not be replaced with a fabricated observed weight.

Once local count/schema/hash checks pass, build the complete typed temporal company graph and independently verify edge orientation, reciprocal deduplication, interval eligibility and mappings. Then preregister a comparison of connected-company information against own-company and sector controls on a broader cohort, with chronological inputs and costs. This data acquisition does not yet supply timestamp-matched analyst estimates or establish any new correlation, forecast gain or trade return.


## Local legacy-source preflight and current access

The recovered NVIDIA-scoped CSV contains 3,989 records, including 211 exact duplicate rows. Its eight-column schema has neither source nor target Revere company IDs. Of its 2,558 customer/supplier claim rows, 665 have a blank endpoint ticker; those blanks represent 164 distinct side/name combinations and cannot be merged into one company. This source cannot substitute for the requested full-universe company-ID export. The local preflight JSON preserves its source hash, schema and counts without asserting a causal historical graph or a trading result.

On the subsequent live access check, a fresh tab for the completed query redirected to WRDS sign-in. The authentication page was handed back to the user. Browser work is waiting for the user to finish and return control; no new query or credential extraction was attempted.


## Subsequent completion

Authenticated retrieval succeeded. The 231,945,924-byte relationship gzip has SHA256 `4876ca7cf37eb5e66a751614f5b9d4efb93ee634d48a57d86ccece3806626e1e`; all 6,652,216 rows and complete gzip integrity are verified. The separate historical-company query 11955520 supplies 4,351,347 rows; its server payload explicitly uses `wrds_company_hist`. The full typed temporal graph and all 23 strict-interior snapshots pass an independent original-CSV/SQLite reconstruction. Project copies remain local and their Downloads duplicates were removed after hash checks. No authentication handoff remains pending.
