# Network momentum and relational GNN

## Abstract

Move from single earnings events to a monthly cross-section of about 2,200 US stocks (2005–2025). Test whether last month's returns of a stock's industry peers and Revere supply-chain partners predict its next-month return, then rank stocks with a relational graph attention network. Peer and partner signals predict returns, and supply-chain links add information beyond industry and price-similarity graphs. The GNN beats a linear model on the same features but not the same network without the graph. Only a volatility-managed market-neutral book cleared its pre-registered alpha bar, and narrowly.

## Steps

1. Rerun the earnings spillover test on WRDS data. [Report](earnings_wrds/docs/earnings_propagation_results.pdf).
2. Build the monthly panel and three graphs. [Code](network_momentum/nm_build.py).
3. Test network momentum. [Protocol and results](network_momentum/docs/network_momentum_preregistration.md).
4. Rank stocks with a relational GNN. [Protocol and results](network_momentum/docs/gnn_v2_preregistration.md).
5. Test portfolios after costs. [Results](network_momentum/README.md).
6. Run the pre-registered round 2. [Protocol and results](network_momentum/docs/alpha_round2_preregistration.md).
7. Run the live paper portfolio. [Runbook](network_momentum/docs/IMPLEMENTATION.md).

[Detailed strategy guide](docs/strategies/network-momentum.md) · [All strategies](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/main).
