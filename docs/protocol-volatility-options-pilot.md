# Bounded volatility-to-option-profit pilot

Frozen November 19, 2026 after source/contract-availability checks and before calculating any option-strategy returns. This pilot evaluates whether a practical implementation deserves a longer data request. Six months and two markets cannot establish a durable trading edge or complete the active trading goal. Keep the earlier failed earnings, ETF and revision tests.

## Sources and selection

Use only the HistoricalData.net public 2022H2 sample, acquisition SHA256 `8517b069f4d41e44f950dc79a3cdab694359b0fae91664190011e39dd8e48b76`. Its 127 files and 4,294,301 rows passed independent integrity/shape/calendar checks. Use **KO and SPY**, chosen as one consumer-staples issuer and a liquid market control. Do not switch to TSLA or SPX after seeing returns. Do not combine this with the incomplete Dolt board.

Selection dates are the first NYSE sessions in July, August, September, October and November 2022. Use cached daily Yahoo total-return adjusted closes through the selection date to compute annualized sample standard deviation of the most recent **21 log daily returns**, multiplied by sqrt(252). Require all 21 returns. No fitting, threshold optimization or GNN is involved.

Select an American-style, PM-settled, paired call/put with identical underlying, expiry and strike, **45–75 calendar days** from selection, nearest 60 days, then strike nearest that date's underlying close; ties go to earlier expiry and lower strike. Select among contracts with finite positive ordered bid/ask, positive ask-implied volatility and nonzero quoted sizes for both legs on the selection date. Use the mean of the two `iv_ask` values as the buy-side IV signal. Record all exclusions. Verify standard 100-share deliverables independently; ambiguous adjusted contracts fail the implementation gate.

This practical maturity convention replaces neither the earlier fixed 50–65-day continuity controls nor their results. That QA interval found no qualifying pair in six of ten controls. The broader pilot interval is chosen **before P&L** to accommodate listed monthly expirations and keep expiry beyond the holding period. It is a disclosed feasibility adaptation, not a profitable-result selection. Do not revise it after evaluation.

## Signal and execution

Buy the selected straddle only when own trailing realized volatility is **strictly greater than** the mean ask-implied volatility. This is a simple volatility-persistence hypothesis motivated by the team's reported forecasting improvement and [Goyal and Saretto's published realized/implied-volatility research](https://www.sciencedirect.com/science/article/pii/S0304405X09001251). It is not a reproduction of their cross-sectional long/short rule or the teammate's unavailable fitted model. Physical volatility above IV does not mathematically guarantee option profits.

Enter the **second subsequent exchange session**, at the recorded ask of each exact preselected contract. Exit 21 subsequent exchange sessions after entry at their recorded bids. Keep the same option IDs, expiry and strikes. Do not use the entry session's future information to change the signal or contract. No early exercise, short option, stock hedge or expiration settlement is intended; fail if a scheduled exit is not before expiry. Never replace a missing quote with another contract, model price or interpolated value. Missing entry quotes mean an explicitly unfilled order. Missing held-contract exit quotes mean unresolved P&L, not a free zero or an omitted trade.

The historical files contain standing quotes with no quote timestamps in 2022. Prices are counterfactual bid/ask fills, not verified execution. No actual contemporaneous publication record or synchronous combination fill is supplied. Record quote sizes and any capacity shortfall. These limitations prevent calling modeled profit an executable edge.

## Accounts, comparisons and report

Start each modeled account with $100,000. Allocate at most **2.5% of then-current equity** to premium plus entry fees per issuer/date, using whole straddles (one call and one put, standard multiplier 100), capped by both entry ask sizes. Charge $0.65 per option contract per side, in addition to actual ask-entry/bid-exit spreads. Hold inactive cash in the cached BIL total-return proxy with self-financing 10 basis point traded-side costs; retain its reinvestment-proxy limitation. Sell BIL to fund purchases/fees rather than borrowing. Do not force a trade if one straddle exceeds its budget.

Compare the signal account with (1) always buying the same preselected straddles at the same budget/execution rules and (2) BIL alone, with equal calendar endpoints. Report raw SPY total return for context, without confusing its much larger directional exposure with a matched-risk benchmark. Report every selection, signal, fill, missing observation, fee and final position. Mark held positions at recorded bids for liquidation-value daily NAV; if marks are missing, report the affected NAV as unknown rather than fabricating drawdown. No final open position should remain after the last scheduled exit.

Report total capital return, paired difference from BIL and the always-buy rule, premium invested, per-trade P&L, costs, market exposure and known daily drawdown. Do not annualize a handful of trades into a claimed long-term edge. If the test makes money, retain it as a candidate requiring longer independent data, cost/capacity validation and prospective confirmation. If it fails, preserve the result and do not change volatility windows, maturity, thresholds, dates or markets to rescue it.
