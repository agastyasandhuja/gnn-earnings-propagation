# Earnings spillovers

## Abstract

Test whether an earnings announcement moves economically linked stocks beyond the response of other firms. The chip-sector pilot moved from fundamental surprise to observed returns after hitting consensus-data limits. The sector expansion and Walmart event study did not establish a reliable spillover signal.

[Strategy README](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/earnings-spillovers) · [All strategies](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/main).

## Research steps

### 1. Build the semiconductor event study

Start with 15 issuers and date supplier and customer edges using public disclosures. Use the announcer’s SPY-relative move over sessions 0–1 as the shock and peer excess returns over sessions 2–6 and 2–21 as targets. Compare the announcement-only ridge, directed ridge, one-hop GNN and matched MLP on identical rows. The earlier monthly slope was +0.078 with t = 1.94, driven largely by reversal among unlinked peers. The recovered data leave the original estimate unreproduced.

[Report](../research-report.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/5ee679dda5fbb0c77d833f8787b9a0c14f63ba72).
Code: [analysis.py](../../src/analysis.py) · [gnn.py](../../src/gnn.py) · [event_study.py](../../src/event_study.py).

### 2. Expand to four ecosystems

Use the same question in staples, utilities, healthcare and pharma, and waste and environmental services. Filing dates proxy for announcement timing in this exploratory screen. Graph links worsened forecast error in every ecosystem, and confidence intervals for the one-week linked-peer spreads crossed zero.

[Report](../ecosystem-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/73acc09c20264a3dab0ce7b31ae48182ff1c0982).
Code: [compare_ecosystems.py](../../compare_ecosystems.py).

### 3. Narrow to Walmart and disclosed suppliers

Rebuild Walmart’s release times from issuer evidence and date supplier exposure from disclosures. The focused price event study remained inconclusive. The next strategy changes the signal from price reaction to accounting surprise against consensus.

[Report](../walmart-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/4d1a801d838b513482a1753eea4a82565ef90dcf).
Code: [walmart_suppliers.py](../../src/walmart_suppliers.py).

## Reproduction

Run `python3 -m unittest discover -s tests -v` from the repository root. Use the linked reports for point-in-time source requirements, experiment protocols, and local artifact paths. The historical reconstruction can require licensed exports or archived inputs.
