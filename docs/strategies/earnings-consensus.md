# Earnings consensus and drift

## Abstract

Use pre-release analyst consensus to measure EPS surprise, then test whether historical error can improve forecasts or generate net returns. Company calibration’s small staples gain failed on a broader sample. A pooled correction remains provisional, and the trading tests did not establish an edge.

[Strategy README](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/earnings-consensus) · [All strategies](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/main).

## Research steps

### 1. Measure Walmart’s EPS surprise

Pair issuer-reported adjusted EPS with dated pre-release consensus. In the 60-forecast comparison, adding Walmart’s surprise moved normalized error from 5.10% to 5.14% versus supplier historical bias alone.

[Report](../walmart-consensus-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/f8462b0d26f81a04a3f5641aa5e10157d2618726).
Code: [run_consensus_dolt.py](../../src/run_consensus_dolt.py) · [consensus_fundamentals.py](../../src/consensus_fundamentals.py).

### 2. Add supplier history, revisions and Walmart operating data

Lock the supplier forecast specification and compare consensus, supplier bias, revisions and revisions plus Walmart. On 20 reports after four Walmart events, the last model achieved 7.97% normalized error versus 7.79% for supplier bias alone.

[Report](../supplier-forecast-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/df8f1401e82453e9995360a00d087bc3b6c4476a).
Code: [supplier_forecast_model.py](../../src/supplier_forecast_model.py) · [run_supplier_holdout.py](../../src/run_supplier_holdout.py).

### 3. Calibrate company-specific consensus in staples

Take the median of up to eight past normalized EPS surprises, with at least four comparable reports. In the fixed 42-report retrospective sample, company-equal error fell from 8.45% to 5.50%. A second provider display supported the direction while historical estimate timing and definitions remained incomplete.

[Report](../deeper-strategy-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/bb61739a57ee5a74e61e99cac1d7dbf3e22476a9).
Code: [fresh_consensus_bias.py](../../src/fresh_consensus_bias.py) · [staples_consensus_audit.py](../../src/staples_consensus_audit.py).

### 4. Test earnings anticipation and drift after costs

One account trades before the result and another after the announcement. At 10 bps per side, anticipation earned 0.014% of initial capital versus 2.319% for the same-event long-stock/short-SPY benchmark. The drift account lost 0.471%.

[Report](../earnings-trading-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/15b772a81acaacf46519bb0224fc71fad6d022c0).
Code: [earnings_backtest_core.py](../../src/earnings_backtest_core.py) · [evaluate_earnings_backtest.py](../../src/evaluate_earnings_backtest.py).

### 5. Expand the trading universe

Use a fixed 100-company screen and reconstruct security identities and corporate actions. The conditional signal return of 7.463% trailed BIL at 7.503%. Unknown successor units and bankruptcy recovery limit the exposure-matched comparison.

[Report](../broad-earnings-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/724f6d2c96b1b793af8fca65acc5f793f103d33a).
Code: [broad_earnings_engine.py](../../src/broad_earnings_engine.py) · [broad_earnings_engine_actions.py](../../src/broad_earnings_engine_actions.py).

### 6. Audit estimate timing and accounting basis

Recover pre-release snapshots and original issuer materials. Review forecast-update dates, release clocks and adjusted versus GAAP EPS. Full WRDS estimates entitlement was unavailable in the recorded check. Public-source corroboration did not add approved training records.

[Report](../broad-training-source-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/fb8dfd870a3eaf04498aebd8f9fac909f0f0e788).
Code: [broad_forecast_provenance.py](../../src/broad_forecast_provenance.py) · [broad_forecast_history_inventory.py](../../src/broad_forecast_history_inventory.py).

### 7. Retest company calibration on the broad archive

Evaluate 591 reports across 84 companies. Company correction produced 33.49% normalized error versus 33.38% for unchanged consensus. The fixed timing sensitivity also failed.

[Report](../broad-archive-calibration-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/5734457e1e109f1e94e02ad336fed8583e8d4b7e).
Code: [broad_archive_calibration.py](../../src/broad_archive_calibration.py).

### 8. Test the archive’s recent estimate column

On 365 reports across 80 issuers, the recent estimate produced 34.34% error versus 29.69% for ordinary consensus. The source field carries its own definition and provenance limits.

[Report](../recent-estimate-screen-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/2a6ea98f3d877f2425dedca909834ecb3c1f2f1c).
Code: [recent_estimate_screen.py](../../src/recent_estimate_screen.py).

### 9. Check a shared correction and the release clocks

The post-hoc pooled correction reduced relative error by 3.93% in the consumed broad panel. The clock and EPS-basis inventories leave source questions open. A fresh, fixed sample with matched consensus and issuer actuals is needed to evaluate it prospectively.

[Report](../common-calibration-diagnostic-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/a6a45f00e92e2e9b07518e3a6f7857864cc16ff9).
Code: [common_calibration_diagnostic.py](../../src/common_calibration_diagnostic.py) · [archive_eps_source_agreement.py](../../src/archive_eps_source_agreement.py).

## Reproduction

Run `python3 -m unittest discover -s tests -v` from the repository root. Use the linked reports for point-in-time source requirements, experiment protocols, and local artifact paths. The historical reconstruction can require licensed exports or archived inputs.
