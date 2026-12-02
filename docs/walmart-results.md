# Walmart to supplier: exploratory event test

For 31 usable Walmart announcements in 2018–2025, the hypothesized direction did not produce a convincing next-week signal. This is an exploratory, selected-sample study; the hypothesis and six suppliers were chosen after the earlier analysis, so the sample is not an independent holdout.

The six companies are KHC, CAG, PG, CPB, KMB and GIS. Walmart release dates and before-market timing were checked against issuer and SEC evidence. Day 0–1 is Walmart's stock return minus SPY; the unexpected component subtracts the mean of up to four previously completed Walmart reactions. The signal is available after day 1 closes. The primary outcome enters at the close of day 2 and exits at the close of day 6, avoiding the day-2 overnight return. The other staples companies, excluding Walmart and the six suppliers, form an equal-dollar control basket. Supplier observations with an overlapping earnings-filing proxy are excluded. Supplier filing dates are imperfect proxies for actual earnings releases, so this screen can miss overlaps. Controls include companies that may themselves supply Walmart, and are not a matched counterfactual.

The directional portfolio goes long the suppliers and short the controls for a positive unexpected reaction, reversing both legs for a negative one. Values below are percentage points per event per **$1 long-leg notional**; gross exposure is $2. Costs assume full opening and closing turnover on both legs, with no borrowing, financing, market-impact or other trading costs.

| Cost per side | Mean return per event | 95% announcement-bootstrap interval |
|---|---:|---:|
| 0 bps | −0.337 pp | [−0.776, +0.092] pp |
| 10 bps | −0.737 pp | [−1.176, −0.308] pp |
| 25 bps | −1.337 pp | [−1.776, −0.908] pp |

The gross-return interval from resampling the eight calendar years is [−0.724, +0.028] pp; eight blocks give unstable inference. The announcement bootstrap retains within-event clustering but assumes events are exchangeable and does not account for serial dependence. Removing 2020 gives −0.440 pp gross per event; all six leave-one-supplier-out gross averages remain negative. These checks are descriptive and do not establish an opposite-direction opportunity.

A zero spread prediction had 0.838 pp MAE over 23 expanding-origin predictions, versus 0.997 pp for the historical-mean model, 1.128 pp for a model using Walmart's raw reaction, and 1.003 pp for one using its unexpected reaction. The expanding-origin exercise starts only after eight prior usable events and purges overlapping outcomes; it remains part of the same selected sample.

The within-announcement exposure-by-unexpected-reaction interaction slope was 0.257, with announcement-bootstrap interval [−0.498, 1.244]. Revenue-exposure weighting improved the sign-adjusted spread over equal weighting on the same disclosure-known supplier subset by 0.024 pp, with interval [−0.026, 0.079] pp. All eligible primary observations also had a disclosure available within the 550-day maximum age, so the disclosure-known basket matches the six-name eligible basket here. These intervals do not establish a dose effect.

For comparison, the non-executable classic day 2–6 supplier-minus-control spread averaged −0.413 pp [−0.849, +0.014] pp without conditioning on signal direction. Its day 2 close-to-close window includes returns before the primary entry and is descriptive only. Yahoo adjusted-close history is subject to provider revisions and survivorship limitations.

[Machine-readable results](../output/walmart_suppliers_final_v2/results.json) include event-level outcomes, same-event controls, overlap and 2020 sensitivities, exposure matches and leave-one-supplier-out results. [Inputs and code hashes](../output/walmart_suppliers_final_v2/provenance.json) identify the exact source snapshot. [Event releases](../data/ecosystems/staples/walmart_events_verified.csv) and [annual exposure disclosures](../data/ecosystems/staples/walmart_exposure.csv) retain source links. The 2018 first announcement is excluded from prediction because no earlier verified Walmart reaction is available in the sample.
