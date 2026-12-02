# Adjusted operating forecast: no demonstrated analyst advantage

The separate issuer-normalized adjusted-EPS model improves on repeating prior-year adjusted earnings, but loses to analyst consensus across all five completed decision-window comparisons. Mean absolute EPS error is **0.1607 versus 0.1200 for analysts**, about **34% higher**. The fixed five historical cases are consumed development history. There is no new profitable-edge result.

| Fiscal Q1 | Adjusted actual | Model | Model absolute error | Prior-year adjusted baseline error | Archived decision-window consensus | Consensus absolute error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FY2022 | 2.97 | 2.6524 | 0.3176 | 0.68 | 2.59 | 0.38 |
| FY2023 | 3.10 | 3.2696 | 0.1696 | 0.13 | 3.15 | 0.05 |
| FY2024 | 3.48 | 3.4728 | 0.0072 | 0.38 | 3.44 | 0.04 |
| FY2025 | 3.82 | 3.5935 | 0.2265 | 0.34 | 3.79 | 0.03 |
| FY2026 | 4.34 | 4.2572 | 0.0828 | 0.52 | 4.24 | 0.10 |

Across all five cases, mean absolute EPS error is **0.1607**, compared with **0.4100** for the weak prior-year baseline. The model is closer than analysts in three individual cases, but those small gains do not offset its larger misses. Initial scoring used three recovered comparisons and remains preserved in `results.json`; the final five-case comparison is a separate `completed_five_case_analyst_comparison.json`. All five predictions are unchanged.

The two remaining source queries were completed after prediction freezing. FY2026 consensus is 4.24 in the November 23, 2025 snapshot. FY2023 consensus is 3.15 in the November 20, 2022 snapshot, recovered through previously cached commit metadata after a server deadline prevented fresh metadata discovery. The cached metadata is not proof of exhaustive latest-commit discovery. All five source observations are within the fixed seven-day window, precede the decision date and carry the expected prior-year adjusted EPS, corroborating accounting compatibility. None was replaced with a release-time consensus.

The accounting correction matters for the pending forecast. The separately locked FY2027 Q1 issuer-normalized adjusted prediction is **4.8088715073**. The original GAAP forecast remains **4.9883628233**. These are different targets: removing the known prior-year tax benefit reduces the recurring-earnings forecast. The previously captured MarketBeat 4.92 and Earnings Whispers 4.89 estimates remain context only because their exact accounting compatibility is unresolved. This is neither an actionable short signal nor evidence that the original GAAP forecast predicted an analyst beat.

The [fixed adjusted-model protocol](protocol-costco-adjusted-operating-nowcast.md) retains the original sales, fees, margin, share and NCI assumptions. Only the prior-known seasonal tax benefits and the two identified operating charges are normalized. COVID wages remain operating costs. The after-tax charges use rounded EPS disclosures multiplied by original shares, so adjusted financial inputs are approximations rather than exact vendor statements. No target-quarter adjustment is read during prediction.

Predictions were frozen before the scoring program loaded development targets. Original GAAP and median-correction forecasts were preserved. An independent Fraction calculation, importing no production predictor, reproduces all six forecasts and 90 components; the largest discrepancy is 3.3e−45. Availability checks and ledger verification pass, along with eight focused tests and all 300 project tests. These establish arithmetic and software consistency, not forecast skill or returns.

Artifacts are in `output/costco_adjusted_operating_nowcast_v1/`; source normalization, protocol/code/input freeze, additional-consensus acquisition attempts and the completion receipt are in `data/acquired/costco_adjusted_nowcast_20261128/`. The earlier [fiscal-quarter reconciliation](costco-eps-quarter-reconciliation.md) supplies the corrected FY2024 Q1 actual of 3.48. The wrong-quarter archive value of 3.71 is never scored here.

The completed comparison rejects promoting this prototype as an analyst-beating model or trading signal. Preserve the pending prediction as a test of the fixed rule; do not tune it to repair the five historical outcomes. Any later accuracy claim still requires fresh observations, broader company coverage and identical analyst/model targets; any trading claim requires returns achievable after execution costs.
