# WRDS staples option-account result

The fixed trading test does **not establish a profitable strategy**. The primary account has 74 completed trades with a combined **$28,634 loss after option commissions**, but unresolved held positions prevent a complete portfolio return. That subtotal excludes unresolved positions and orders blocked by unknown account value; it must not be reported as the strategy's final return.

The [protocol](protocol-wrds-staples-options-account.md) was frozen before inspecting contract payoffs. It uses the unchanged volatility forecasts, next-second-session ask entries, bid exits 21 sessions later, whole contracts, a 2.5% premium budget, commissions and a BIL-derived cash-yield proxy. Data covers January 2020 through August 29, 2025. These are counterfactual quoted fills; executable size remains unverified.

## Complete acquisition, incomplete valuation

Six successful WRDS exports provide 301,161 daily records for all 2,294 frozen option IDs, without the original DTE restriction. Every requested ID was returned. Acquisition is complete; positive executable bids at every required valuation and exit are not.

The frozen rules require positive bids to mark or close held options. Zero or missing bids therefore leave values unknown. For example, the primary account first encounters missing positive bids on March 19, 2020 for the HSY and MDLZ positions selected March 2. The final unresolved primary position is the KMB structure selected November 1, 2022. No later exit, zero-value assumption, date substitution or deletion of an unfavorable event was introduced after scoring. Unknown account value blocks subsequent entry budgets, so the remaining completed trades are not a complete counterfactual trading history.

| Account | Completed trades | Complete daily account? | Completed option P&L after fees |
| --- | ---: | --- | ---: |
| IV plus own history, primary | 74 | No | −$28,634.00 |
| Own history | 36 | No | −$6,994.40 |
| Always buy | 17 | No | +$911.00 |
| Fitted IV only | 0 | Yes | $0.00 |
| Cash proxy | 0 | Yes | $0.00 |
| Separate SPY control | 6 | Yes | +$6,531.40 |

The cash proxy ends at $115,386.89 from $100,000, or 2.56% annualized. The IV-only account makes no trades and matches it. The separate six-trade SPY control ends at $122,841.20, or 3.70% annualized, including cash accrual. This small secondary control is not a validated edge or a replacement primary hypothesis. Primary comparisons with all four fixed benchmarks are unassessable because the primary account is incomplete; the numerical profit screen does not pass.

## Verification and retained evidence

An independent auditor imports no account engine. It checks all 301,161 normalized records against the original six exports and independently replays cash with Decimal arithmetic, causal dates, exact contract identities, integer budgets, commissions, daily known and unknown NAV, trades and unresolved positions for all six accounts. It passes, with maximum known-NAV differences below $3e-10. All 101 project tests pass, including seven account tests for fees, budget rounding, splits, missing marks and blocked budgets.

Original freezes and score files remain unchanged in `output/wrds_options_account/`. The separate `independent_audit.json` records the successful audit; the immutable first score file retains its original unverified audit flag. Raw exports and acquisition evidence remain local under `data/acquired/wrds_options_20261124/`. Ten byte-identical Downloads duplicates were removed only after checking their project copies; the cleanup log records paths and SHA256 hashes.

The [1.30% volatility-forecast improvement](wrds-staples-volatility-results.md) remains a separate, independently reproduced result. It does not imply cheaper options or profitable trades. Before any further option-profit claim, a new prospective protocol would need to resolve quote availability and settlement economics explicitly, without rewriting this failed or incomplete historical test. No profitable trading edge has been verified.

A subsequent, explicitly post-result [zero-bid diagnostic](wrds-zero-bid-diagnostic-results.md) includes all 203 primary signals without unresolved events. Its equal-company option-cost return is −13.23% using asks/recorded bids and zero recovery for zero-bid legs, versus −2.33% at hypothetical frictionless midpoints. Independent raw-source reconstruction passes. These overlapping event summaries are not a repaired portfolio result.
