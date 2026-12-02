# Extended volatility screen: no reliable trading edge

November 19, 2026. The fixed long-volatility idea still does not establish an edge. Across the conditional 2010–2023 book, it earns only **$736.97 more than BIL on $100,000 over fourteen years**. The early panel loses relative to cash, and later inference is incomplete because a monthly endpoint quote is missing. The predeclared numerical candidate screen fails.

## Fixed account outcomes

| Period and independently initialized account | Signal total return | BIL total return | Signal trades |
|---|---:|---:|---:|
| 2010–2023 continuous book | 11.9011% | 11.1641% | 38 |
| 2010–2016 early book | −1.7123% | −0.3571% | 19 |
| 2017–2023 recent book | 13.3321% | 11.4023% | 19 |

These are **total period returns**, not annual returns. Most of the full account's nominal gain comes from the BIL cash proxy. The recent always-buy comparator earns 9.4719% in 60 trades, below its BIL account. The full and early always-buy books remain unresolved because both bids for their January-2010 selected contract are missing at exit; no value was invented for them.

The early panel's annual arithmetic excess over BIL is −0.1882 percentage points, with a 95% paired 12-month block interval of **−1.1269 to +0.8175 percentage points**. It fails the required positive lower bound. Full/recent inference is unavailable because September 2019's month-end NAV is unknown. No alternative dates or interpolation were used to manufacture a confidence interval.

The 154 predeclared January–November opportunities produce 143 eligible contract pairs and 41 buy signals. Thirty-eight signals fill; three exceed the unchanged whole-straddle budget. Two selection dates are absent and nine have no eligible pair; source-outage/no-order handling is a disclosed conditional assumption, not proof that the real market lacked an opportunity. Three daily signal marks are unknown, so full/recent maximum drawdown remains unknown. The fully marked early panel's drawdown is 4.6402%.

The largest contribution is the March-2020 crash trade: $3,399.40 after option fees, or $3,601.16 at the final BIL-adjusted date. That exceeds the entire $736.97 advantage. The other 37 trades contribute −$2,864.19 in aggregate under the same fixed-position cash-flow attribution. This is an attribution holding actual later quantities constant, not a newly resized counterfactual with the winning trade deleted.

## Disclosed source and implementation changes

This uses [the public third-party OptionsDX conversion](https://www.kaggle.com/datasets/dudesurfin/spy-options-eod-volatility-surface-2010-2023), version 2, not a new UMass export. The [frozen protocol](protocol-extended-options.md) explicitly substitutes mean generic provider IV for unavailable ask IV, keeps the 21-session own-volatility signal, 45–75-day maturity, two-session entry lag, 21-session holding period, 2.5% whole-contract budget, $0.65 option-contract-side fees and 10bp BIL transfers. Quote-size ordering is undocumented, so entry capacity uses the minimum of all four size numbers. This is a variant of the six-month pilot, not a direct replication, and its history is not sealed from prior market knowledge or project search.

The [source audit](extended-options-source-review.md) checks 9,468,584 paired rows and documents missing sessions, closed-market dates, crossed quotes and unspecified IV/contract terms. Non-exchange rows never provide fills. Source rows with missing exit bids remain unresolved. The source has no independent OSI/deliverable certificate, and snapshot labels do not establish executable quote-update times. The standard-100 multiplier and recorded standing-quote fills remain conditional.

## Exit-check correction and preserved first run

The first engine incorrectly required a positive ordered **ask as well as a bid at exit**, beyond the written recorded-bid exit rule. It stopped the signal book in April 2020 because the call bid was $0.06 and ask $0.05. The written rule requires selling at the recorded bid. A separate recorded-bid engine corrects this check, retains the crossed-ask caveat and still fails missing bids. No price, signal, budget, maturity or fee changed. The original frozen engine and first results remain in `output/extended_options_screen/`; corrected outputs are separate in `output/extended_options_recorded_bids/`. The crossed quote prevents claiming verified execution even though it can be represented in a conditional recorded-bid diagnostic.

The correction does not change the early signal result or rescue the numerical screen. It also does not revise the previous six-month pilot, whose files remain frozen.

## Independent verification and next implication

`src/audit_extended_options_accounts.py` imports no trading engine. It verifies frozen hashes, compares normalized prices and conservative sizes directly with original Parquet rows, independently reconstructs exact trade premiums/exits and whole-contract quantities, and represents every cash flow as a change in BIL shares. All seven completed panel/accounts match their daily known NAVs within $5e-11. Unknown marks and both unresolved comparator accounts are preserved. A separately computed block-sum bootstrap reproduces the early interval. Boundary checks verify that crossed/missing asks are flagged while actual missing bids still fail.

Evidence: `output/extended_options_recorded_bids/{results,freeze,independent_account_audit,fixed_position_attribution}.json`. The full signal book has $465.34 modeled fees, $76,755 cumulative premium deployed and $111,901.11 final equity; its cash comparator finishes at $111,164.14. Fees use the fixed pilot assumption rather than verified historical brokerage schedules.

This result gives no basis to trade the simple historical-volatility-versus-IV rule. Improving a volatility forecast does not automatically make buying options profitable. The teammate's reported fitted model remains unavailable, so this is not evidence that their exact model failed. Further useful work would test the forecasting improvement itself and its use in risk allocation, with fair price-only and market-IV baselines, rather than changing this completed straddle rule until it wins.
