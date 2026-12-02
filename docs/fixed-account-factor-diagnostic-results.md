# Fixed accounts do not reveal positive risk-adjusted alpha

The risk-adjusted diagnostic finds **no primary research candidate**. This closes a distinct interpretation question about the existing fixed accounts; it does not create another portfolio or change the earlier failed trading screen.

The six-factor regression explains costed monthly account excess returns using Mkt−RF,SMB,HML,RMW,CMA and momentum from the [official Kenneth French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html). Both original archives identify the202609 CRSP database vintage. They are explanatory research benchmarks retrieved after the historical outcomes were inspected, not point-in-time inputs or executable hedges. Percent values are converted once into decimal returns, with all192 calendar months2010–2025 verified. The historical factor series can be revised; their raw bytes and source notes are preserved.

| Recent equity account | Known months / fixed84 | Annual arithmetic six-factor alpha | Full-period candidate |
| --- | ---: | ---: | --- |
| Customer earnings |82/84|−3.58%|Unassessable: incomplete account|
| Equal weight |55/84|−0.53%|Unassessable: incomplete account|
| Own earnings |84/84|−2.26%|Fails|
| Own price |64/84|−5.78%|Unassessable: incomplete account|
| Customer price |60/84|−4.19%|Unassessable: incomplete account|

Incomplete accounts use their whole contiguous known prefixes for the displayed descriptive estimates; those estimates are not2019–2025 full-period results. The own-earnings account is the only completed equity book. Its12.43% net realized CAGR is positive, but its six-factor intercept is negative and its one-sided99% lower alpha bounds are negative under both fixed Newey–West lags. Thus it fails the declared2% annual arithmetic alpha hurdle and uncertainty requirements. The95% interval includes zero; this is not proof of statistically negative alpha. CAPM, older phases and incomplete prefixes are reported without replacing the primary test.

The market and cash accounts are descriptive controls. Their intercepts are not forced to zero: the original modeled market account uses its original q-factor-market/cash inputs and account frictions, while this diagnostic uses the French market/risk-free definitions. Source and execution conventions differ. Regression alpha is an explanatory intercept, not an observed hedged profit or a return earned by trading the academic factor portfolios.

The protocol and code were frozen before these regressions, after prior raw returns and GNN results were already known. The independent audit passed all42 regressions (seven accounts, three phases, two model specifications), both fixed HAC lags, original audited NAV/return identities, complete/prefix calendar states and every candidate decision. It uses separate regex source parsing, SciPy LAPACK fits and a full Bartlett time-kernel covariance calculation. Its maximum coefficient difference is zero at stored precision. This verification does not establish live fills, capacity, financing, semantic perfection of underlying filings or prospective skill.

Protocol: `docs/protocol-fixed-account-factor-diagnostic.md`. Original official ZIPs, acquisition receipts, implementation freeze and terminal logs: `data/acquired/fixed_account_factor_diagnostic_20261126/`. All21 account summaries, CAPM/six-factor results, both lags and the companion independent audit: `output/fixed_account_factor_diagnostic_v1/`. Preserve the pre-audit result unchanged; its audit flag records the state when it was written, and `independent_audit.json` supplies the subsequent verification.

The profitable-edge goal remains unmet. These results supply no basis for optimizing a factor hedge, selecting an earlier period or fitting another parameter variant to the same outcomes. Before a genuinely different announcement-time hypothesis is tested, verify actual earnings-release timestamps and historical signal availability; original10-Q dates cannot silently stand in for immediate earnings announcements.
