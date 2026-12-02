# First-close customer momentum: validation underperforms; recent account incomplete

No profitable edge is verified. The faster entry rule is now scored and independently reconstructed. The complete 2013–2018 customer account returns **6.09% annually after costs**, versus **9.79% for its market proxy**. The primary 2019–2025 customer account remains unresolved at Mirati in January 2024, so no full recent-period CAGR or benchmark confidence bound is available. The numerical candidate screen does not pass.

## Fixed timing and verified formations

The [protocol](protocol-wrds-customer-first-close.md) changes the extra-month-delay implementation to entry at the first session's close after the signal month. It retains the signal, historical graph lag relative to that signal, eligibility, industry weighting, quintile rule and 25 bp one-way turnover cost. Existing holdings earn the first session before rebalancing; new entries earn only the remaining-month return. All prior failed tests remain preserved. These historically examined years are development evidence, not a pristine holdout.

The complete January 2005–December 2025 formation panel contains 187,493 stock/month rows. It reuses exactly the previously audited scores, ranks and weights for 251 overlapping months with earlier execution dates. December 2025 is rebuilt from the frozen graph and historical identities/features, adding 738 eligible suppliers. A separate audit verifies all 186,755 overlapping rows exactly and independently reconstructs the final month's links, customer aggregates, cohort, ranks and weights; maximum score disagreement is below 3e-17. Primary coverage gates pass.

## Completed acquisition and source checks

WRDS query **11955917**, document **29925362**, completed successfully after 18 minutes, 50 seconds. It contains **40,564,664 daily rows** and **21,599 PERMNOs**, December 2004–December 2025, with no company, survivor or outcome filter. Server payload confirms method 3, library `crspa` and file `wrds_dsfv2_query`. Eighteen requested variables returned as twenty columns because WRDS automatically adds header CUSIP and ticker. The original strict parser stopped at this header before processing any data row. Its code and 47-byte incomplete gzip are preserved; the separately recorded correction only allows the additional unused ticker column. Ticker does not enter the strategy or identity mapping.

The compressed source is 784,468,075 bytes, SHA256 `452bcf79d92a3e199b590fc6a4ab7ce6627f25185c590a29312075c581164e5b`. A full bounded gzip/CSV stream verifies all rows and 5,495,909,580 decompressed bytes. All 5,305 SPY sessions match the retained independent earlier daily source. The compact panel keeps 1,933,393 original first-session rows over 253 months, including December 2004 for calendar continuity. There are 1,932,927 distinct effective used-field records and zero ambiguous security/session keys.

The byte-identical project copy was rehashed before removing the Downloads duplicate. Raw source and acquisition/correction records are under `data/acquired/wrds_customer_first_close_20261126/`; compact data, formations and scores under `output/wrds_customer_first_close_v1/`. No full daily database was inflated to disk. No order, publication, external message or data sharing occurred.

## Account results and limits

| Period | Customer account | Market proxy | Cash proxy |
| --- | --- | --- | --- |
| 2005–2012 | Incomplete: April 2005 Key Energy return | 4.93% CAGR | 1.76% CAGR |
| 2013–2018 | **6.09% CAGR**, final NAV $142,543 | **9.79% CAGR**, final NAV $175,175 | 0.45% CAGR |
| 2019–2025 | Incomplete: January 2024 Mirati partial merger value | 15.54% CAGR | 2.62% CAGR |

All accounts begin independently with $100,000. The complete validation customer account incurs $39,908 of modeled fees, with 39 conditional provider delisting credits and two previously proved endpoint returns. Other accounts have their own unsupported observations: primary equal weight stops at SVB in March 2023; primary own momentum reaches October 2025 and then stops at a partial delisting value in November. Their unknown tails remain unknown. No hypothetical cash treatment from the earlier merger sensitivity is substituted into this experiment. Its original successful market/cash proxies and incomplete stock books are preserved unchanged.

A separate checker independently scans the **entire 40,564,664-row original daily file**, verifies exact extraction of every retained first-session row including duplicates/order, and reconstructs execution characteristics using historical effective intervals. It then reads all **2,133,140 original monthly rows** and replays all fifteen phase/account combinations with Decimal assets/cash and an independent piecewise-linear fee budget. It verifies **833 known account-month values** and **90,327 daily/monthly return bridges**, plus every unfilled order, modeled terminal credit and first unsupported stop. Maximum NAV disagreement is below $1.2e-9. The separate audit passes; immutable first score files retain their original pre-audit flags. Six causality/accounting tests bring the project suite to 124 passing tests.

This validates the declared recorded-return calculations and unknowns. It does not verify actual broker cash receipts, market-on-close capacity, precise vendor first-public timestamps or a working strategy. No primary paired comparison is assessable while the primary customer account remains incomplete.

## Research implication

The complete earlier period provides no evidence that entering faster solves the customer-momentum strategy's market shortfall. The recent primary result remains unproven. Preserve both findings; do not pick favorable months, lower fees, opposite signs or industries after seeing them. Further original-account completion needs supported merger/terminal values and cash-receipt treatment. Any distinct forecasting or trading hypothesis needs its own economic motivation, fixed implementation and confirmation; this test cannot be presented as a profitable discovery.
