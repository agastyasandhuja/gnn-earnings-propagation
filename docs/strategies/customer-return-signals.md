# Customer signals for supplier returns

## Abstract

Scale up from public links to historical Revere relationships, then trade on customer price momentum, reported earnings growth and filing-anchored price reactions. The larger graph enabled stronger stock-account tests. Their usable comparisons did not establish positive incremental returns.

[Strategy README](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/customer-return-signals) · [All strategies](https://github.com/agastyasandhuja/gnn-earnings-propagation/tree/main).

## Research steps

### 1. Build the historical relationship graph

Normalize dated supplier/customer claims and resolve historical company and security identities. The source export yields 1.59 million distinct historical pairs, including private or unpriced companies. Use lagged graph snapshots for signal formation.

[Report](../wrds-full-company-graph-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/3340247f9b4969697e7ded40e28771b27e483178).
Code: [build_wrds_company_graph.py](../../src/build_wrds_company_graph.py) · [audit_wrds_company_graph.py](../../src/audit_wrds_company_graph.py).

### 2. Form a customer-momentum portfolio

Aggregate customer returns for each eligible supplier, compare industry-adjusted scores and form dated portfolios after costs. In the hypothetical merger-receipt sensitivity, annualized net return was about 8.6% versus 15.6% for the market. Original accounts retain unresolved corporate actions.

[Report](../wrds-customer-momentum-status.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/063abeba66e706875b1676b18fa1a9d101306538).
Code: [wrds_customer_momentum_prepare_v2.py](../../src/wrds_customer_momentum_prepare_v2.py) · [wrds_customer_momentum_accounts_recovered.py](../../src/wrds_customer_momentum_accounts_recovered.py).

### 3. Move execution to the first session close

Keep the signal formation and change entry to the next month’s first close. Existing holdings earn the first session, and new holdings earn the remaining month. Validation net CAGR was 6.09% versus 9.79% for the market. The recent account still stops at an unresolved terminal event.

[Report](../wrds-customer-first-close-status.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/d10ee2179ad2841291ee2d3e322b1a80ee0338f0).
Code: [wrds_customer_first_close_accounts.py](../../src/wrds_customer_first_close_accounts.py) · [wrds_customer_first_close_daily_v2.py](../../src/wrds_customer_first_close_daily_v2.py).

### 4. Replace momentum with reported customer EPS growth

Compute bounded year-over-year GAAP EPS growth from original SEC filings, screen ambiguous accounting fields and compare customer earnings with own earnings and price controls. The 82-month verified recent prefix earned 10.57% annualized versus 15.93% for the identical market window.

[Report](../sec-reported-earnings-graph-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/dbe6dc58438fd84e45dd7d659d25238ff615ef7c).
Code: [sec_reported_earnings.py](../../src/sec_reported_earnings.py) · [run_sec_income_screened_graph_v5.py](../../src/run_sec_income_screened_graph_v5.py) · [evaluate_sec_earnings_graph.py](../../src/evaluate_sec_earnings_graph.py).

### 5. Measure risk-adjusted performance

Regress fixed account excess returns on six factors using fixed HAC lags. The complete recent own-earnings book had 12.43% net CAGR and a negative factor intercept. None met the fixed alpha hurdle and uncertainty criteria.

[Report](../fixed-account-factor-diagnostic-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/48878544df46c5bfda5214729d163b70299d8d3b).
Code: [fixed_account_factor_diagnostic.py](../../src/fixed_account_factor_diagnostic.py).

### 6. Anchor price reactions to filings and reconstruct proceeds

Rebuild portfolios using filing-anchored customer price reactions, dated corporate entitlements and documented execution assumptions. The recent conditional customer account earned −1.904% CAGR versus +0.531% matched. The zero-cost comparison also failed.

[Report](../filing-customer-reaction-reconstructed-results.md) · [Experiment commit](https://github.com/agastyasandhuja/gnn-earnings-propagation/commit/7cc061e59edcb1adb479421bf02a14539c2c3ead).
Code: [form_filing_reaction_portfolios.py](../../src/form_filing_reaction_portfolios.py) · [filing_reaction_reconstruction.py](../../src/filing_reaction_reconstruction.py).

## Reproduction

Run `python3 -m unittest discover -s tests -v` from the repository root. Use the linked reports for point-in-time source requirements, experiment protocols, and local artifact paths. The historical reconstruction can require licensed exports or archived inputs.
