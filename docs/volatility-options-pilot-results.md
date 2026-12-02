# Volatility options pilot: insufficient evidence of an edge

November 19, 2026. The [frozen pilot](protocol-volatility-options-pilot.md) is complete and independently audited. Its signal account finishes only **$25.49 ahead of BIL on $100,000**, from one filled KO trade. This is not evidence of a reliable profitable strategy. Most of the account's gain is cash carry.

## Fixed July–December 2022 account results

| Account | Final equity | Total return | Completed straddle trades |
|---|---:|---:|---:|
| Own-volatility signal | $101,211.35 | 1.21135% | 1 |
| Always buy the selected straddle | $101,139.24 | 1.13924% | 5 |
| BIL cash proxy | $101,185.86 | 1.18586% | 0 |

All accounts start with $100,000 and the same dates. The signal advantage over BIL is **2.55 basis points**, and over always-buy is $72.10. Raw unlevered SPY total return is 1.18672%, for context rather than a matched-risk comparison. No annualized result or significance claim is made from this tiny pilot.

The rule compares the prior 21-session realized volatility with the mean call/put ask-implied volatility. It selects contracts on the first monthly session, waits two exchange sessions to enter at asks, then exits the same contracts 21 sessions later at bids. There are ten opportunities across KO and SPY, with three buy signals. All three signals were retained. Both SPY signal orders are unfilled: one whole straddle plus fees exceeds the fixed 2.5% premium budget. All five SPY orders are similarly unaffordable in the always-buy account; their costs range from $2,617.30 to $3,037.30. The budget was not increased after observing this.

The signal's only completed trade is two KO December-16 $60 straddles, bought November 3 and sold December 5. Entry premium totals $692; exit proceeds before fees total $726. Option fees are $5.20 across entry and exit, leaving **$28.80 option P&L**. BIL transfer costs and foregone cash carry reduce the advantage over the BIL account to $25.49. A two-contract displayed ask size caps the order. No exit size shortfall occurs in this signal trade.

The always-buy account has five KO trades with after-option-fee P&L of −$1,183.00, −$4.20, +$1,472.40, −$325.20 and +$28.80. One October trade exceeds the displayed exit size at the scheduled quote. Its assumed full fill is therefore a capacity caveat, not independently verified execution. No future capacity filter removed it.

The advantage is economically fragile: roughly **3.2 cents of additional slippage per option share on each contract-side execution** across the eight filled contract-sides would consume the $25.49 cash advantage. This is an arithmetic break-even observation, not another tuned cost scenario. One winning trade cannot establish persistence or isolate a volatility-forecasting effect from a favorable underlying move.

## Accounting and source verification

The engine marks all held options at recorded bids, funds entries by selling BIL with self-financing costs, uses whole straddles and displayed entry sizes, and reinvests exit cash after option and BIL costs. No hidden borrowing or replacement contracts occur. All 127 daily NAV marks are known, and no option position remains at the end. Signal maximum daily drawdown is 0.15475%; the always-buy account's is 2.06603%. The signal's average option liquidation-value fraction is only 0.1005% of equity. Source-Greek net delta exposure averages 0.8623% of equity in absolute value and reaches 11.572%; this is not a measured beta. The always-buy Greek exposure has three unknown days, which remain unknown.

`src/audit_volatility_options_pilot.py` imports no strategy implementation. It compares the cached contract rows with original ZIP members on every date, reconstructs the ten selection minima, IV features, variance equation and session lags, and independently rebuilds explicit cash/BIL/contract holdings with bisection orders. All three accounts' daily NAVs match within $3e-11; fees, quantities and per-trade option P&L match. All 84 project tests pass, including guards against missing exits being silently assigned zero value and against fractional/over-capacity straddles.

Evidence: `output/volatility_options_pilot/{prepared,freeze,results,independent_account_audit}.json`. Original protocol SHA256 is `3cd9681cd5a9aa2f518945d644acf32180dd9b1d8ee80a5d02ea2a07555221a6`. Inputs, source ZIP and strategy code are hash-frozen before the first P&L calculation. This is newly inspected historical option data, not a sealed market holdout.

## Limits and next decision

[HistoricalData.net](https://historicaldata.net/options.html) supplies the public sample. Its historical rows lack exact quote timestamps and do not supply adjusted-contract deliverables. Standing bid/ask quotes are conditional fill assumptions, not demonstrated simultaneous execution. [Standard class specifications and the action screen](options-contract-terms-review.md) support the ordinary 100-share interpretation, but exact historical OCC deliverables remain unverified. This prevents an executable-edge claim regardless of the small positive modeled result.

The pilot does not reproduce the teammate's unavailable fitted volatility model, and it does not reject every possible use of volatility information. It establishes that this particular fixed rule has insufficient evidence: one filled signal, tiny cash advantage, material granularity/capacity constraints and a short sample. The next useful work is obtaining longer continuous histories and the original model, rather than adjusting the pilot's window, budget or threshold until it looks profitable. The earnings-forecast correction remains a separate candidate; a forecasting improvement is not counted as verified trading profit.
