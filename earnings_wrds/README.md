# Earnings spillovers on WRDS data (CRSP, Compustat, FactSet Revere, OptionMetrics)

This folder reruns the original semiconductor earnings-spillover test on licensed WRDS data, then widens it. It
complements the public-data studies in `../src` and `../docs/research-report.md`, and supplies CRSP returns and
Compustat report dates where those are marked pending. The conclusion matches the four-ecosystem screen: the
earnings version of the idea does not hold up. The monthly follow-up that does is in `../network_momentum/`.

The full write-up is `docs/earnings_propagation_results.pdf`.

## Results

| Question | Result | Key number |
|---|---|---|
| 15 chip stocks: linked minus unlinked partner drift, days 2-21 | Borderline | slope 0.078, t 1.94, beats 96.6% of random graphs |
| Same test on 39 firms (+ data-center customers, small suppliers) | Gone | slope 0.004, t 0.22, beats 53.2% |
| Linked vs similar unlinked firms (same-group control) | Gone | slope -0.014, beats 21.8% |
| Healthcare replication (pre-registered, 44 firms) | Not met | slope 0.020, t 0.60, beats 75% |
| Options-implied surprise instead of the price reaction | No change | |
| A 1-2 day lag to trade | None | partners move the same 2 days as the reporter |
| Walk-forward model with link terms (2019-2025) | Adds nothing | out-of-sample R2 1.17% vs 1.23% without links |
| Three further graph hypotheses (early-reporter transfer, quarterly momentum, volatility spillover) | All null | |
| GNN for volatility forecasting (pre-registered) | Not met | a random graph does as well as the real one |

## Layout and running

Run from this folder. `config.py` sets the universe (`UNIVERSE=healthcare` switches to the healthcare set) and reads
`WRDS_USER` from the environment. Outputs go to `data/` (or `data_healthcare/`), which is gitignored because the
data is licensed to UMass.

```sh
export WRDS_USER=<your WRDS username>
python run.py pull     # idmap, step1_pull, step1_options, step2_edges (one WRDS connection)
python run.py build    # step2_clean, step3_*, step8_snapshots, step9_panel
python run.py test     # step4-step19
```

- `step4_event_level.py` to `step7_same_group.py`: the event study, robustness, segment split and same-group control.
- `step10_baseline.py`, `step11_options_tests.py`: the walk-forward model and the options-implied surprise.
- `step12` to `step19`: follow-up hypotheses, each specified before it was run.
- `gnn.py`: a numpy GraphSAGE used in `step18_gnn_vol.py`.
- `docs/healthcare_preregistration.md`: the healthcare protocol.
- `docs/make_report.py`: builds the PDF (reportlab).
