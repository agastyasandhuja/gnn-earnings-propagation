# Broad earnings-calibration diagnostic: company correction fails

The unchanged company-specific last-eight median correction fails the separate [archive-internal screen](protocol-broad-archive-calibration-screen.md). On **591 reports from 84 companies across eight filing-calendar quarters in 2025–2026**, issuer-equal normalized absolute EPS error is **33.49%**, versus **33.38% for unchanged captured consensus** and **32.07% for a common past-error adjustment**. Lower is better. The stricter date sensitivity also fails. No trading candidate follows from this result.

This is a provisional diagnostic at a different forecast horizon using the archive's own EPS target. It does not overwrite the original 42-report staples result or establish that its exact issuer-adjusted, fresh-release rule fails everywhere. It does show that the 35% small-cohort improvement is not evidence of a general company-correction strategy across this broader panel.

## Fixed comparison

For each issuer, the primary correction is the median of its last eight previously available normalized errors, with at least four. The common baseline uses the median of all previously available covered-company errors. Both use exactly the same captured consensus and evaluation panel. Neither is a graph model.

| Model | Issuer-equal normalized EPS MAE | Pooled normalized MAE | Dollar EPS MAE | Relative RMSE |
|---|---:|---:|---:|---:|
| Unchanged captured consensus | 33.3850% | 32.0581% | $0.16849 | 88.1415% |
| Company trailing-eight median | 33.4945% | 32.0558% | $0.16417 | 91.3985% |
| Common past-error median | 32.0745% | 30.8323% | $0.14658 | 87.6226% |

Normalized absolute error is `abs(actual EPS − predicted EPS) / abs(captured consensus)`. It is not a stock return or a percentage of predictions that were correct. Near-zero denominators below $0.01 are excluded uniformly; unfavorable remaining errors are not clipped.

The company rule's primary improvement is **−0.1095 percentage points** against consensus and **−1.4199 points** against the common adjustment. Its family-adjusted 97.5% one-sided quarter-block bootstrap lower bounds are **−2.3528** and **−3.4817 points**, respectively. The broad coverage gate passes, but both incremental-performance comparisons fail. The common adjustment is a prespecified baseline, not a newly promoted strategy after seeing the failed primary result; its descriptive advantage alone is not proof of an analyst-beating tool.

The company rule improves on consensus for 46 of 84 evaluated issuers and five of eight quarters, yet the full issuer-equal improvement is negative. Its surprise-sign accuracy is **68.02%**, below simply predicting a positive surprise every time (**68.70%**). The small secondary dollar-MAE improvement does not rescue the failed primary criterion and remains worse than the common baseline.

## Fixed date sensitivity

Restrict both training and evaluation records to filings whose SEC `reportDate` equals `filingDate`, retaining the same correction rules and minimum history. This yields **532 reports across 82 companies and eight quarters**.

| Model | Issuer-equal normalized EPS MAE |
|---|---:|
| Unchanged captured consensus | 33.4721% |
| Company trailing-eight median | 33.7881% |
| Common past-error median | 31.9588% |

Company-rule improvement is −0.3161 points against consensus and −1.8293 points against the common baseline. The respective lower bounds are −2.9426 and −4.3940 points. This sensitivity also fails and is not substituted for the primary panel.

## Timing, coverage and qualifications

The original 100-company universe is unchanged. The preflight compared vendor calendar entries with issuer datelines for the already fixed 24-record QA sample: eight calendar dates disagreed, while the earliest quarterly Item 2.02 filing date matched 23 records, with no candidate for ICLR. That small inspected sample does not certify every filing date as the first public earnings release.

The diagnostic therefore uses a separate fixed cutoff **ten calendar days before the earliest qualifying Item 2.02 filing**, with consensus observations strictly before cutoff and no more than seven days old at cutoff. Actual observation leads in the evaluated panel are **11–17 days before filing**. This differs from the original pre-own-release forecast horizon and is not labeled a replication at the same horizon. Preliminary releases and filing delays remain incompletely verified.

Baseline actuals become available only at their captured September 30, 2024 baseline timestamp; later actuals become available at the existing first-complete archive observation. A historical label and its filing proxy must precede the current forecast decision. A target whose actual is already available at its forecast decision is rejected. Forecast consensus comes from pre-cutoff snapshots; the estimate stored beside a reported EPS is never used as a forecast.

Of 2,261 retained vendor-quarter records, 1,469 were planned for acquisition across 85 companies, and 1,437 passed snapshot/value checks. All **260** bounded query groups completed successfully, with no unresolved query failures. The primary panel excludes six otherwise evaluable reports for insufficient past issuer history. Coverage exclusions remain visible: 269 missing filing proxies, 32 quarter/filing collisions, 378 missing fresh known commits, 24 missing exact snapshot targets, one ambiguous filing, 13 unavailable actuals, 99 missing-metadata records and eight invalid/near-zero values.

The 16 original companies without a primary evaluated report are ARIS, AXNX, BLK, BWAY, BZH, ERJ, GDS, GOOS, ICLR, ITUB, NTR, SHCO, SPNS, SU, VLRS and VRE. They were not replaced. Missingness, foreign-issuer filing rules, delistings and incomplete cached metadata limit representativeness; no conclusion about the absence of their earnings releases follows from missing proxies.

EPS accounting and share bases, exhaustive first-public-release dates, older latest-commit discovery and public push times remain incompletely verified. The target is the archive's stored EPS, which can match GAAP for one issuer and adjusted EPS for another. This diagnostic does **not** turn unresolved rows into certified training labels. Previously inspected historical outcomes and project-wide research search also limit inference. The failed primary result is retained rather than tuned into a winner.

## Independent checks and reproduction

The prediction panel, source hashes, correction values and historical training-key digests were frozen before aggregate losses were computed. Shared eligible records plus each decision's history digest reconstruct the full pooled history without duplicating it in every prediction. Local inputs are in `data/acquired/broad_archive_calibration_20261119/`; predictions, results and the independent audit are in `output/broad_archive_calibration/`.

Run these stages from the repository root:

```sh
python3 src/broad_archive_calibration.py prepare
python3 src/broad_archive_calibration.py acquire
python3 src/broad_archive_calibration.py predict
python3 src/broad_archive_calibration.py score
python3 src/audit_broad_archive_calibration.py result
```

The independent auditor imports no acquisition, prediction or scoring implementation. It checks input hashes, the fixed universe, original actual vintages, filing/cutoff construction, all cached query pages, exact target-quarter selection, source completeness, per-decision label availability, histories and median corrections. It separately reconstructs dollar EPS forecasts and normalized losses and reproduces both paired uncertainty calculations and the failed screen decisions. The audit passed. Tests also cover future-label exclusion, future filing exclusion and already-known target rejection. These technical checks do not certify the outstanding source limitations or profitable trading.

## Research decision

Do not expand this failed company-correction screen into a trading strategy or rescue it by selecting firms, horizons or alternative metrics. Retain the original small staples rule as a paper hypothesis and preserve its already frozen prospective forecast. The highest-value remaining forecast check is whether that original cohort's improvement survives a properly matched independent consensus provider and subsequent prospective reports. The trading objective remains unachieved; operational forecasting code and source-audit passes do not fulfill it.
