# Fresh analyst consensus: a calibration lead, not a trading result

A fixed correction for each company's past EPS forecast errors improved forecast accuracy in a small cross-company confirmation. For 42 verified 2026 reports from 12 companies, company-equal mean absolute EPS error fell from **8.45% to 5.50% of the absolute analyst EPS estimate**. That is a 2.95 percentage-point, or approximately 35%, relative-error reduction. It is a promising forecast-calibration result, not evidence that Walmart links transmit earnings or that a stock strategy makes money.

The subsequent [broader archive-internal screen](broad-archive-calibration-results.md) does not support a general company-correction strategy: 591 reports across 84 companies give 33.49% normalized error for the correction versus consensus 33.38% and a common adjustment 32.07%; both fixed panels fail. That diagnostic uses an earlier filing-based horizon and incompletely verified provider targets, so the studies are not interchangeable. Preserve the original result's limited cohort/provider scope rather than treating 35% as a universal improvement.

## The fixed test

The confirmation cohort was fixed before scoring: BALL, CCK, CL, COST, HSY, KDP, KO, KR, MDLZ, PEP, TGT and SJM. Eleven had appeared in earlier stock-return research, and SJM was added before examining this outcome panel. This is retrospective cross-company confirmation, not a randomly selected universe or a prospective time holdout. The six original Walmart suppliers were tested separately as an already-consumed exploratory panel.

For each report, use the latest archived analyst consensus observed no more than 14 calendar days before the first public earnings release and committed before midnight New York time at the start of release day. Weekly snapshots make lead times variable; they are not necessarily the last analyst update. Forecasts and actuals must be on a verified comparable adjusted/core EPS basis. The primary correction is the median of that company's last eight completed relative EPS errors, with at least four prior errors available by the snapshot commit. The predicted EPS is `consensus + abs(consensus) × median error`. Historical errors are built using that earlier quarter's own pre-release snapshot, not the older Walmart-date consensus.

Of 44 covered 2026 candidate reports, 42 passed the basis checks and entered the shared panel. COST's August 2026 and TGT's July 2026 reports were excluded because the provider and issuer adjustment bases could not be reconciled. The same 42 reports are used for all methods. The earliest prior labels and exact snapshot/release dates are retained per prediction.

| Forecast | Company-equal normalized EPS MAE | Pooled dollar EPS MAE |
|---|---:|---:|
| Unchanged captured consensus | 8.45% | $0.1245 |
| Trailing-eight company median correction, primary | 5.50% | $0.0804 |
| Historical company mean, secondary | 5.85% | $0.0922 |
| Half of trailing-eight median, secondary | 6.25% | $0.0884 |

The predeclared primary paired improvement was 2.95 percentage points, with a 95% calendar-quarter-block bootstrap interval of [1.75, 5.15] points. There are only **four calendar-quarter blocks**, so the interval is unstable and should not be read as definitive general-population confidence. Eleven of 12 companies and all four calendar quarters improved. Leaving out Hershey, the largest company-level contributor, reduced the estimated improvement to 1.99 points but did not reverse it. Absolute-dollar error improved on this sample as well, so the comparison is not solely a relative-denominator artifact.

The fixed seven-day freshness sensitivity retained 41 reports: company-equal error was 8.49% for captured consensus and 5.20% for the median correction, an improvement of 3.29 points. This is a sensitivity, not a second primary selection.

The directional result is less informative than the accuracy improvement: **41 of 42 actual EPS figures exceeded the captured estimates**, and always predicting a positive surprise achieved the same 97.6% sign accuracy as the company-median rule. Before the two basis exclusions, 43 of the 44 covered candidates were beats; the exclusions did not remove the sole miss. Such an extreme beat frequency makes independent verification of the consensus source, analyst coverage and adjustment definitions especially important.

A separately added **post-hoc** comparator using the pooled median of all previously known firms' errors reached 5.98% company-equal MAE on the same 42 reports. The company-specific median therefore improved on this broad upward adjustment by 0.48 points, with a four-quarter bootstrap interval of [−0.22, 1.64] points. Much of the measured gain could be common optimism/pessimism calibration rather than company-specific information; the incremental company-specific effect is uncertain. This comparator was added after seeing the primary result and is not a prespecified confirmation.

## Checks and limits

The original six-company, already-consumed 2026 panel was much less robust. Against fresh pre-own-release consensus, the company-equal MAE decreased from 10.04% to 9.18% on 20 reports, but its four-quarter interval included zero and excluding Kraft Heinz reversed the improvement. Under the seven-day sensitivity, the improvement was about 0.02 points. Its directional accuracy was also matched by always predicting a beat. These are exploratory diagnostics, not another independent test.

Archived consensus values are from immutable DoltHub snapshots. Their commits predate the releases, and issuer documents were used to verify actual adjusted EPS and release dates, but the archive does not fully document the original vendor's analyst population, consensus construction or accounting adjustments. An independent provider check found materially different consensus levels for some reports; for example, the captured Target estimate for one report was $1.35 while the [Associated Press report citing FactSet](https://apnews.com/article/e9cb08ccbb751594634c13df3708805b) reported $1.47, and PepsiCo’s July 2026 actual of $2.20 beat the archived $2.19 estimate but missed the $2.21 estimate in [another provider’s table](https://www.benzinga.com/quote/pep/earnings-forecasts). These differences may reflect different snapshots, definitions or analyst panels; the [independent provider comparison](bias-provider-comparison.md) records the checks. Without harmonized timestamped source vintages, the 41/42 beat rate cannot be assumed to apply to another consensus feed.

Supplier accounting exclusions and fiscal-period bridges are documented in [the source audit](../data/ecosystems/staples/bias_confirmation/README.md). Smucker's retained July 2026 adjusted result includes a disclosed unusual tariff refund, illustrating why even a verified adjusted figure may contain unusual items. TGT's November 18 report lacked an eligible verified provider-history key at the data freeze and was not substituted with another quarter. The source archives are weekly and the confirmation is retrospective; prospective forecasts frozen before future releases and comparisons against multiple matched consensus providers are needed before treating this as a dependable calibration improvement.

Forecasting an EPS beat or reducing EPS MAE is not a return forecast. No stock-price outcome, execution cost, shorting availability or trading P&L is tested here. There is no supported claim of tradable alpha or graph-network success from this experiment.

## Reproduce and inspect

The frozen [protocol](protocol-bias-confirmation.md), [model record](../output/bias_confirmation_protocol/model_record.json), [input freeze](../data/ecosystems/staples/bias_confirmation/fresh_own_release/input_freeze.json), [issuer evidence](../data/ecosystems/staples/bias_confirmation/issuer_actual_verification.csv), and [independent audit](../data/ecosystems/staples/bias_confirmation/independent_audit.json) document model, source and verification chronology. [Primary predictions and metrics](../output/fresh_bias_external12_confirmation/results.json) retain report-level prior counts and sources; the [post-hoc pooled comparison](../output/fresh_bias_external12_confirmation/posthoc_pooled.json) is separately labeled. The [original six diagnostics](../output/fresh_bias_original6_2026/results.json) are separate.

From the project root, use a new output directory:

```sh
python3 src/fresh_consensus_bias.py --input data/ecosystems/staples/bias_confirmation/fresh_own_release/forecasts.csv --tickers data/ecosystems/staples/bias_confirmation/universe.csv --start 2026-01-01 --end 2026-11-19 --output output/fresh_bias_reproduction
```
