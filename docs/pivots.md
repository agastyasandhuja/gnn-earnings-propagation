# Strategy branches and experiment commits

Each branch groups a connected run of experiments. Its README gives the abstract and steps. The guides link each step to its methods, results and original commit.

## Earnings spillovers

[Branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/earnings-spillovers) · [Guide](strategies/earnings-spillovers.md).

| Step | Experiment commit | Report |
| --- | --- | --- |
| Build the semiconductor event study | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/5ee679dda5fbb0c77d833f8787b9a0c14f63ba72) | [Report](research-report.md) |
| Expand to four ecosystems | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/73acc09c20264a3dab0ce7b31ae48182ff1c0982) | [Report](ecosystem-results.md) |
| Narrow to Walmart and disclosed suppliers | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/4d1a801d838b513482a1753eea4a82565ef90dcf) | [Report](walmart-results.md) |

## Earnings consensus and drift

[Branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/earnings-consensus) · [Guide](strategies/earnings-consensus.md).

| Step | Experiment commit | Report |
| --- | --- | --- |
| Measure Walmart’s EPS surprise | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/f8462b0d26f81a04a3f5641aa5e10157d2618726) | [Report](walmart-consensus-results.md) |
| Add supplier history, revisions and Walmart operating data | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/df8f1401e82453e9995360a00d087bc3b6c4476a) | [Report](supplier-forecast-results.md) |
| Calibrate company-specific consensus in staples | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/bb61739a57ee5a74e61e99cac1d7dbf3e22476a9) | [Report](deeper-strategy-results.md) |
| Test earnings anticipation and drift after costs | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/15b772a81acaacf46519bb0224fc71fad6d022c0) | [Report](earnings-trading-results.md) |
| Expand the trading universe | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/724f6d2c96b1b793af8fca65acc5f793f103d33a) | [Report](broad-earnings-results.md) |
| Audit estimate timing and accounting basis | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/fb8dfd870a3eaf04498aebd8f9fac909f0f0e788) | [Report](broad-training-source-results.md) |
| Retest company calibration on the broad archive | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/5734457e1e109f1e94e02ad336fed8583e8d4b7e) | [Report](broad-archive-calibration-results.md) |
| Test the archive’s recent estimate column | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/2a6ea98f3d877f2425dedca909834ecb3c1f2f1c) | [Report](recent-estimate-screen-results.md) |
| Check a shared correction and the release clocks | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/a6a45f00e92e2e9b07518e3a6f7857864cc16ff9) | [Report](common-calibration-diagnostic-results.md) |

## Customer signals for supplier returns

[Branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/customer-return-signals) · [Guide](strategies/customer-return-signals.md).

| Step | Experiment commit | Report |
| --- | --- | --- |
| Build the historical relationship graph | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/3340247f9b4969697e7ded40e28771b27e483178) | [Report](wrds-full-company-graph-results.md) |
| Form a customer-momentum portfolio | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/063abeba66e706875b1676b18fa1a9d101306538) | [Report](wrds-customer-momentum-status.md) |
| Move execution to the first session close | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/d10ee2179ad2841291ee2d3e322b1a80ee0338f0) | [Report](wrds-customer-first-close-status.md) |
| Replace momentum with reported customer EPS growth | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/dbe6dc58438fd84e45dd7d659d25238ff615ef7c) | [Report](sec-reported-earnings-graph-results.md) |
| Measure risk-adjusted performance | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/48878544df46c5bfda5214729d163b70299d8d3b) | [Report](fixed-account-factor-diagnostic-results.md) |
| Anchor price reactions to filings and reconstruct proceeds | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/7cc061e59edcb1adb479421bf02a14539c2c3ead) | [Report](filing-customer-reaction-reconstructed-results.md) |

## Network earnings forecasts

[Branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/network-earnings) · [Guide](strategies/network-earnings.md).

| Step | Experiment commit | Report |
| --- | --- | --- |
| Fit a linear next-report growth model | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/feab5bff14ad5c4e25d67c03178223a859f97abb) | [Report](network-next-report-growth-results.md) |
| Fit a fixed nonlinear graph model | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/790ecefe80b0f187fde557baa70b83fd0a44ef07) | [Report](network-nonlinear-growth-results.md) |

## Volatility, options and sizing

[Branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/volatility-options) · [Guide](strategies/volatility-options.md).

| Step | Experiment commit | Report |
| --- | --- | --- |
| Forecast staples volatility | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/7f97fd4a9b797f3bf49ae01e7dc3c75196e8451b) | [Report](wrds-staples-volatility-results.md) |
| Translate the forecast into options trades | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/2c61863a9f74bf99ebac00c31ada2665b916ce37) | [Report](wrds-staples-options-results.md) |
| Check a public pilot and extended SPY history | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/f8dd78b12cd352eab603024bae2b0821693b9dbe) | [Report](extended-options-results.md) |
| Use the forecast to size market exposure | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/8e2e69c7d76e8ca35c0c1e9946f0b46dcd594d5e) | [Report](volatility-allocation-results.md) |

## Systematic portfolio alternatives

[Branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/systematic-trading) · [Guide](strategies/systematic-trading.md).

| Step | Experiment commit | Report |
| --- | --- | --- |
| Test ETF momentum and trend | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/ca97fc2db8786c9af0396a13492ef16ffc1462f8) | [Report](etf-momentum-results.md) |
| Check the published analyst-revision factor | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/02e134069ea611d8702631d9d768bc03ef1e64b3) | [Report](revision-replication-results.md) |
| Check the published inventory-change factor | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/8e7e35a7fe4a4364efbe7802bc7f743640ab05be) | [Report](inventory-change-replication-results.md) |
| Screen cash-secured index put-writing | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/907d85eb959f524e5384e1a8570f6975b517392a) | [Report](putwrite-feasibility-results.md) |

## Fundamental nowcasts and paper forecasts

[Branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/fundamental-forecasts) · [Guide](strategies/fundamental-forecasts.md).

| Step | Experiment commit | Report |
| --- | --- | --- |
| Forecast supplier revenue after Walmart reports | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/529fa0662e21e9491406ea21c35cc1f84a8c3c11) | [Report](supplier-revenue-forecast-results.md) |
| Nowcast Costco EPS from operating data | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/c03b96c7e8fb216e2a8f0a54a28fbe136353d1c5) | [Report](costco-adjusted-operating-nowcast-results.md) |
| Freeze and score prospective paper forecasts | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/de1b9378577f0541adbb7fd6fa37d63cdaab1695) | [Report](first-prospective-eps-result.md) |

## Network momentum and relational GNN

[Branch](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/network-momentum) · [Guide](strategies/network-momentum.md).

| Step | Experiment commit | Report |
| --- | --- | --- |
| Rerun the earnings spillover test on WRDS data | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/d2244f648d6a90b14d206dcb193a311dbeca4a0d) | [Report](../earnings_wrds/docs/earnings_propagation_results.pdf) |
| Build the monthly panel and three graphs | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/f1235270947f053bfb2424d8e7f196fbab540683) | [Report](../network_momentum/README.md) |
| Test network momentum | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/3c02e0bb0221e8a80294e2cb6f20ae8d6e1b9cbc) | [Report](../network_momentum/docs/network_momentum_preregistration.md) |
| Rank stocks with a relational GNN | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/ab1a837329000241852533cb6d1ab02d7f88f674) | [Report](../network_momentum/docs/gnn_v2_preregistration.md) |
| Test portfolios after costs | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/ddd403cb7c83459f7d6468e4ef09958937f4d62c) | [Report](../network_momentum/README.md) |
| Run the pre-registered round 2 | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/c431b73ae38c165d5478218105035adeb6c32ac8) | [Report](../network_momentum/docs/alpha_round2_preregistration.md) |
| Run the live paper portfolio | [Commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/37545db729ab2d16ca170679f948b8a3274c5ae5) | [Report](../network_momentum/docs/IMPLEMENTATION.md) |

The historical commits reconstruct the experiment sequence. See the [research timeline](research-log.md) for dates, evidence and source follow-ups.
