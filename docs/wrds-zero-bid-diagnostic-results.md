# Zero bids do not explain away the straddle losses

The [fixed post-result diagnostic](protocol-wrds-zero-bid-diagnostic.md) includes all **203 primary buy signals**, with no unresolved primary events. Using entry asks, recorded positive exit bids, zero recovery for observed zero-bid legs and commissions, the equal-company mean return on option cost is **−13.23% per event**. After the same-window cash opportunity return, it is **−13.51 percentage points**. Every one of the six calendar-year equal-company means is negative. These are overlapping event returns, not portfolio returns, annualized losses or a complete account backtest.

The frictionless midpoint/no-commission diagnostic averages **−2.33%**, or **−2.60 percentage points** relative to cash, on precisely the same 203 events. This unavailable execution scenario shows that removing the modeled spread and commission drag does not make the primary equal-company event average positive. The difference between the two scenarios is 10.91 percentage points. It is not a statistically independent confirmation or a choice of a new strategy.

## What was unresolved

The original account fails its positive-bid rule when one leg is bid at zero. On KMB's scheduled December 5, 2022 exit, the exact call is bid $11.60/ask $12.60 and the put is bid $0/ask $0.20. Crediting neither leg is not a conclusion that the entire straddle is worthless: the frozen account reports unknown value instead. This diagnostic separately credits the recorded positive call bid and nothing for the put, retaining conservative commissions on both legs. Twelve primary exit events have one observed zero-bid leg.

Zero recovery is an accounting scenario, not a zero-price fill or proof of an operational abandonment procedure. OCC's educational guidance permits contrary exercise instructions, while stressing that customers must communicate with their broker and understand its procedures. Broker deadlines, fees, treatment of residual contracts and execution capacity have not been verified. See [OIC options exercise guidance](https://www.optionseducation.org/referencelibrary/faq/options-exercise). No exercise or brokerage action was taken.

## Coverage and comparison context

| Event set | Eligible / planned | Unresolved | Mean event return, conservative recovery | Mean event return, frictionless midpoint |
| --- | ---: | ---: | ---: | ---: |
| IV plus own history, primary | 203 / 203 | 0 | −13.23% | −2.33% |
| Own history | 453 / 456 | 3 | −9.13% | +1.70% |
| Always buy | 1,089 / 1,095 | 6 | −11.42% | −1.36% |
| Fitted IV only | 0 / 0 | 0 | No signals | No signals |
| Separate SPY control | 8 / 8 | 0 | +41.00% | +42.91% |

Means first average events within each issuer and then average issuers. The own and always-buy summaries omit their explicitly unresolved events and cannot support a complete comparison. Exclusions include invalid quotes and unverified strike/deliverable adjustments for COST and WMT; they are not repaired using observed outcomes. The separate SPY sample is eight signals, versus six affordable trades in the original sized account. March 2020 contributes $3,427.40 of its $7,631.20 one-initial-contract P&L subtotal. SPY remains a secondary observation, not a promoted primary strategy or established edge.

The primary one-initial-contract P&L subtotal is −$13,567.80 in the conservative scenario and +$406.50 in the midpoint scenario. These dollar totals differ in sign from equal-company normalized midpoint returns because dollar contract costs and event counts differ. Neither subtotal is the return of a self-financing portfolio. The aggregation was specified before this diagnostic was evaluated; no favorable aggregation replaces the primary mean.

## Independent reconstruction and decision

The separate auditor imports no diagnostic engine. It verifies the original six raw export hashes and 301,161 records; independently recomputes every event's identity, eligibility, adjustment, signal, Decimal cash arithmetic and carry; checks all 1,152 eligible events, six explicit exclusions, five groups and their year/issuer aggregates. It passes. All 104 project tests pass, including zero versus missing/sentinel quotes, retained positive-leg proceeds, conservative fees and split/deliverable handling.

Protocol freeze, first results and the independent audit are preserved under `output/wrds_zero_bid_diagnostic/`. The [original account result](wrds-staples-options-results.md) remains unchanged and incomplete. No model, signal, company, contract or horizon was retuned. This evidence argues against further attempts to rescue this long-straddle translation; it leaves the small volatility-forecast improvement intact but does not establish a profitable trading edge.
