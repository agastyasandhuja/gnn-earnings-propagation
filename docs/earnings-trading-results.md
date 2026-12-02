# 2026 earnings-price test

The predeclared price tests did **not** establish a working trading strategy. The primary EPS-calibration signal failed to beat the always-long benchmark after costs. The secondary post-announcement rule lost money on this sample, although it lost less than its comparators; its intervals include zero.

The primary model was trained once on 107 eligible 2021–25 events: an intercept and slope predict the stock's day 0–1 return minus SPY from the prior, pre-entry trailing-eight EPS-bias estimate. The 2026 test had 29 eligible events across ten issuers and four quarters. A verified release time, a public schedule known before entry, a pre-entry analyst snapshot, and complete daily prices were required. The primary enters at the close before the first reaction session and exits at the following session's close. The secondary uses realized EPS surprise minus the prior median, enters after the first reaction session, and exits 20 sessions later; 24 events across ten issuers and three quarters had complete windows before the cutoff. Rules were frozen before 2026 price-reaction inspection; 2026 EPS outcomes and the cohort had already been examined, so this was not a pristine research holdout.

The table reports **net P&L as a percentage of initial portfolio capital** from January 2 through November 19, 2026, with 10 bps charged per side per stock and hedge leg. Twelve fixed issuer slots each use at most 1/12 of initial gross notional when opened, split equally between stock and opposite SPY; unused slots stay in cash. Fixed entry and exit notional costs are a declared approximation, not full transaction-cost accounting.

| Test and rule | Events | Net P&L |
|---|---:|---:|
| Primary: fitted EPS-calibration sign | 29 | +0.014% |
| Primary: training-mean sign, always short stock / long SPY | 29 | −3.286% |
| Primary: always long stock / short SPY | 29 | +2.319% |
| Secondary: calibrated EPS-surprise sign | 24 | −0.471% |
| Secondary: raw EPS-surprise sign | 24 | −2.604% |
| Secondary: always long stock / short SPY | 24 | −2.346% |

The primary fitted rule's company-equal event advantage over always-long was −0.760 percentage points per dollar gross exposure, with a four-quarter block-bootstrap interval of [−2.171, +0.447] points. The secondary rule's paired intervals against both comparators include zero, with only three quarter blocks; these intervals are descriptive and unreliable. Gross, zero-cost and 25-bps outcomes, actual-exit-notional cost sensitivity, event keys and daily P&L are in [the corrected results](../output/earnings_strategy_2026_final/results.json), [trades](../output/earnings_strategy_2026_final/trades.csv) and [daily ledger](../output/earnings_strategy_2026_final/daily.csv).

An initial evaluator incorrectly used the fitted regression intercept as the intercept-only benchmark. The frozen protocol specified the separate training-sample mean, which had the opposite sign; the evaluator was corrected and its earlier outputs are superseded. The fixed primary and secondary positions did not change. Forecast/model keys and protocol were frozen before opening 2026 price outcomes; the post-inspection implementation correction is disclosed. A current sample cannot establish future performance. Yahoo adjusted close is a total-return approximation, and the fixed-slot simulation does not model borrow availability or fees, financing, taxes, market impact, execution at an exact closing price, or forced liquidation. The maximum **initial** gross slot budget is 100%; marked-to-market notional can drift. No orders were placed.
