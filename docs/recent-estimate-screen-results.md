# Recent estimate column: no forecast advantage established

The [fixed literal-field screen](protocol-recent-estimate-screen.md) fails. On **365 reports across 80 companies and eight quarters**, using the archive's `recent` value directly as the EPS forecast gives **34.34% issuer-equal normalized error**, compared with **29.69% for ordinary consensus** on the identical reports. The fixed source-date sensitivity also fails. This does not support promoting this archived field into a forecasting or trading strategy.

## Source meaning and limits

The historical [Zacks Consensus FAQ hosted by WRDS](https://wrds-www.wharton.upenn.edu/documents/1822/Zacks_Consensus_FAQ.pdf) describes Most Recent Consensus as an average of the most recent 25% of analyst forecasts. It separately describes accuracy-weighted estimates. The provider's [Earnings ESP explanation](https://www.zacks.com/media-room/estimates/estimates_reports.php?valtype=allcoest) concerns a Most Accurate Estimate comparison, which is a distinct concept.

The archive's exact mapping to those publisher fields, individual analyst dates and current population construction was **not** established. The publisher FAQ is historical documentation, not certification of current archive methodology. This screen tests the literal stored `recent` EPS number and does not reproduce Earnings ESP, establish that a quote was the latest market estimate, or refute the performance of a vendor's proprietary model.

## Fixed matched-panel results

The parent diagnostic contains 591 primary reports. The recent field is finite for 365; the other **226** remain in coverage without imputation or company replacement. Its value comes from the same immutable snapshot row, issuer, target quarter and decision as each parent prediction. The three comparator forecasts remain frozen from the parent experiment, including their original history construction.

| Forecast | Issuer-equal normalized EPS MAE | Dollar EPS MAE | Normalized RMSE |
|---|---:|---:|---:|
| Literal recent column | 34.3408% | $0.20912 | 100.2274% |
| Ordinary snapshot consensus | 29.6943% | $0.19644 | 64.6571% |
| Company trailing-eight median | 32.9675% | $0.19118 | 69.7752% |
| Common pooled-median correction | 28.8149% | $0.16903 | 64.1511% |

Normalized absolute error is `abs(actual EPS − forecast EPS) / abs(snapshot consensus)`. It is not a stock-return percentage or a fraction of predictions that were correct. The parent's $0.01 denominator floor remains unchanged. All four forecasts use the same actual and denominator on this panel.

The recent forecast's issuer-equal improvement is **−4.6465 percentage points** versus consensus, **−1.3732 points** versus the company correction and **−5.5258 points** versus the common correction. The respective 98.3333% one-sided family-adjusted lower bounds are **−13.1409**, **−13.9995** and **−14.3424 points**. All three comparisons fail the predeclared candidate criterion. Coverage exceeds the fixed minimums; missing sample size is not why the screen fails.

These intervals use complete filing-calendar-quarter blocks, seed 17 and 5,000 resamples. The adjustment covers these three local comparisons, not the entire project's history of hypothesis search. Observed higher error and a failed improvement screen do not establish that every genuinely newer analyst forecast is intrinsically worse.

The literal recent forecast has 36.99% surprise-sign accuracy versus 69.32% for always predicting a positive surprise. This is the fixed three-class score over every eligible row, including predictions equal to consensus; it is not a conditional trading hit rate. No sign reversal, threshold or favorable company subset was selected afterward.

## Fixed sensitivity

Restricting to the parent's separate panel with equal SEC event-report and filing dates, then retaining finite recent values, gives **329 reports across 78 companies**. Both its training construction and comparator forecasts remain frozen from that parent panel.

| Forecast | Issuer-equal normalized EPS MAE |
|---|---:|
| Literal recent column | 34.8303% |
| Ordinary snapshot consensus | 29.9023% |
| Company correction | 33.6513% |
| Common correction | 28.8455% |

Recent-column improvement is negative against all three comparators; every adjusted lower bound is also negative. This sensitivity fails and does not replace the primary panel.

## Interpretation and remaining work

The parent 591-report company-correction failure remains unchanged. Its smaller recent-available subpanel is not a new confirmation of the old model. The limited staples paper hypothesis still has its positive retrospective source sensitivity, which retains unverified historical versions and has not established a profitable trade.

The existing public-data paths have not reproduced the teammate's exact company-level volatility model or established an executable profit edge. The concrete remaining replication input is the original model, split/features/checkpoint and its OptionMetrics exports, or authenticated access to pull those inputs. The existing [bounded data request](options-data-request.md) specifies the exact-contract continuity, source, identity, units and adjustment evidence required. The public SPY proxy is not a substitute for the missing company experiment. Prospective earnings evidence also requires future issuer reports; its paper ledger must remain frozen in the meantime.

Do not turn these failures into an apparent success through opposite signs, selected sectors, new thresholds, or a newly favored secondary metric on the same outcomes. Additional credible strategy validation needs new evidence and a recorded hypothesis. The profitable-edge objective remains unachieved.

## Reproduction and audit

The protocol, publisher documentation and parent hashes were frozen before calculating the new field's aggregate losses. Inputs are in `data/acquired/recent_estimate_screen_20261120/`; frozen predictions, results and audit are in `output/recent_estimate_screen/`.

```sh
python3 src/recent_estimate_screen.py prepare
python3 src/recent_estimate_screen.py score
python3 src/audit_recent_estimate_screen.py
```

The auditor imports no selection or scoring implementation. It reconstructs eligibility and all missing records from the immutable parent, literal forecast values, original comparator forecasts, actuals, denominators, normalized/dollar losses, and all six primary/sensitivity uncertainty comparisons. The audit passed and confirms that archive-field mapping and trading success remain unverified. All 94 project tests pass. No stock-price experiment, live order, message, automation or change to the prospective forecast ledger occurred.
