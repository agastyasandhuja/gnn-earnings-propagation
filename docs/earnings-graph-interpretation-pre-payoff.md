# Interpretation limits fixed before the new payoff test

The current experiment tests one declared monthly signal: industry-adjusted customer **reported GAAP EPS growth**, carried forward subject to the fixed availability/staleness rules, predicting supplier returns. It does not measure analyst-consensus surprise or isolate immediate announcement-time transmission. The screened extension changes source eligibility, not that economic definition. Its results remain pending.

[Pinchuk's Customer Momentum](https://arxiv.org/html/2301.11394v1) separates its full historical sample from 2005–2018. Customer-momentum returns shrink in the later sample; its equally weighted spread is only marginally significant, its value-weighted spread loses significance, and neither has a significant factor alpha at 5%. The paper emphasizes the most recent month's customer returns and distinguishes customer momentum from earnings momentum. Its later-sample regressions retain a stronger role for own standardized unexpected earnings. This is external evidence, not a replication of our different network, cohort, timing, costs or portfolios.

[Madsen's Anticipated Earnings Announcements and the Customer–Supplier Anomaly](https://onlinelibrary.wiley.com/doi/abs/10.1111/1475-679X.12158) finds customer-return predictability concentrated before the supplier's earnings announcement and absent afterward, consistent with attention around an anticipated disclosure. The accessible abstract supports this timing distinction; the full methods were not independently reconstructed here.

Our inference is limited: a monthly delayed signal based on 10-Q publication can miss a release-time information transfer. Conversely, an accounting correlation can exist while the market already prices it. A failure of the present test would not refute every network-forecasting or announcement-timing hypothesis; a positive correlation would not establish executable profit. Do not shorten a holding period, change signal signs, select sectors, or switch to a benchmark that wins after reading the current test's returns. Any subsequent experiment needs a separate fixed hypothesis and honest acknowledgement of reused historical outcomes.

The acquired full relationship export already includes `revenue_percent` and `percent_estimated`. A source-only diagnostic of the unchanged graph database found:

| Raw source category | Rows | Positive numeric revenue field in (0,100] |
|---|---:|---:|
| CUSTOMER | 2,843,135 | 344,955 |
| SUPPLIER | 942,890 | 2 |

Every populated value in those counts has `percent_estimated = Y`. These are **raw version rows**, not distinct companies, links or portfolio members. The FactSet methodology describes incomplete revenue-dependency coverage; the raw flag and its source semantics must be respected. The 3,561,755 normalized supply intervals include 17 marked as having conflicting exposure versions. These counts do not establish that a revenue figure was available on a particular historical trading date, nor that it is an independently verified reported sales share. Missing exposure is not zero exposure.

The diagnostic is retained in `output/graph_exposure_source_diagnostic_v1/source_coverage.json`, including exact SQL and the immutable graph hash. No new stock feature, weight or return was computed. The present graph signal remains the frozen unweighted customer average. A future exposure-weighted model would need dated exposure provenance, directional and reciprocal-link treatment, explicit missing/estimated/conflicting states, and a separately declared validation design. The raw presence of a numeric percentage does not supply those requirements.
