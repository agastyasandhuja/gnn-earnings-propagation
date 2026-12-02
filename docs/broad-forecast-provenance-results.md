# Broader earnings forecast data: timing audit passed, performance untested

The fixed source-quality sample now has matching pre-release archived consensus observations for **24 reports across 21 companies**, aged **1–9 calendar days** at the dated issuer releases. Separately, the original September 29, 2024 forward snapshot contains **200 Current/Next Quarter observations for all 100 fixed companies**, with no missing consensus or query errors. These counts establish data coverage, not forecast accuracy or profitability.

The 24 records were previously inspected for issuer/EPS quality and outcomes; they are not a new unexposed performance holdout. Selection remains unchanged. Consensus observations come from commits whose metadata timestamps strictly precede New York midnight at the start of each dated release. The exact vendor target quarter must match. Duplicate latest matches remain ambiguous rather than silently deduplicated.

The first implementation missed one McCormick record because it required the company's observation date to equal the global update date. The same March 24, 2025 commit actually contains March 23 observations. The [documented correction](broad-forecast-provenance-lookup-correction.md) applies the same per-company date lookup to all 24 records, retaining the original commit, quarter and 14-day limit. Original first-pass output and query caches are preserved.

## Why estimate provenance matters

Twenty matched consensus values equal the estimates later stored with the first complete earnings-history rows. Four differ:

| Company | Vendor period end | Pre-release snapshot minus later history estimate |
|---|---|---:|
| NBIX | 2024-12-31 | +$0.02 |
| MKC | 2025-11-30 | +$0.01 |
| EVGO | 2024-09-30 | −$0.05 |
| PGR | 2025-06-30 | −$0.13 |

These are vintage/source comparisons. They do not establish actual analyst revisions, which could require consistent horizons and definitions. A history-table estimate must not be assumed to have been available before earnings solely because it sits beside an actual EPS value.

## What remains before testing the correction broadly

The existing last-eight-median correction needs at least four completed, comparable **fresh pre-release** historical errors per company. This audit supplies selected snapshots and baseline forward coverage, not that complete training history. Accounting-basis bridges remain incomplete for the broader sample. The baseline's longer-horizon observations cannot silently replace fresh-release history.

Archive commit metadata does not independently prove public push time. Issuer datelines do not exhaustively rule out earlier preliminary disclosures. The original vendor's analyst population and consensus definition are not fully documented. Recover same-horizon prior snapshots, verify adjusted EPS bases and release ordering, then freeze a separate broader performance protocol. Preserve the original 35% small-sample EPS error reduction as an encouraging result rather than an established universal analyst advantage. No new forecast loss, stock return or profitable edge was evaluated here.

## Reproduction and audit

`python3 src/broad_forecast_provenance.py dates` reconstructs the primary-source date ledger. `python3 src/broad_forecast_provenance.py acquire` uses bounded read-only public archive queries. `python3 src/audit_broad_forecast_provenance.py` independently checks cached query hashes and results, fixed sample identity, commit selection, release cutoffs, latest exact-quarter observations, primary dateline evidence, vintage differences and all baseline rows. It imports no acquisition/selection implementation. The independent audit passed; all **91 project tests** passed.

Local evidence is in `data/acquired/broad_forecast_provenance_20261119/`, including `independent_audit.json` and SHA256 hashes. The unchanged [original protocol](protocol-broad-forecast-provenance.md) and separate lookup clarification preserve chronology. No broker action or external message occurred.
