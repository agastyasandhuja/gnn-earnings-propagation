# WRDS staples volatility forecast: small positive candidate

Adding recent own-company realized volatility to options-implied volatility reduced the primary forecast loss by **1.30%** across 1,095 chronological evaluation observations from 18 staples firms. The two fixed uncertainty comparisons pass and an independent reconstruction reproduces the result. This is a **volatility forecast**, not an earnings forecast, a GNN result or a demonstrated profitable trade.

The new [protocol](protocol-wrds-staples-volatility.md) was frozen before calculating this panel's future variance targets or fitting/scoring its models. Fit once on 767 staples observations from 2016–2019, with labels fully complete by year-end 2019. Evaluate 2020–2025 without refitting. The companies are the previously specified 18-company staples cohort, not firms selected for favorable returns. SPY is a separate control excluded from training and the primary loss.

| Model | Equal-company QLIKE loss (lower is better) |
| --- | ---: |
| Implied volatility alone | 0.314952 |
| Recent realized volatility alone | 0.428617 |
| Both together, primary model | **0.310872** |

The augmented model's improvement is 0.004080 versus IV alone, with a one-sided 97.5% lower bound of 0.000415. Improvement versus own history alone is 0.117745, lower bound 0.069025. Both lower bounds use the fixed 5,000 whole-calendar-year resamples with seed 17. The augmented model has a lower equal-company loss in each of the six evaluation calendar years; that yearly detail is secondary. SPY control loss is 0.432836 versus IV-only 0.439329 on 63 observations, using the staples-trained coefficients.

The size of the incremental improvement over IV is small. It does not establish economically large gains, estimate option break-even cost, or prove superiority in unseen future markets. Six year blocks, partial 2025, pooled fits, overlapping monthly volatility labels, one sector and previously consumed market history all limit inference. The test was motivated by a teammate's reported own-volatility result and earlier failed public-data experiments; it is development evidence, not a sealed test or exact reproduction of the unavailable teammate model. The local two-comparison adjustment does not correct all project-wide searching.

## Data, identity and exclusions

Authenticated UMass WRDS queries downloaded 3,743,133 OptionMetrics option-price rows, 50,812 underlying-price rows and 130 complete name-history rows for the 19 selected securities. The vendor data ends August 29, 2025. The query form's conditional monthly-date builder failed, and the server submitted a daily 45–75-DTE superset; the fixed monthly schedule was applied locally before fitting. The raw file and deviation are preserved. The 116 first-session dates independently agree between the original CRSP-derived schedule and WRDS SPY prices.

The raw lookup also returned an unrelated issuer using SPY, indicative intraday/NAV issues and an ex-distribution CAG issue. These were excluded using issuer, CUSIP, class and issue evidence before analysis. Stable SECIDs preserve BLL/BALL, DPS/KDP and KFT/MDLZ history; the repeated current ticker column is not treated as a historical identity map.

Only standard 100-share American PM-settled paired structures with valid positive, non-crossed selection-date quotes and IV are eligible. Rank by nearest 60-day expiry then nearest underlying-close strike, with the prespecified ties. Raw data includes 263 crossed quotes, 16,244 special-settlement rows and contract sizes 10, 64 and an invalid -99 sentinel alongside 100; these were retained in raw data and audited rather than normalized into standard contracts.

There are 2,204 planned issuer-months: 1,990 have selected structures and complete label windows, 195 lack an eligible structure and 19 lack a complete future calendar window. These totals include training, evaluation, SPY and training-boundary omissions. No missing issuer/date is replaced by a different date or company. The frozen data records every omission. The primary evaluation contains all 18 staples firms, 1,095 observations and all six test years, satisfying its coverage gate.

The official OptionMetrics manual confirms study-period option quotes are from 15:59 ET, underlying model input is the official close, and vendor IV is calculated from the bid/ask midpoint using a proprietary CRR-based algorithm for American options. It is **not ask IV**. Quote sizes are not supplied by the inspected form; capacity remains unverified. The full vendor manual, source hashes and field conventions remain local in `data/acquired/wrds_options_20261124/`.

## Independent validation and next test

`src/audit_wrds_volatility_forecast.py` imports no selection or scoring module. It reconstructs all 2,204 eligibility decisions from raw monthly chains and underlying returns; checks exact call/put identities, quote records and time windows; recomputes sample variances using the standard library; fits the three regressions independently via normal equations; verifies all saved predictions, primary/control/yearly losses and both whole-year uncertainty comparisons. The audit passes. Its result is separate from the immutable score file's originally unverified audit flag.

Frozen predictions, results and audit are in `output/wrds_staples_volatility/`. Result SHA256: `97b2a906b940ec20318b4437bcac052397376d8e24d9dca0ded99beff8264f60`.

The [option-account protocol](protocol-wrds-staples-options-account.md) froze the profit test before option payoffs. After sign-in was restored, six successful exports supplied 301,161 daily rows for all 2,294 frozen option IDs. The subsequent account test does not establish profit: 74 completed primary trades lost $28,634 after fees, while unresolved positive bids prevent complete daily valuation and benchmark comparisons. An independent raw-source cash replay reproduces those limitations. See the [trading result](wrds-staples-options-results.md). The volatility forecast result remains separate from the unachieved profitable-edge goal.

I/B/E/S was checked through the signed-in account: WRDS explicitly reports that the institution does not have access. OptionMetrics access does not supply an independent timestamp-matched analyst-consensus benchmark.

```sh
python3 src/audit_wrds_volatility_forecast.py
```

Preserve the first-run preparation and evaluation artifacts; their commands intentionally refuse to overwrite the initial fit or scores. Licensed raw exports remain in ignored local directories, with no credentials or session cookies exported and no broker order placed.
