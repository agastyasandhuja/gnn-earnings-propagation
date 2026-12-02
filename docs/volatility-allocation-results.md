# Volatility forecasts and position sizing: useful risk control, no added edge

November 19, 2026. The [fixed follow-up](protocol-volatility-allocation.md) fails both its primary forecast and trading-candidate screens. Adding own recent volatility does not improve the primary forecast loss over IV alone. Its allocation earns money but does not beat the simpler risk-matched volatility portfolios. These are historical modeling results, not verified live fills or a reproduction of the teammate's unavailable company model.

## What was trained and tested

The sample contains 143 preselected monthly SPY observations. Three log-variance regressions are fitted once on **71 observations in 2010–2016**: IV only, own 21-session volatility only, and both (primary augmented model). Each training label ends before 2017. Predictions use a training-only smearing correction. The fixed **72-observation 2017–2023** evaluation has no refitting or selected hyperparameters. Models, risk-matching scalars, test target weights, dates and hashes were frozen before scoring.

This is a single-ETF proxy test using the already audited public generic-IV archive. It is not the teammate's 39-company regression, nor a GNN. Market outcomes were already exposed elsewhere in this research, and project-wide model search remains a limitation.

## Forecast evidence

| Predictor | Equal-year test QLIKE, lower is better | Volatility MAE |
|---|---:|---:|
| IV only | 0.488714 | 5.2316 percentage points |
| Own history only | 0.599773 | 5.9660 percentage points |
| IV plus own history | 0.491715 | 5.2271 percentage points |

The augmented model's primary loss is slightly worse than IV alone. Its improvement relative to IV is −0.003001, with a 97.5% one-sided whole-year bootstrap lower bound of −0.011359. It does improve on own-history-only forecasting, but that does not meet the requirement to improve on both baselines. The tiny MAE advantage over IV is a secondary diagnostic and was not promoted into a successful primary result.

The fitted own-history coefficient after conditioning on IV is −0.0293, compared with an IV coefficient of 0.9089 in the log-variance regression. This is consistent with little incremental information in this sample; it does not establish that own history never helps for individual companies or other periods.

## Allocation evidence

The primary SPY weight is capped at 1 and targets 10% forecast annualized volatility, with BIL holding the balance. All targets use two-session-old features, actual equity/BIL holdings drift between monthly updates, and 10bp per traded side is self-financed. There is no shorting, leverage or option. The IV-only, own-only and static controls match the primary's **9.9338% training volatility** before the test, not using future evaluation risk.

| Test account | Net CAGR | Test volatility | BIL-excess Sharpe | Maximum drawdown |
|---|---:|---:|---:|---:|
| IV plus own history | 9.1092% | 11.0871% | 0.7027 | −17.4794% |
| IV only | 9.1358% | 11.0613% | 0.7063 | −17.3868% |
| Own history only | 9.3062% | 11.1819% | 0.7138 | −18.4731% |
| Static SPY/BIL mix | 9.1052% | 12.0426% | 0.6557 | −22.2571% |
| SPY hold, contextual higher-risk account | 13.1936% | 19.0426% | 0.6654 | −33.7173% |

The static training-matched equity weight is 64.7311%. Risk timing reduces drawdown relative to that static mix while producing almost identical compounded growth. That is a potential risk-management use, not proof of extra expected profit. The augmented account finishes at $183,837.50 per $100,000 versus static $183,789.63, only about $47.88 extra over seven years. IV-only and own-only allocations finish higher at $184,149.95 and $186,167.71. No winning baseline was promoted after observing this.

The primary's family-adjusted paired-return lower bounds are negative against all three controls. Its annual arithmetic excess means are also negative against each, even though its compounded growth is slightly higher than the static mix because volatility differs. Therefore the fixed candidate screen fails. Lower drawdown or a secondary forecast metric is not substituted for that criterion.

## Independent audit and operational limits

`src/audit_volatility_allocation.py` imports no forecast or portfolio implementation. It checks all 143 IV predictors against original Parquet rows, manually reconstructs past and future variance windows, solves independent normal equations, verifies training-only labels and smearing, reproduces all four training risk matches, and checks two-session feature lags and unlevered targets. It reconstructs all six accounts as explicit SPY/BIL shares with bisection cost-funded orders. All 1,760 daily NAVs per account match within 6e-14 normalized equity; fees and both resampling procedures agree. All 87 project tests pass, including future-label rejection, log retransformation and lag/weight guards.

Evidence: `output/volatility_allocation/{prepared,freeze,results,daily_accounts,independent_audit}.json`. The primary pays $2,122.36 in modeled cumulative fees per initial $100,000, versus static $387.70. Adjusted-close reinvestment and fractional positions are proxies; the fee schedule and close fills are assumptions. No live order was placed.

The teammate's exact model, company options exports and broader historical graph inputs remain missing. The UMass Chrome WRDS session was checked again on November 19 and shows the username/password login form. No credentials were entered. Public proxy tests do not establish that the teammate's exact model fails, but they give no basis for declaring a profitable edge.

The current credible outcomes remain a modest historical EPS forecast-calibration result and a risk-control mechanism. Further earnings work should first verify pre-release forecast provenance on the already fixed broader company sample; a post-release estimate must never masquerade as an analyst forecast available beforehand. Exact teammate replication and licensed full-universe work still need the original files or authenticated WRDS access.
