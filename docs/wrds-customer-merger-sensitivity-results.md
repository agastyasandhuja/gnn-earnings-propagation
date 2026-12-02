# Merger sensitivity: the delayed customer-momentum strategy still trails the market

No profitable edge is established. Resolving the two partial merger values through deliberately hypothetical cash treatments leaves the 2019–2025 customer strategy substantially below the market proxy. This result makes those small merger positions an unpromising explanation for the observed shortfall.

| $100,000 starting portfolio, 2019–2025 | Final wealth | Annualized net return |
| --- | ---: | ---: |
| Customer strategy; no contingent payments assumed | $178,024 | 8.59% |
| Customer strategy; maximum contingent payments assumed immediately available | $178,458 | 8.63% |
| Unchanged market proxy | $275,326 | 15.57% |
| Unchanged cash proxy | $119,835 | 2.62% |

The two customer scenarios differ by $433 at the end. Both use exactly the original frozen selections, industry weights, execution delay and 25 bp turnover cost. They have 40 unfilled orders retained as cash, about $49,000 of modeled ordinary turnover/liquidation fees over seven years and a maximum drawdown of 29.41%. The fees additionally embedded in the assumed Inhibrx successor liquidation are deducted in its per-share credit rather than included in that ordinary-fee subtotal. Scenario returns are positive, but profitable-edge success also requires improvement over the declared benchmarks; positive returns alone do not establish skill.

The [diagnostic protocol](protocol-wrds-customer-merger-sensitivity.md) was recorded and hashed before these scenario payoffs. It changes only Mirati's January 2024 and Inhibrx's May 2024 terminal consideration. Source documents establish contractual cash, contingent rights and successor shares, but do not establish timely broker receipt or cash liquidation of the non-tradeable rights. Treating contingent face value as immediately spendable is hypothetical. These scenarios are not executable portfolios or rigorous wealth bounds, and do not complete the original test. They cannot authorize a successful candidate screen or substitute for unresolved equal-weight and own-momentum comparator accounts.

The calculation reproduces all first 60 known original customer NAVs before the first changed merger treatment. A separate audit reads all 2,133,140 original monthly source rows, reconstructs the successor identity/closing trade and replays all 168 scenario account-months with Decimal assets and an independent transaction-cost budget. It checks each NAV, return, unfilled order, modeled ordinary delisting and assumed merger credit; maximum NAV disagreement is below $7e-10. One previously audited endpoint recovery is used in each scenario. The generic summary incorrectly defaults its endpoint-event count to zero because this diagnostic omits that journal field; the audit records the correct count. This reporting omission does not affect values or returns. All frozen inputs, both first scenario runs and the audit remain preserved.

Private artifacts: `output/wrds_customer_momentum_identity_v2/merger_sensitivity_v1/{diagnostic_freeze,results,independent_audit}.json`. Primary-source merger notes remain under `data/acquired/wrds_customer_daily_recovery_20261125/`. No new download, trade, external message or publication was required.

Research implication: further precision on these two contingent rights is unlikely to turn this delayed monthly implementation into a competitive market strategy under these scenarios. Keep the incomplete original score and the failed validation-period comparison in the record. A next experiment needs a distinct economic reason for improved information timing and a fresh protocol and execution model; selecting a lower fee, favorable industry, opposite sign or test interval after seeing these results would not validate this strategy. No new experiment has yet been scored by this diagnostic.
