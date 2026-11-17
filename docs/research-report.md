# Earnings spillovers in the semiconductor supply chain

*UMass Quant Club research report · Historical results pending*

## Abstract

Can a semiconductor firm's earnings announcement help forecast the subsequent returns of its suppliers and customers? The project measures the source firm's two-session return relative to SPY and tests for incremental information in disclosed supply-chain links. We assembled a dated public graph for the 15 companies in the project's original universe. It contains 44 unique typed relationships supported by 60 dated confirmations. The reproducible analysis covers five- and 20-session forecasts, event-level spillover regressions, and graph placebo tests. The earlier project notes report a near-zero weekly difference and a positive monthly difference between linked and unlinked peers. The CRSP returns and Compustat release dates needed to evaluate the public graph and reproduce the earlier results remain pending.

## Research question

Earnings releases can update investors' expectations for companies exposed to the same products, spending cycles, or demand. The supply-chain hypothesis predicts an incremental response for firms with disclosed customer or supplier links, beyond the response of other semiconductor stocks to the same announcement. The forecasting question is whether that extra information persists after the announcer's initial return is observable. The model question is whether graph propagation adds predictive value beyond conventional models with identical time and feature information. [Intra-industry earnings information transfer, Foster (1981)](https://www.sciencedirect.com/science/article/pii/0165410181900033) · [Economic links and predictable returns, Cohen and Frazzini (2008)](https://pages.stern.nyu.edu/~afrazzin/pdf/Economic%20Links%20and%20Predictable%20Returns%20-%20Cohen%20and%20Frazzini.pdf) · [Supply-chain earnings information transfer, Pandit, Wasley, and Zach (2011)](https://doi.org/10.1111/j.1911-3846.2011.01092.x)

The original plan measured the difference between earnings or revenue as reported and a pre-announcement model forecast. For the pilot, the team switched to an announcement return because analyst consensus was unavailable and the split-adjusted year-over-year EPS change had a reported rank correlation of 0.05 with the source stock's announcement move. The return proxy also reflects guidance, common news and market expectations. Testing whether fundamental surprises drive spillovers requires separate as-reported releases or valid as-of data.

## Universe and public graph

The 15-firm U.S.-listed universe is ADI, AMAT, AMD, ASML, AVGO, GFS, INTC, KLAC, LRCX, MRVL, MU, NVDA, QCOM, TSM and TXN. The recovered identifier export maps tickers to CRSP PERMNO and Compustat GVKEY. The return cohort begins in 2018. GFS can enter only after its 2021 listing. The semiconductor universe was selected retrospectively, so membership and survivorship can affect generalization. [Data audit](data-audit.md)

| Relation | Unique relationships | Direction | Evidence example |
|---|---:|---|---|
| Supply | 14 | Supplier to customer | Lam Research identifies Intel, Micron and TSMC as significant customers. [Lam FY2023 Form 10-K](https://www.sec.gov/Archives/edgar/data/707549/000070754923000102/lrcx-20230625.htm) |
| Manufacturing | 10 | Fabricator to client | AMD identifies TSMC and GlobalFoundries as wafer manufacturers for different process nodes. [AMD FY2024 Form 10-K](https://www.sec.gov/Archives/edgar/data/2488/000000248825000012/amd-20241228.htm) |
| Competitor | 20 | Symmetric | Intel identifies TSMC and GlobalFoundries as foundry competitors. [Intel FY2024 Form 10-K](https://www.sec.gov/Archives/edgar/data/50863/000005086325000009/intc-20241228.htm) |

All 15 companies participate in the [disclosed network](../data/public_graph/graph_2025.svg). Under the open-end convention, 32 typed relationships are available at year-end 2018, 37 at year-end 2021 and 44 at year-end 2025. These issuer-level counts include pre-listing disclosures for GFS. A row in the [evidence ledger](../data/curated/relationship_evidence.csv) records one claim and its source URL, publication date, and modeling availability date. Repeated confirmations strengthen the provenance of a relationship. They do not create additional edges for the same snapshot. Date-only disclosures enter one calendar day after publication. The file leaves termination blank where the public record does not establish an end, and the graph carries such edges forward. Historical snapshots use the earliest available cited disclosure for each relationship and assume continuity beyond the source dates. Missing links reflect disclosure and coverage limits.

The recovered NVIDIA-centered Revere file contains 3,989 records and 29 normalized supply/customer rows matching the cohort after alias resolution. This material supports cross-checks. The public graph has an independent construction and can support a new empirical test. Reproducing the exact earlier estimate requires the earlier reviewed graph and original event panel. [Data audit](data-audit.md) · [Methodology audit](methodology-audit.md)

### Timing cross-check

NVIDIA's May 2002 filing already identified TSMC as its principal graphics-chip fabricator, before the Revere coverage boundary in April 2003. The NVIDIA filing accepted at 16:31 on February 28, 2018 also named Micron as a memory supplier. The recovered Revere supplier row starts March 20, 2018. The dates demonstrate why vendor effective date and public availability need separate fields. TSMC's reported 17% and 20% sales shares for NVIDIA refer to 2001 and 2002 and are historical concentration figures. [NVIDIA FY2002 Form 10-K](https://www.sec.gov/Archives/edgar/data/1045810/000101287002002262/d10k.htm) · [NVIDIA FY2018 EDGAR index](https://www.sec.gov/Archives/edgar/data/1045810/000104581018000010/0001045810-18-000010-index.htm) · [TSMC Form F-3/A](https://www.sec.gov/Archives/edgar/data/1046179/000095016803002298/df3a.htm)

## Event design and evaluation

For dates without release timestamps, day 0 is the first trading session on or after Compustat RDQ. The source reaction covers sessions 0 and 1 and becomes observable by the day 1 close. Forecast targets are recipients' SPY-relative returns in sessions 2–6 and 2–21. The CLI supports the difference between simple cumulative stock/SPY returns and the corresponding log-relative convention. The earlier notes do not pin the exact convention. For trading, a next-session entry would require executable prices and may miss the overnight move after the decision.

The descriptive event study gives equal weight to each source announcement with at least one linked and one unlinked peer with complete return windows. It regresses the mean return for each group and their difference on the source reaction. It reports both directions, two- and three-month moving calendar-block confidence intervals, leave-one-announcer-out estimates, and whole-graph relabel placebos. A placebo sensitivity keeps the observed eligible event set fixed across valid draws. The reported null distribution still depends on company exchangeability. The estimated contrast can reflect shared industry exposures or news and supports a predictive interpretation.

The predictive baseline uses lagged recipient excess return and lagged SPY return. The next model adds the announcer reaction. The directed-edge model adds supplier-to-customer and customer-to-supplier indicators and their interactions with the reaction. This model uses the supply and manufacturing relations in the public graph. A shallow relational GNN propagates the observed source reaction one hop, using separate incoming and outgoing supply-chain messages. It normalizes messages by the recipient's active degree in each direction and combines them with the recipient history, market history and source reaction using a shared nonlinear readout. Supply and manufacturing relations contribute to the same directional channels. A matched MLP keeps the same neural architecture and suppresses both graph message inputs. Across models, the information cutoff and event-peer rows are identical. Predictions use expanding annual folds keyed to decision date, with training outcomes ending before the first held-out decision. MAE, RMSE, and sign accuracy use the same held-out rows, with zero as a separate sign. Rank IC averages within-event Spearman correlations across events with at least three peers and nonconstant outcomes and predictions. Report the eligible event count per model. Paired MAE intervals resample calendar quarters for the directed-edge ridge versus the announcement-only ridge and for the GNN versus both the directed-edge ridge and the matched MLP. The predictive relabel placebo tests the directed-edge ridge against the announcement-only ridge. A separate pre-event-estimated sector/factor specification and recipient earnings overlap checks remain valuable for interpretation. [Evaluation details](methodology-audit.md) · [Software verification](verification.md) · [Relational event propagation precedent, Xu et al. (2021)](https://arxiv.org/abs/2102.07372)

## Previously reported historical results

| Outcome | Linked slope | Unlinked slope | Linked minus unlinked | t-statistic |
|---|---:|---:|---:|---:|
| Days 2–6 | −0.059 implied | −0.056 | −0.003 | −0.14 |
| Days 2–21 | +0.009 | −0.069 | +0.078 | 1.94 |

The monthly slope implies a linked-minus-unlinked difference of 0.78 percentage points for a 10-percentage-point source move. The unlinked group's reversal supplies most of that contrast. The earlier pilot reports that the observed monthly slope exceeded 96.6% of 500 graph relabels. It reports 570 constructed input events but gives no eligible regression count after the analysis-period and peer filters. These estimates have not been reproduced. Overlapping windows and post hoc selection of the longer horizon constrain inference.

## Historical results to populate after data handoff

| Output | Result | Required reporting |
|---|---|---|
| Sample reconciliation | Pending CRSP and Compustat exports | Counts by issuer, year, window and graph. Show missing events and returns, two-group eligibility, and overlap with recipient earnings. |
| Historical reproduction | Pending original full-universe graph and source datasets | Linked and unlinked slopes, difference, uncertainty, and placebo percentile by horizon. State arithmetic or log benchmark construction. |
| Public-graph event study | Pending prices and earnings dates | Same metrics plus sensitivity to link staleness, leave-one-announcer-out, and benchmark specification. |
| Out-of-sample forecast comparison | Pending prices and earnings dates | MAE and RMSE, directional accuracy, rank IC, and paired calendar-block differences versus the same-row baselines. |
| Economic significance | Conditional on independently withheld predictive evidence | Next-session execution, costs, short availability, turnover, risk and capacity. |

The public graph and event-study code are ready for the historical inputs. Generated fixtures exercise the timing, model and inference paths as software tests. The investment question remains open.
