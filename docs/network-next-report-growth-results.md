# The linear network term adds too little forecasting value

The independent audit confirms that the fixed network-earnings forecast **did not pass** its candidate criteria. Adding customer earnings to an own-history/industry/price model reduces recent squared prediction error by only **0.14%**. The adjusted uncertainty limit includes no improvement, and the earlier-period result is slightly worse with the network term.

| Later-period test, 2019–2025 | Issuer-equal MSE | Issuer-equal MAE |
|---|---:|---:|
| Zero-growth forecast | 0.279802 | 0.393425 |
| Own-growth persistence | 0.374158 | 0.407149 |
| Current industry growth | 0.271318 | 0.391185 |
| Own history, industry and price controls | 0.245716 | 0.362974 |
| Same model plus customer earnings | 0.245366 | 0.362913 |

The primary test contains **10,914 reports across1,477 issuers and28 calendar quarters**, trained on11,332 earlier available targets. Network MSE improvement over the nested baseline is0.1424%, below the fixed1% materiality threshold. MAE improves by just0.01685%. The one-sided98.75% block-bootstrap lower bound on MSE improvement is **-0.000005558**, failing the family-adjusted positive-bound requirement. In2013–2018, the network term worsens MSE by0.0404%; no consistent added value is established.

The plain statistical baseline does improve on naive forecasting: its primary MSE is12.18% below zero growth and its MAE is7.74% lower. That gain comes largely from own history, industry and price controls. It must not be attributed to the company graph.

## Meaning and limits

The predicted quantity is **bounded year-over-year reported GAAP EPS growth**, not dollar EPS, analyst-consensus error or a stock-price move. Sign changes saturate the growth measure, so these predictions cannot always be inverted into dollar earnings. This test does not show that a model beats analysts, and a profitable trading edge remains unverified.

The dataset retains37,228 earliest issuer/report snapshots and22,316 verified forward-quarter labels. Each issuer/current report appears once, using the first eligible monthly signal and numerical stock-ID tie-break. Forecasts precede the target quarter end and its public report. The next intended report is selected before checking target quality; unsupported quarters are not skipped to a favorable later report. Missing Q4/10-K periods are not invented. Exclusions remain in the dataset coverage record. All income/alternate-EPS source limitations from the prior screen still apply, including conditional coverage and omitted valid-but-discordant/zero EPS cases.

Both phases use fixed OLS specifications, train-only transformations, training-only industry indicators, known-range clipping, and no parameter, company, sector or horizon search. The primary model is fit through2018; the earlier stability model is fit through2012. Decisions before each fit cutoff are excluded. Uncertainty uses5000 common four-calendar-quarter moving-block draws, seed17, with four-comparison adjustment. These historical outcomes have now been used for this test and are not a pristine holdout for later model choices.

## Verification and artifacts

All229 project tests passed before assembly/scoring. An independent auditor reconstructed **all37,228 first snapshots and22,316 forward labels** from SQL window selection, original reports and raw source controls, without importing the new preparation/forecast implementation. It independently refit with SciPy, reproduced every stored forecast to less than4e-15, recalculated issuer-equal losses, separately generated the common block draws and confirmed both nonpassing candidate decisions. The initial inherited Intel-only SciPy import failure and the project-local native repair are preserved; model/data/rules were unchanged.

Results, predictions, coefficients, input freezes, draw matrices and the independent audit are in `output/network_next_report_growth_v1/`. The fixed protocol is [here](protocol-network-next-report-growth.md). No new trade, external message, prospective score or GNN training was performed in this linear experiment.

The inference is narrow: **the average customer-earnings signal offers little useful linear information beyond those controls**. A nonlinear network mechanism would need its own fixed test against a matched-capacity non-network/mean-aggregation model. It cannot claim success by beating only the weaker zero or persistence forecasts. Even a positive growth-model result would require actual EPS-level/consensus and prospective validation before satisfying the original objective.
