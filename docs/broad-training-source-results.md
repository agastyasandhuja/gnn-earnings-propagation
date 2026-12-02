# Historical source recovery: 110 earnings exhibits and 15 prior snapshots

The fixed 168-record document-review queue now has **110 readable earnings exhibits from 18 companies**, with their corresponding primary forms, saved as public browsing-response excerpts. These are source excerpts, not full original HTML. They do not by themselves certify accounting equivalence or create verified model-training labels.

There were 111 unique, noncolliding Item 2.02 filing candidates. One direct SEC download probe returned HTTP 403. Public browsing retrieved 110 readable forms; NBIX's December 2022 quarter form returned HTTP 429 and remains recorded without retry or replacement. All 110 readable forms supplied a unique earnings/press-release exhibit link, and all 110 exhibit responses were readable. The 57 queue records without a unique, noncolliding filing candidate remain unresolved. Missing candidates are not evidence that an issuer never released results.

## First two fixed QA issuers: actual-value and timing checks

The first two companies in the existing fixed QA ordering are NBIX and TT. Their available prior-quarter exhibits yield **15 manually checked actual EPS/dateline records**: seven NBIX quarters and eight TT quarters. The unavailable NBIX quarter remains visible.

- All seven checked Neurocrine actuals match the issuer's **GAAP diluted EPS**. They must not be silently relabeled as issuer non-GAAP EPS. The September 2024 example is GAAP $1.24 versus non-GAAP $1.81 in the [issuer release](https://www.sec.gov/Archives/edgar/data/914475/000091447524000210/q3-2024xearningsrelease.htm). Numeric consistency within these seven reports does not independently establish the consensus definition.
- All eight checked Trane actuals match **adjusted continuing EPS**, including $1.82 for December 2022 and $3.37 for September 2024. The [2022 fourth-quarter release](https://www.sec.gov/Archives/edgar/data/1466258/000146625823000005/exhibit991-q42022earningsr.htm) separately identifies GAAP continuing EPS of $1.91, while the [2024 third-quarter release](https://www.sec.gov/Archives/edgar/data/1466258/000146625824000242/exhibit991-q32024earningsr.htm) separately reports GAAP $3.43. Choosing the correct current-quarter metric is necessary; annual and prior-quarter columns cannot be substituted.

Matching archived consensus observations were recovered for **all 15 records**, with observation ages **2–4 calendar days** at release. Each selected commit's metadata timestamp precedes New York midnight at the start of the dated release. Exact vendor quarter matching is retained.

Two older global commit-log requests timed out. The source metadata union therefore reuses 108 previously captured consensus-commit records alongside the existing 1,000-row broad log. It identifies the latest eligible **known captured** commit; exhaustive older latest-commit discovery remains unverified. The frozen union carries hashes of both source files. Public push time is also not independently established by commit metadata.

One NBIX September 2023 date-range request timed out. The original output and failed query are preserved. A separate fallback checks the identical commit and company using exact observation dates, descending from release-minus-one day through at most release-minus-fourteen. It stops at the latest exact-quarter match, retains ambiguity, and stops on any unresolved newer query rather than pretending that query returned no rows. This recovered the October 29 snapshot after confirming the newer October 30 date had no target row. It changes query execution, not the issuer, target, freshness limit or model.

## What this enables, and what remains

**November 28 follow-up:** a separate [public provider-pair review](public-provider-pair-review-results.md) retained the same 15 NBIX/TT source records. Nine actual/consensus pairs have matching anchors in cached provider-authored search excerpts, one exploratory pair was manually transcribed, and five remain unresolved. Direct page retrieval was restricted. These are additional numerical source checks, not new accounting-basis/training approvals or a performance test; the original flags and snapshots below remain unchanged.

A subsequent source-only review checked eight Mastercard and eight McCormick prior-quarter actuals against their current-quarter adjusted EPS statements. All 16 numeric values match the archive, bringing checked actual-metric matches to 31 across four companies. These additional rows are in `additional_actual_numeric_review.json` and covered by the independent source audit. Their release-date, consensus-definition and training-eligibility flags remain unresolved; the 15 matched fresh snapshots described above still refer specifically to NBIX and TT.

These records now support primary-document review without repeatedly fetching the underlying sources. There are **zero newly certified model-training records** in this stage: consensus accounting equivalence and exhaustive first-public-release checks remain open, and older latest-commit coverage is qualified. The existing adjusted/core-EPS forecast protocol must not be silently changed to a mixed target because an archived actual matches GAAP for one company and adjusted EPS for another.

Continue the remaining fiscal-period, actual-metric, release and consensus-basis bridges. A later broader provider-specific diagnostic would need an explicitly separate protocol and would not become confirmation of the original adjusted/core-EPS result. Do not select companies, discard numeric disagreements, or substitute definitions based on whether the correction improves. No EPS error, new correction prediction, stock return or trading edge was scored here.

## Local reproduction and independent checks

Local evidence resides in `data/acquired/broad_forecast_history_20261119/`:

- `primary_source_manifest.json` and `primary_documents/{forms,exhibits}_batch_*.json`: source URLs, browsing responses, failures and SHA256 hashes.
- `first_two_actual_review.json`: the 15 checked issuer actual metrics, datelines, evidence lines and unresolved eligibility flags.
- `known_forecast_commit_union.json`: captured metadata and source hashes, with explicit completeness limits.
- `first_two_training_snapshot_freeze.json`, `first_two_training_snapshots.json`, and `first_two_training_snapshots_exact_fallback.json`: frozen inputs, first-pass results and separate fallback outputs.
- `primary_training_source_audit.json`: independent source-cache, actual-value and timing checks.

Run `python3 src/acquire_broad_training_snapshots.py acquire` for the fixed reviewed records and `python3 src/acquire_broad_training_snapshots.py resolve-query-errors` for the documented query fallback. Frozen artifacts refuse inconsistent overwrites. Browser responses remain acquired sources rather than programmatically invented report content.

`python3 src/audit_broad_training_sources.py` imports no acquisition or selection implementation. It checks all cache hashes, the 111-record form queue and retained failure, all 110 exhibit/filing accession links, the 15 numeric actual matches, snapshot query caches, fresh exact-quarter selection and release-day cutoffs. It confirms that unresolved training-eligibility flags remain false. The audit passed. Project tests and source checks establish implementation behavior; they do not establish a profitable strategy.
