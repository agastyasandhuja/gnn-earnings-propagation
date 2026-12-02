# Cash-secured monthly put-writing: positive return, failed edge screen

The single fixed Cboe PUT strategy earns a positive historical return but fails the fixed comparison with stock and cash. **2015–2025 CAGR is7.84% for the source index and7.57% after the assumed0.25% annual wealth haircut, versus9.52% for the training-period-beta stock/cash mix.** Positive returns above bills do not establish an incremental trading edge. The goal remains unmet.

## Frozen design and sources

The [protocol](protocol-putwrite-feasibility.md) was saved before downloading the daily series and the evaluator was hashed before execution. Published summary returns had already appeared in research; this is development evidence, not a sealed holdout. Exactly one monthly at-the-money put-writing index was evaluated. No alternate expiry, strike, sign, cost setting, benchmark weight or start date was selected after returns.

The official [Cboe methodology](https://cdn.cboe.com/resources/indices/governance/Cboe_SP_500_PutWrite_Indices_Methodology.pdf), revised September21,2026, gives June20,2007 as launch. The [official daily CSV](https://cdn.cboe.com/api/global/us_indices/daily_prices/PUT_History.csv) was retrieved November28,2026. Its SHA256 is `4aa14b155892f71f26a3067cac5b208703b1350ba46dd7220253bb5d8942f578`; methodology SHA256 is `921a6bf8c0f37e23522125e8273133c55d0962082ff8d58f3a0dd5166c0e679b`. The selected source covers a June2007 month-end anchor and222 monthly returns through December2025, without filling missing levels. Earlier history and2026 outcomes were excluded.

The published strategy sells monthly SPX puts and holds Treasury collateral; option settlement losses and collateral interest are already in the index. Deemed roll entry uses intraday trade VWAP, with bid fallback when there are no qualifying transactions; daily marks are midpoints. These conventions are not personal bid-side fills. The modern methodology does not prove historical rules were immutable. The evaluator adds no second collateral-interest return.

The cached July2026 Global-q release supplies bills and broad-US-market excess returns. The latter is **not exactly S&P500**. A July2007–December2014 regression estimates market beta0.6567633; clipping to[0,1] leaves it unchanged. The comparison portfolio holds65.6763% broad equity and34.3237% bills, rebalanced monthly, with that weight frozen after2014. It is a simple linear-risk comparison and does not match the option strategy's nonlinear downside exposure.

## Results

| Account | Jul2007–2014 CAGR | 2015–2025 CAGR | Jul2007–2025 CAGR |
| --- | ---: | ---: | ---: |
| Published PUT index |5.72%|7.84%|6.97%|
| PUT with0.25% annual wealth haircut, primary |5.45%|7.57%|6.70%|
| PUT with1.00% haircut, stress |4.66%|6.76%|5.90%|
| Frozen-beta stock/cash |5.08%|9.52%|7.70%|
| Broad US market |7.00%|13.23%|10.66%|
| Treasury bills |0.52%|1.91%|1.34%|

The source index is not a fee-paying account. Additional wealth haircuts are declared sensitivities, not measured turnover, commissions, spread costs, execution shortfall or collateral expenses. The stock/cash benchmarks also omit implementation fees and taxes. Gross PUT still trails the stock/cash mix in the recent and all-postlaunch periods.

For2015–2025 the primary account has9.60% annualized monthly volatility,0.613 excess-bills Sharpe and−20.73% month-end drawdown. The comparison portfolio has10.23%,0.759 and−16.65%, respectively. The source PUT index's full selected-period **daily** drawdown is−37.09%, from May19,2008 to March9,2009. Month-end and daily drawdowns are distinct.

Crashes and recoveries were retained: the primary account loses26.95% in2008 and7.89% in2022;2020 finishes+1.88%. Those calendar-year results do not describe the intrayear path. Every calendar year and all six account series remain in the output, including the initial six-month2007 partial year.

## Uncertainty and decision

The recent period has132 months. The fixed5000 paired12-month moving-block draws, seed17, give:

| Annualized arithmetic quantity | Estimate |95% interval | One-sided98.3333% lower |
| --- | ---: | ---: | ---: |
| Primary minus bills |+5.89pp|[+0.84,+10.87]pp|+0.46pp|
| Primary minus frozen-beta stock/cash |−1.86pp|[−5.58,+1.11]pp|−5.91pp|
| Primary contemporaneous market intercept |−0.51pp|[−4.81,+2.82]pp|−5.13pp|

The cash-premium test passes. The comparison-portfolio and market-intercept tests fail, as does the recent CAGR comparison. Thus the numerical-candidate flag is **false**. This is not proof no put-writing implementation can work. It is evidence this fixed published rule, cost sensitivity and comparison do not verify our requested edge. The three-comparison adjustment does not cover all project-wide hypotheses, and linear regression cannot eliminate option tail-risk compensation.

## Independent verification and reproducibility

`src/audit_putwrite_feasibility.py` imports no evaluator functions. It verifies all five frozen source/code/protocol hashes; independently computes source returns and haircut roots with Decimal; reproduces the beta with scalar covariance; checks all1332 monthly account values,18 account/period panels and114 account/year panels; replays daily drawdown; and regenerates all5000 bootstrap draws using scalar statistics and closed-form intercepts. All comparisons and gates pass replay. The pseudorandom generator and original sources are shared; executable quotes and source accuracy are not independently certified.

```sh
.venv/bin/python src/audit_putwrite_feasibility.py
```

The evaluator refuses to overwrite `output/putwrite_feasibility_fixed/`; a repeated audit compares against its original receipt without overwriting it. Frozen sources and manifests are in `data/acquired/putwrite_feasibility_20261128/`. The score hash is `9bc93576ff3e5ac68d123ca796ccb6d2044d361b4b3dcf09cb6e8f9c06614b39`. No actual option contracts, whole-contract account, historical execution, collateral funding or prospective trading run was reconstructed, because this screen does not qualify the rule as a candidate. No trade was placed and Downloads was not used.

The acquisition followed CodeGuard guidance: fixed public HTTPS sources, certificate validation, TLS1.3, bounded response sizes and timeouts, SHA256 provenance, no embedded credentials or executable deserialization. Earlier failed earnings, graph, inventory and revenue experiments remain unchanged.
