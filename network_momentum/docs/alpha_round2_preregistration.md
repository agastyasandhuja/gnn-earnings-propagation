# Round 2: two more alpha tests (pre-registered 2026-12-02, before running)

Many tests have already been run on 2010-2025, so this round uses a stricter bar: Holm correction across the two
tests below (the better test needs NW t > 2.24, the other t > 1.96 if the first passes). Everything else
(universe, costs, walk-forward predictions, factor model) is unchanged from earlier pre-registrations.

## Test A: volatility-managed GNN long-short (Barroso & Santa-Clara 2015; Moreira & Muir 2017)
The GNN long-short loses most in sharp "junk rallies" (2020 recovery, 2023-2025), like momentum strategies.
Scale each month's long-short position by 10% / (annualized volatility of the strategy's own net returns over
the previous 6 months), capped at 2x, using only past returns. Same predictions and construction as the original
GNN long-short (top minus bottom decile, held 3 months, 10 bp per side); the scale changes the gross exposure,
and its extra trading is charged at 10 bp.
Success: net Fama-French 6-factor alpha t (Holm-adjusted bar above).

## Test B: directional customer-to-supplier signal (Cohen & Frazzini 2008)
The original theory is directional: customers' news predicts suppliers' returns. Our tests so far pooled
customers, suppliers and competitors. Signal for stock i at month t: revenue-weighted average (weight
1 + revenue share / 10) of month-t returns of i's customers (FactSet Revere, active that month).
Fama-MacBeth, 2005-2025, stocks with at least one customer link: next-month return on the signal plus own
controls (last-month return, 12-2 momentum, log size) and the industry signal; regressors winsorized and
z-scored monthly. Success: NW t of the customer-signal slope (Holm-adjusted bar above).
Secondary (reported only): the same with suppliers' returns as the signal.

## Results (run 2026-12-02). Full output: data_nm/round2.txt
- Test A, volatility-managed GNN long-short: net 0.40%/month, Sharpe 0.29 -> 0.39, max drawdown -47% -> -27%,
  6-factor alpha 0.35%/month, NW t 2.00. Holm bar for the second-ranked test: 1.96. **MET (barely).**
- Test B, customers' returns -> stock's next-month return: slope 0.104%/sd, NW t 2.77. Holm bar 2.24. **MET.**
  Secondary: suppliers' returns -> stock, t 0.27 (nothing), matching the direction in Cohen & Frazzini (2008).
Caveat: these come after many earlier tests on the same 2010-2025 data; paper trading from 2026 is the real test.
