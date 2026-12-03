# Network momentum and relational GNN

## Abstract

Move from single earnings events to a monthly cross-section of about 2,200 US stocks (2005–2025). Test whether last month's returns of a stock's industry peers and Revere supply-chain partners predict its next-month return, then rank stocks with a relational graph attention network. Peer and partner signals predict returns, and supply-chain links add information beyond industry and price-similarity graphs. The GNN beats a linear model on the same features but not the same network without the graph. Only a volatility-managed market-neutral book cleared its pre-registered alpha bar, and narrowly.

[Strategy README](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/network-momentum/network_momentum) · [All strategies](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/main).

## Research steps

### 1. Rerun the earnings spillover test on WRDS data

Rebuild the semiconductor event study from CRSP returns, Compustat report dates and Revere links, then widen it. The 15-firm pilot gives a linked-minus-unlinked slope of 0.078 (t 1.94, 96.6% of graph relabels). With 39 firms it falls to 0.004 (t 0.22). A same-group control removes it, and the pre-registered healthcare replication fails (t 0.60).

[Folder](../../earnings_wrds/README.md) · [Results PDF](../../earnings_wrds/docs/earnings_propagation_results.pdf) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/d2244f648d6a90b14d206dcb193a311dbeca4a0d).
Code: [step4_event_level.py](../../earnings_wrds/step4_event_level.py) · [step7_same_group.py](../../earnings_wrds/step7_same_group.py) · [run.py](../../earnings_wrds/run.py).

### 2. Build the monthly panel and three graphs

Form a monthly universe of US common stocks priced at $5 or more and above the NYSE 10th size percentile. Include delisting returns. Build three graphs: top-10 return-correlation neighbors, SIC3 industry, and Revere customer/supplier/competitor links matched by 8-digit CUSIP. Each signal is the neighbors' average return over the previous month.

[Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/f1235270947f053bfb2424d8e7f196fbab540683).
Code: [nm_pull.py](../../network_momentum/nm_pull.py) · [nm_build.py](../../network_momentum/nm_build.py).

### 3. Test network momentum

Run Fama-MacBeth regressions with Newey-West t-statistics and own-return controls. Industry peers give t 3.76 and supply-chain partners t 3.19. Supply-chain links beyond the industry and learned graphs give t 2.48, beating all 200 degree-preserving placebo graphs. The effect is concentrated in smaller stocks and weaker after 2015. A 3-month hold reduces turnover, but net t is 1.71, below the pre-registered bar of 2.

[Protocol](../../network_momentum/docs/network_momentum_preregistration.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/3c02e0bb0221e8a80294e2cb6f20ae8d6e1b9cbc).
Code: [nm_tests.py](../../network_momentum/nm_tests.py) · [nm_extra.py](../../network_momentum/nm_extra.py) · [nm_turnover.py](../../network_momentum/nm_turnover.py).

### 4. Rank stocks with a relational GNN

Use nine stock features and five relations (learned correlation, customer, supplier, competitor, industry) with relation-level attention. Train with a rank-IC loss, walk-forward by year 2010–2025, 5 seeds. Out-of-sample rank IC is 0.035 (t 4.85), with positive validation IC in 15 of 16 years. The GNN beats a linear model on the same features (t 2.68) but not the same network without graph messages (t 0.56).

[Protocol](../../network_momentum/docs/gnn_v2_preregistration.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/ab1a837329000241852533cb6d1ab02d7f88f674).
Code: [nm_build2.py](../../network_momentum/nm_build2.py) · [nm_gnn2.py](../../network_momentum/nm_gnn2.py).

### 5. Test portfolios after costs

Hold deciles for three months with overlapping cohorts, at 10 bp per side. The long-only top decile has a Sharpe ratio of 0.70, versus 0.60 for the equal-weight universe and 0.92 for SPY; its six-factor alpha t is −0.61. The long-short spread earns a 0.32% monthly alpha (t 1.55). A GNN trained on factor- and industry-adjusted returns does worse (t 0.87).

[Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/ddd403cb7c83459f7d6468e4ef09958937f4d62c).
Code: [nm_portfolio.py](../../network_momentum/nm_portfolio.py) · [nm_alpha_target.py](../../network_momentum/nm_alpha_target.py) · [nm_alpha_portfolio.py](../../network_momentum/nm_alpha_portfolio.py).

### 6. Run the pre-registered round 2

Run two Holm-corrected tests. Test A scales the long-short book to 10% volatility: Sharpe 0.39, maximum drawdown −27% and six-factor alpha t 2.00. Test B finds that customers' returns predict the supplier's next-month return (t 2.77), while the reverse direction does not (t 0.27). Test B is a cross-sectional slope. It is consistent with the long-only customer-momentum accounts in the customer-signals strategy, which trail the market.

[Protocol](../../network_momentum/docs/alpha_round2_preregistration.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/c431b73ae38c165d5478218105035adeb6c32ac8).
Code: [nm_round2.py](../../network_momentum/nm_round2.py).

### 7. Run the live paper portfolio

Rebuild the latest month, score it with the trained GNN, and write the target book and a paper-trading log. Score the log once CRSP covers the holding months.

[Runbook](../../network_momentum/docs/IMPLEMENTATION.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/37545db729ab2d16ca170679f948b8a3274c5ae5).
Code: [nm_live_book.py](../../network_momentum/nm_live_book.py) · [nm_paper_eval.py](../../network_momentum/nm_paper_eval.py).

## Reproduction

Each folder's README lists its commands. The runs need a WRDS login (`WRDS_USER`) and write licensed data to local, gitignored directories. A full rerun on 2026-12-02 reproduced every reported number.
