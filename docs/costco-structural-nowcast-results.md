# Mechanical operating forecast: useful development result, unvalidated against analysts

The fixed parameter-free Costco prototype improves on repeating the prior year’s first-quarter GAAP EPS in five consumed historical cases. Mean absolute EPS error is$0.1473 versus$0.3760 for that weak seasonal baseline. This is one company and five previously inspected outcomes, not a fresh holdout, general analyst-beating evidence or a profitable strategy.

| Fiscal Q1 | Model GAAP EPS | Issuer GAAP actual | Prior-year seasonal EPS | Model absolute error | Seasonal absolute error |
| --- | ---: | ---: | ---: | ---: | ---: |
| FY2022 | $3.0293 | $2.98 | $2.62 | $0.0493 | $0.36 |
| FY2023 | $3.2744 | $3.07 | $2.98 | $0.2044 | $0.09 |
| FY2024 | $3.4492 | $3.58 | $3.07 | $0.1308 | $0.51 |
| FY2025 | $3.6958 | $4.04 | $3.58 | $0.3442 | $0.46 |
| FY2026 | $4.5080 | $4.50 | $4.04 | $0.0080 | $0.46 |

The model is closer than the seasonal baseline in four of five cases. It has no fitted coefficients: it projects sales from the observed matched partial-period growth, projects membership fees from latest per-week fee growth, carries prior-year seasonal retail margins and effective taxes, carries latest nonoperating income/NCI per week and holds shares at their latest observed level. It neither removes favorable special items nor changes equations after the diagnostic. All assumptions are fixed in the [model protocol](protocol-costco-structural-nowcast.md).

## Separately locked future observation

The FY2027Q1 reported-GAAP EPS prediction is$4.9883628233. Its operating-information cutoff is November27,2026, and its actual issuance timestamp is November28 at07:11:07UTC; it is not backdated to the simulated cutoff. The scheduled report remains December10. This is a new GAAP operating-model record, separate from the earlier $4.9671 recurring/provider-native correction record. Those potentially different targets must not be silently pooled or scored against whichever actual looks favorable.

The current captured MarketBeat consensus is$4.92 and Earnings Whispers consensus$4.89, but target comparability remains pending. No future actual was requested or scored. Existing primary, secondary benchmark and source-transfer ledgers remain unchanged. The original median model was not replaced with this prototype.

## Analyst comparison is not yet assessable

The first broad historical snapshot queries returned server deadline errors with partial rows. Every such response remains failed and unusable. Adding the prespecified seven-day decision-date observation window recovered three complete pre-decision snapshots, without changing the company, quarter, provider or model. Two cases remain without complete corrected retrieval. No partial row was used to compute an analyst-comparison loss.

The stronger obstacle is the target: the local archive’s reported EPS differs from the original issuer GAAP value in every one of the five candidate-matched standardized quarter keys. These differences can reflect EPS definitions, fiscal-period mapping, adjustments or revisions; the current evidence does not certify a universal cause.

| Fiscal Q1 | Issuer GAAP EPS | Archive reported EPS | Archive minus issuer |
| --- | ---: | ---: | ---: |
| FY2022 | $2.98 | $2.97 | -0.01 |
| FY2023 | $3.07 | $3.10 | +0.03 |
| FY2024 | $3.58 | $3.71 | +0.13 |
| FY2025 | $4.04 | $3.82 | -0.22 |
| FY2026 | $4.50 | $4.34 | -0.16 |

For FY2025 andFY2026, the differences equal disclosed stock-compensation tax benefits; earlier differences require explicit item/quarter/vintage bridges rather than an assumption that all numbers share a basis. No analyst EPS-loss calculation is approved for these five cases. A numerical advantage obtained by treating the archive consensus as GAAP would not establish analyst-beating forecasting. The FY2024 discrepancy especially requires source lineage/fiscal-period investigation.

## Source and implementation checks

The [financial-source panel](costco-quarterly-operating-panel-results.md) independently reproduces23 original current-quarter statements and82 separately labeled financial columns. An additional older seasonal input is explicitly recovered and bridged to original prior-known money totals. The predictor filters source availability before reading financial values. Tests guard future-target access, fiscal-week normalization, units and publication ordering; all296 project tests pass.

An independent exact-rational calculation imports no production prediction helper. It reconstructs all six predictions,90 components, five development errors, source choices and local forward-ledger anchors. Its largest component discrepancy from the50-digit Decimal implementation is3.3e-45, reflecting rounding. This proves arithmetic agreement under the assumptions, not financial predictability or the correctness of unresolved analyst definitions.

Artifacts: `output/costco_structural_nowcast_v1/` contains frozen predictions, the forward ledger/anchors, development results, the independent replay and the analyst-target alignment record. Input freezes and retained public-query successes/failures are under `data/acquired/costco_structural_nowcast_20261128/`.

Next resolve the provider-quarter/accounting lineage before an analyst comparison. Preserve this development result and its equations; do not tune the model to the mismatched archive targets, delete difficult years or call a weak-baseline win a working investment strategy. The original profitable-edge goal remains unmet.
