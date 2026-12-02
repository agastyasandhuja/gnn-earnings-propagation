# Original earnings facts: source route found, no trading result yet

The current WRDS session cannot supply the desired analyst-consensus history. Read-only checks on November 26, 2026 explicitly show institutional access denied for I/B/E/S, Zacks, Estimize, Compustat Point in Time and Compustat Unrestated Quarterly. `data/acquired/wrds_estimates_access_20261126/access_checks.json` retains the exact product URLs and messages. Capital IQ's separate product group also shows no access. No subscription, purchase, support message or license workaround was attempted.

A fixed four-company [source-quality pilot](sec-eps-vintage-preflight.md) successfully retrieves original-vintage GAAP diluted EPS observations from the official SEC company-concept API. This provides a route for testing a separately defined reported-earnings signal using public information. It does not supply analysts' forecasts or prove an earnings/trading model works.

| Issuer | Raw USD/share observations | Direct quarterly periods | Periods with later different values | First available 10-Q observation more than 120 days late |
| --- | ---: | ---: | ---: | ---: |
| PG | 359 | 55 | 0 | 6 |
| KO | 237 | 56 | 3 | 5 |
| WMT | 307 | 55 | 6 | 3 |
| KHC | 224 | 37 | 2 | 4 |
| Total | 1,127 | 203 | 11 | 18 |

All 203 periods have a unique earliest observed 10-Q value/date in this pilot. Of them, 185 appear within 120 days of period end. The other 18 are late comparatives and must not be treated as original-quarter announcement observations. Even timely filings can follow an earnings press release; the API filing date cannot be backdated to that earlier announcement. Current ticker-directory selection is suitable for this source stress test, not a survivor-free historical trading universe.

The 11 later different values include changes in per-share basis. For the quarter ended April 30, 2023, Walmart's [original 10-Q](https://www.sec.gov/Archives/edgar/data/104169/000010416923000052/wmt-20230430.htm) reports diluted EPS of $0.62. Its [April 2024 10-Q](https://www.sec.gov/Archives/edgar/data/104169/000010416924000105/wmt-20240430.htm) shows that same 2023 comparative quarter at $0.21 and explicitly explains retroactive adjustment of share/per-share information for the three-for-one stock split. The source selector preserves both accession-level values. Neither a later comparative nor an unadjusted older per-share amount can silently replace a same-basis historical forecast.

A separate raw-JSON audit independently reproduces every quarter grouping, earliest unique value/accession, later change and late-comparative count across all four files. Four tests cover later-value leakage, conflicting earliest values, exclusion of annual EPS as a manufactured fourth quarter, and retention of the actual date of a late comparative. The project suite passes **128 tests**. This source audit does not certify every source filing manually, solve split/currency/GAAP-versus-adjusted-EPS alignment or verify historical company/stock identity coverage.

Raw responses, the acquisition plan, first sandbox DNS failure, unchanged-endpoint network retry, source results and independent audit are retained in the project under `data/acquired/sec_eps_vintage_preflight_20261126/` and `data/acquired/sec_eps_vintage_preflight_20261126_network_retry/`. No file was left in Downloads. HTTPS validation, response bounds, a declared project user agent and sequential requests were used; no private contact information, credentials or proprietary inputs were transmitted.

The [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) explains the per-concept history and the frames endpoint's last-filed selection. Using frames or the latest value as if it were known historically would defeat this source-vintage work. The [developer FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions) supplies access-rate and timestamp guidance.

Next substantive work is to establish historical CIK/security mapping and split-consistent report values across a broader issuer universe, then freeze one economically motivated reported-earnings/graph hypothesis before evaluating its payoffs. The return data and dated graph already exist. Without historical analyst forecasts, any reported-GAAP-growth or seasonal-baseline signal must be named honestly and cannot be presented as analyst-consensus surprise or evidence of beating analysts. No new payoff, correlation, forecasting accuracy or profitable edge was scored in this source pilot.
