# Staples source robustness: positive retrospective sensitivity, incomplete time-matched replication

The original fixed forecasts still outperform a common external historical display on the **same 42 reports from 12 companies**. Issuer-equal normalized EPS error is **5.4118% for the unchanged forecast versus 8.0223% for MarketBeat's Fiscal.ai-sourced consensus**, a descriptive **32.54% relative reduction**. This supports continuing the limited staples paper hypothesis. Historical display vintages are not independently established before release, so this is **not** a time-matched independent replication or a demonstrated trading edge.

The [audit protocol](protocol-staples-independent-consensus-audit.md) was frozen before collecting these external tables. Original predictions, issuer EPS actuals, company membership and accounting exclusions were unchanged. The later [591-report broad screen](broad-archive-calibration-results.md) still fails; this source check neither rescues that test nor establishes a general company-correction strategy.

## What was compared

All twelve [MarketBeat earnings tables](https://www.marketbeat.com/stocks/NYSE/HSY/earnings/) identify Fiscal.ai as their earnings-data source. Each frozen report was matched by issuer, date and fiscal quarter, with explicit primary-document bridges for five date conflicts. All 42 externally reported EPS values match the original issuer-verified actuals to displayed cents. The two originally excluded COST/TGT accounting cases were not added back, and no favorable substitute provider was selected per event.

The model's absolute dollar forecast remains `original archived consensus + abs(original archived consensus) × original trailing-eight median correction`. The old correction is **not** applied to the external estimate. Both errors in this sensitivity use the absolute external consensus as denominator, uniformly, with a $0.01 minimum.

| Fixed comparator | Issuer-equal normalized EPS MAE | Dollar EPS MAE |
|---|---:|---:|
| Original fixed model prediction | 5.4118% | $0.08045 |
| External historical consensus display | 8.0223% | $0.12140 |
| Original archive consensus, normalized on the same external denominator | 8.3653% | $0.12452 |

These normalized scores are not directly interchangeable with the original 8.453%/5.500% scores, which use the original archived consensus denominator. All original forecasts and outcomes remain fixed. The external display changes one beat/miss classification: Costco's May report becomes a one-cent miss against $4.94 rather than a beat against the archive's $4.91. The external table shows 40 positive surprises out of 42, compared with 41 in the original archive. This high beat frequency still does not establish surprise-sign skill beyond an always-positive baseline.

Retrospective displays can contain later revisions, different analyst populations and different accounting definitions. Different distributors can also share upstream contributors. Matching reported actuals makes the comparison more plausible but does not resolve every consensus-definition or timestamp issue. The original pooled-bias comparison's uncertainty remains relevant; this audit does not newly establish company-specific predictive information beyond a common tendency to beat estimates.

## Date conflicts and a confirmed correction

Five quarter/date bridges were retained without nearest-date guessing:

| Issuer / fiscal quarter | Original label | External table date | Primary issuer dateline |
|---|---|---|---|
| CL Q1 2026 | April 30 | May 1 | May 1 |
| COST Q2 FY2026 | March 5 | March 11 | March 5 |
| PEP Q4 2025 | February 3 | February 2 | February 3 |
| PEP Q1 2026 | April 16 | April 15 | April 16 |
| PEP Q3 2026 | October 8 | October 7 | October 8 |

Colgate's [issuer exhibit](https://www.sec.gov/Archives/edgar/data/21665/000002166526000022/q12026pressreleasetables.htm) dates the earnings release May 1 and separately mentions an April 30 board approval. Our original history incorrectly used that earlier event date. The [Costco exhibit](https://www.sec.gov/Archives/edgar/data/909832/000090983226000025/costex9918-k3526.htm) establishes March 5 and Q2 FY2026, while PepsiCo's quarter-specific exhibits support the corresponding dated quarters. These bridges establish the quarter correspondence; they do not certify the external estimate's pre-release observation time or an exhaustive first-public-disclosure clock.

The original files remain frozen for reproducibility. A corrected history copy changes only Colgate's reported date, derived cutoff and snapshot-age fields in its two horizon rows. Both selected known snapshot commits remain unchanged. Re-running the unchanged original scoring program yields the same report membership, all forecast correction values and all model metrics in both the 42-report primary and 41-report seven-day sensitivity panels. The date fix creates no new performance gain. Current SJM paper-forecast inputs are unaffected, and its issued record was not rewritten.

## Fixed pre-release source probe

The separate hash-selected twelve-report sample was retained without replacement. Bounded searches located eight dated pre-release numerical article excerpts, two cases without qualifying pre-release articles, one same-day article whose publication timezone was not established, and one pre-release article whose accessible excerpt lacked its estimate. The latter's direct lookup returned a bot challenge, which was not bypassed.

All eight usable pre-release numerical excerpts are Zacks publications, so independent upstream analyst populations cannot be assumed. Six match the original archived estimate; two differ: an April 21 Hershey article shows $2.06 versus the later archived $2.05, and a June 11 Kroger article shows $1.58 versus the later archived $1.59. The [Keurig pre-release article](https://www.zacks.com/stock/news/2901571/keurig-dr-pepper-inc-kdp-expected-to-beat-earnings-estimates-can-the-stock-move-higher?miRedirects=1), for example, documents a $0.36 forecast before earnings; [the result-day report](https://www.zacks.com/stock/news/2906223/keurig-dr-pepper-inc-kdp-surpasses-q1-earnings-and-revenue-estimates) describes $0.37 consensus against $0.39 actual. Analysts' estimates can change between a weekly snapshot and the report. These dated-source checks do not refit independent same-horizon historical errors or establish a complete identical-information-set trial.

A prospective secondary SJM benchmark availability probe also failed: the MarketBeat upcoming-report page returned 403 and Benzinga returned 429. Neither was retried or bypassed. The main MarketBeat page's $2.22 card explicitly refers to August 26 and was not mislabeled as the upcoming November consensus. No new benchmark or forecast was issued from those failed probes.

## Evidence and reproduction

Local inputs are in `data/ecosystems/staples/bias_confirmation/independent_consensus_audit_20261119/`. Files retain all twelve public table responses, the frozen hash-selected sample, bounded search outputs, source coverage, quarter bridges, primary-date erratum and corrected history copy. Outputs are in `output/staples_independent_consensus_audit/` and `output/fresh_bias_external12_date_corrected/`.

```sh
python3 src/staples_consensus_audit.py
python3 src/audit_staples_consensus_sources.py
```

The independent auditor imports no extraction or scoring implementation. It reconstructs table fields, reported-EPS matches, fixed absolute predictions, normalized and dollar errors, source hashes, quarter bridges, sample retention and the two-row date correction. It confirms that original and date-corrected forecasts and metrics agree in both original panels. The audit passed. All 94 project tests pass. None of these technical checks establishes source vintages, profitable execution or a general analyst-beating claim.

The evidence supports paper tracking for the fixed staples cohort while preserving the broader failure. Stronger remaining checks are genuinely prospective outcomes and comparison with analysts' updated forecasts on a documented, comparable basis. A source-documented recent-estimate field may be a stronger baseline than a static consensus; establish what it means before using it. Further company/window searching on consumed outcomes is not a substitute for this evidence. The profitable-edge objective remains unachieved.
