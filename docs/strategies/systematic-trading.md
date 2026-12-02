# Systematic portfolio alternatives

## Abstract

Test independent, fixed alternatives to the event and network signals. ETF rules, published analyst revision and inventory factors, and index put-writing each face a preselected benchmark. None cleared its comparison and uncertainty requirements.

[Strategy README](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/systematic-trading) · [All strategies](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/main).

## Research steps

### 1. Test ETF momentum and trend

Screen sector momentum and a five-asset trend rule using modeled rebalancing costs and fixed comparisons. The sector rule’s primary CAGR exceeded the risk-matched comparison, but the interval crossed zero and validation underperformed. The five-asset trend failed the joint screen.

[Report](../etf-momentum-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/ca97fc2db8786c9af0396a13492ef16ffc1462f8).
Code: [run_etf_research.py](../../src/run_etf_research.py) · [rotation_engine.py](../../src/rotation_engine.py).

### 2. Check the published analyst-revision factor

Evaluate the preselected Re1 academic portfolio. Recent modeled CAGR was 4.01% versus bills at 1.91%, with a −3.94 to +9.80 percentage point excess-return interval. Actual turnover and borrow remain unverified.

[Report](../revision-replication-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/02e134069ea611d8702631d9d768bc03ef1e64b3).
Code: [revision_replication.py](../../src/revision_replication.py).

### 3. Check the published inventory-change factor

Evaluate the fixed Ivc academic portfolio. The recent gross CAGR was −2.22% and the assumed-cost CAGR was −4.65% against bills at +1.91%. These are modeled portfolio results.

[Report](../inventory-change-replication-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/8e7e35a7fe4a4364efbe7802bc7f743640ab05be).
Code: [inventory_change_replication.py](../../src/inventory_change_replication.py).

### 4. Screen cash-secured index put-writing

Compare the Cboe PUT series with a stock/cash mix fixed using training-period beta. In 2015–2025, the cost sensitivity earned 7.57% annually versus 9.52% for the benchmark. The gross series also trailed, and the fixed return and alpha hurdles failed.

[Report](../putwrite-feasibility-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/907d85eb959f524e5384e1a8570f6975b517392a).
Code: [putwrite_feasibility.py](../../src/putwrite_feasibility.py).

## Reproduction

Run `python3 -m unittest discover -s tests -v` from the repository root. Use the linked reports for point-in-time source requirements, experiment protocols, and local artifact paths. The historical reconstruction can require licensed exports or archived inputs.
