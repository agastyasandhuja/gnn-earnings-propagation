# Volatility, options and sizing

## Abstract

Forecast how much a stock will move, then test the value of the forecast through spread-aware option execution and position sizing. The staples forecast improved on implied volatility. Option costs, missing marks and simpler allocation baselines kept that gain from establishing a trading edge.

[Strategy README](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/volatility-options) · [All strategies](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/main).

## Research steps

### 1. Forecast staples volatility

Compare implied volatility alone with a model that also uses the stock’s own recent volatility. The fixed development panel included 1,095 evaluation observations and improved QLIKE by 1.30%.

[Report](../wrds-staples-volatility-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/7f97fd4a9b797f3bf49ae01e7dc3c75196e8451b).
Code: [wrds_volatility_forecast.py](../../src/wrds_volatility_forecast.py).

### 2. Translate the forecast into options trades

Use exact contracts, entry asks, exit bids and fees. The 74 completed primary trades lost $28,634 after fees. Missing held quotes prevent a complete account return. A larger bid diagnostic shows materially worse results than midpoint marks.

[Report](../wrds-staples-options-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/2c61863a9f74bf99ebac00c31ada2665b916ce37).
Code: [wrds_options_account.py](../../src/wrds_options_account.py) · [wrds_zero_bid_diagnostic.py](../../src/wrds_zero_bid_diagnostic.py).

### 3. Check a public pilot and extended SPY history

Compare paper option signals against a cash account using bounded public and recorded-bid sources. The original pilot gained only $25.49 over BIL on $100,000 from one fill. The generic-IV extension had incomplete marks and weak incremental returns.

[Report](../extended-options-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/f8dd78b12cd352eab603024bae2b0821693b9dbe).
Code: [volatility_options_pilot.py](../../src/volatility_options_pilot.py) · [options_recorded_bid_engine.py](../../src/options_recorded_bid_engine.py) · [extended_options_screen.py](../../src/extended_options_screen.py).

### 4. Use the forecast to size market exposure

Train on 2010–2016 and test on 2017–2023. IV plus own history earned 9.1092% CAGR, below IV alone at 9.1358% and own history alone at 9.3062%. Lower drawdown versus a static mix remains a separate risk observation.

[Report](../volatility-allocation-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/8e2e69c7d76e8ca35c0c1e9946f0b46dcd594d5e).
Code: [volatility_allocation.py](../../src/volatility_allocation.py).

## Reproduction

Run `python3 -m unittest discover -s tests -v` from the repository root. Use the linked reports for point-in-time source requirements, experiment protocols, and local artifact paths. The historical reconstruction can require licensed exports or archived inputs.
