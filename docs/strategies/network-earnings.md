# Network earnings forecasts

## Abstract

Use the same dated supplier network to forecast the next fundamental report instead of forming a stock portfolio. The customer signal added little to a linear model, and the nonlinear GNN underperformed the augmented linear comparison.

[Strategy README](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/network-earnings) · [All strategies](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/main).

## Research steps

### 1. Fit a linear next-report growth model

Forecast bounded GAAP EPS growth with own history, industry and price features, then add dated customer earnings. The panel contains 22,316 verified forward-quarter labels. Recent issuer-weighted MSE improved 0.1424%, below the 1% gate with an uncertainty bound crossing zero.

[Report](../network-next-report-growth-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/feab5bff14ad5c4e25d67c03178223a859f97abb).
Code: [network_next_report_forecast.py](../../src/network_next_report_forecast.py).

### 2. Fit a fixed nonlinear graph model

Encode dated customer observations with one-hop directed aggregation. Train paired neural mean and graph models across three fixed seeds and two temporal fits, using 30 epochs each. Recent GNN MSE improved 0.3841% versus matched neural mean, while exceeding the augmented linear model’s MSE by 5.1064%. Independent checkpoint replay verified the recorded scores.

[Report](../network-nonlinear-growth-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/790ecefe80b0f187fde557baa70b83fd0a44ef07).
Code: [train_network_nonlinear.py](../../src/train_network_nonlinear.py) · [audit_network_nonlinear.py](../../src/audit_network_nonlinear.py).

## Reproduction

Run `python3 -m unittest discover -s tests -v` from the repository root. Use the linked reports for point-in-time source requirements, experiment protocols, and local artifact paths. The historical reconstruction can require licensed exports or archived inputs.
