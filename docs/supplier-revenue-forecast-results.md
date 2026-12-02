# Customer operating information worsens this revenue forecast

The fixed supplier-revenue experiment fails its numerical candidate screen. Adding Walmart's operating information increases error relative to the own-information model in both evaluation years. It also trails the median correction and the later analyst benchmark. This supplies no basis for promoting the model into a forecasting product or trading strategy.

The accounting-scope gate remains unresolved, so the analyst comparison below is a **conditional source-matched development diagnostic**, not a certified estimate of general analyst superiority. A negative diagnostic does not justify tuning the same panel until it turns positive.

## Fixed forecasts and results

The models train once on **81 source-available reports before January 1, 2025**, using the previously selected six Walmart suppliers. They generate all **42 intended evaluation forecasts** after seven Walmart announcements in 2025–2026. The own model uses historical supplier correction, latest verified own revenue growth, analyst-implied growth and source age. The augmented model adds only Walmart U.S. comparable sales, inventory growth and gross-margin-rate change. Features, penalty10, transformations, clipping, coverage and inference were fixed in the [protocol](protocol-supplier-revenue-forecast.md) before the first real fit.

Errors are issuer-equal mean absolute revenue errors divided by the **same original pre-Walmart revenue consensus**. They are percentage errors in quarterly sales, not EPS errors or stock returns.

| Full evaluation, 42 reports | Normalized revenue MAE |
| --- | ---: |
| Pre-Walmart analyst consensus unchanged | 1.7854% |
| Historical supplier median correction | 1.9375% |
| Own-information ridge | 1.8133% |
| Own information plus Walmart operating fields | **2.0644%** |

The customer model has **13.85% more error** than the own-information model and **6.55% more error** than the median rule. The customer term worsens error in 2025 and 2026 separately; all three fixed paired numerical screens fail.

| Same 40 reports with a fresh later benchmark | Normalized revenue MAE |
| --- | ---: |
| Original pre-Walmart consensus | 1.7723% |
| Own-information ridge | 1.7885% |
| Customer-information model | **2.0843%** |
| Later pre-supplier-report analyst consensus | **1.4685%** |

The customer model has **41.94% more error** than later consensus on that identical subset. The later estimate is also more accurate than the earlier estimate. This is consistent with the practical importance of updated expectations; it does not show that Walmart's announcement caused those revisions, that every analyst updated, or that the captured archive is the latest estimate available anywhere. The two missing later benchmarks remain explicit. All 42 model forecasts are retained.

The paired MAE improvements are negative: −0.2511 percentage points versus own information, −0.1269 points versus the median rule, and −0.6159 points versus later consensus. The fixed one-sided 98.3333% lower bounds are also negative. With seven event groups, two years, overlapping information and previously inspected historical outcomes, these bootstraps are descriptive development checks rather than generalization proof or a correction for project-wide searching.

## Original-source revenue recovery and verification

The completed panel has **132 unique original-source quarterly revenue amounts**: 98 matched first-original-10-Q USD facts and 34 recovered original quarterly-release figures. The release parser preserves its first 24-success/10-failure version. The separately frozen correction handles preceding unit captions, zero-width table separators and a `(Loss)` earnings heading, recovering all 34 without changing any quarter or selecting by forecast error. Every recovered current-quarter amount and its unit scaling was checked against the statement context. One Campbell amount is a documented native issuer HTML transcription corroborated by PDF text; direct-download failures and unavailable visual output are retained, with no false visual-verification claim. [Parser correction and limitations](supplier-revenue-release-parser-correction.md).

An independent audit imports no forecast implementation. It reconstructs all **861 feature values** using SQL and source clocks, refits **24 coefficients** using NumPy augmented least squares rather than the production normal-equation solver, and reproduces **168 model predictions**, all full/matched errors and all three 5,000-draw bootstrap comparisons. Maximum prediction disagreement is 3.3e−17. A poisoned-future-label test confirms that current/future target amounts cannot enter earlier features. The regression transformations stay frozen during prediction.

The [source assembly](supplier-revenue-source-assembly-results.md) and [first-report correction](supplier-revenue-target-selection-correction.md) remain preserved. No source error, missing benchmark or later report was substituted to improve results. Original EPS forecasts, original GAAP forecasts and earlier trading accounts remain unchanged.

## Interpretation

This simple customer-data extension adds noise in the tested cohort. Reported sales avoid the particular EPS tax-adjustment problem, but changing the target to revenue did not rescue this model. Analyst forecasts already contain substantial useful information; a successful graph model must improve on that information, not just on a weak prior-year baseline.

Keep the current specification and negative result frozen. Do not change regularization, reverse signals, drop suppliers or select a favorable reporting window from these outcomes. Any distinct economic hypothesis needs a separately specified test and fresh validation. The original profitable-edge goal remains unmet.

Artifacts: `output/supplier_revenue_forecast_v1/` contains frozen coefficients/training inputs, all predictions, scores and `independent_audit.json`. `data/acquired/supplier_revenue_forecast_20261128/pre_fit_freeze.json` records the original protocol/code/input hashes. `output/supplier_quarterly_revenue_release_bridge_v2/` contains the full 132-label panel and release-source audit. These are local research artifacts; no orders or external messages were sent.
