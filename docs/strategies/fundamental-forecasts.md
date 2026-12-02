# Fundamental nowcasts and paper forecasts

## Abstract

Model supplier revenue and issuer EPS from operating disclosures, then freeze forecasts and benchmarks ahead of releases. Walmart operating inputs worsened the revenue forecast, Costco’s adjusted nowcast trailed consensus, and the archived paper record contains one favorable scored case.

[Strategy README](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/fundamental-forecasts) · [All strategies](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/main).

## Research steps

### 1. Forecast supplier revenue after Walmart reports

Build an original-release revenue panel and compare own-information and Walmart-augmented models. Train on 81 earlier reports and score 42 later reports. On 40 matched cases the customer-model error was 2.0843% versus 1.4685% for later consensus. Own information alone also beat the customer model.

[Report](../supplier-revenue-forecast-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/529fa0662e21e9491406ea21c35cc1f84a8c3c11).
Code: [supplier_revenue_forecast.py](../../src/supplier_revenue_forecast.py) · [bridge_supplier_quarterly_revenue_v2.py](../../src/bridge_supplier_quarterly_revenue_v2.py).

### 2. Nowcast Costco EPS from operating data

Align monthly sales to the fiscal quarter, reconstruct public operating rows and reconcile GAAP and adjusted EPS. The structural GAAP model beat a weak seasonal baseline. Across five adjusted cases, nowcast MAE was $0.1607 versus analyst MAE of $0.1200.

[Report](../costco-adjusted-operating-nowcast-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/c03b96c7e8fb216e2a8f0a54a28fbe136353d1c5).
Code: [costco_structural_nowcast.py](../../src/costco_structural_nowcast.py) · [costco_adjusted_operating_nowcast.py](../../src/costco_adjusted_operating_nowcast.py).

### 3. Freeze and score prospective paper forecasts

Record estimate vintage, issuer release schedule, target accounting basis and an immutable forecast and benchmark before release. Smucker was forecast at $2.623 against a $2.50 archived estimate and reported $3.20 adjusted EPS. The resulting $0.577 forecast error beat the benchmark’s $0.700 in one case. Keep distinct Kroger and Costco targets and any later benchmarks identifiable in the ledger.

[Report](../first-prospective-eps-result.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/de1b9378577f0541adbb7fd6fa37d63cdaab1695).
Code: [paper_eps_forecasts.py](../../src/paper_eps_forecasts.py) · [issue_costco_live_provider_forecast_20261127.py](../../src/issue_costco_live_provider_forecast_20261127.py).

## Reproduction

Run `python3 -m unittest discover -s tests -v` from the repository root. Use the linked reports for point-in-time source requirements, experiment protocols, and local artifact paths. The historical reconstruction can require licensed exports or archived inputs.
