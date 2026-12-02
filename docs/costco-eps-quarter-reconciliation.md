# Costco EPS definitions and fiscal-quarter reconciliation

The five historical Q1 discrepancies are now reconciled at published per-share precision. Four archive observations match adjusted earnings rather than issuer GAAP earnings. The fifth observation contains a pair of numbers matching a later quarter. This resolves the specific source discrepancy; it does not establish forecasting skill or profitable trading.

| Fiscal Q1 | Issuer GAAP EPS | Disclosed signed adjustments | Publisher adjusted actual | Original archive actual |
| --- | ---: | --- | ---: | ---: |
| FY2022 | 2.98 | −0.21 stock-compensation tax benefit; +0.20 IT write-off | 2.97 | 2.97 |
| FY2023 | 3.07 | −0.12 stock-compensation tax benefit; +0.15 shipping charge | 3.10 | 3.10 |
| FY2024 | 3.58 | −0.10 stock-compensation tax benefit | 3.48 | **3.71: later-quarter pair** |
| FY2025 | 4.04 | −0.22 stock-compensation tax benefit | 3.82 | 3.82 |
| FY2026 | 4.50 | −0.16 stock-compensation tax benefit | 4.34 | 4.34 |

Publisher evidence is the original Zacks reporting: [FY2022](https://www.zacks.com/stock/news/1838507/company-news-for-dec-13-2021), [FY2023](https://www.zacks.com/stock/news/2026998/costco-cost-lags-q1-earnings-and-revenue-estimates), [FY2024](https://www.zacks.com/stock/news/2198286/costco-cost-q1-earnings-and-revenues-beat-estimates), [FY2025](https://www.zacks.com/stock/news/2383042/costco-cost-beats-q1-earnings-and-revenue-estimates) and [FY2026](https://www.zacks.com/stock/news/2803275/costco-cost-q1-earnings-surpass-estimates). The separate [FY2026 detailed publisher explanation](https://www.zacks.com/stock/news/2803469/costco-beats-q1-earnings-estimates-with-64-comparable-sales-growth) explicitly distinguishes adjusted EPS from the tax-benefit-inclusive GAAP EPS for both FY2026 and FY2025.

The archive's November 2023 pair, actual 3.71 / estimate 3.60, matches [Zacks reporting for the quarter ended February 2024](https://www.zacks.com/stock/news/2237666/costco-cost-q2-earnings-how-key-metrics-compare-to-wall-street-estimates). The original March 7, 2024 SEC exhibit reports Q2 GAAP EPS of 3.92 and a 0.21 tax benefit associated with special-dividend deductibility for 401(k) participants; removing that benefit yields 3.71. The actual FY2024 Q1 publisher pair was 3.48 / 3.45. This identifies a fiscal-period inconsistency, without claiming to know how the archive acquired it.

The machine-readable sidecar is `data/acquired/costco_target_bridge_20261128/fixed_five_case_reconciliation.json`. It includes issuer exhibit URLs, cached-file hashes, original archive values, publisher dates and the signed EPS arithmetic. Its verification receipt confirms that the original archive, alignment record and forward ledgers were preserved. Publisher search-index content was available; two direct opens returned bot challenges, which were not bypassed. Retrieval now does not prove the publisher page was immutable historically.

The operating model still predicts **reported GAAP EPS**. Analysts in the publisher reports forecast **adjusted EPS**. Therefore this bridge does not authorize scoring the existing GAAP forecasts directly against those analyst estimates. Release-time consensus also cannot replace the earlier archived decision-time estimates. All five original forecasts and future predictions remain unchanged.

Next build a separately specified adjusted-EPS model using only adjustments already disclosed before each forecast decision. Keep it separate from the GAAP model, account for rounding in per-share adjustments, and compare against archived estimates for the same fiscal quarter and accounting target. These five inspected outcomes remain development cases; success requires new, correctly matched observations and, for a trading claim, executable returns after costs.
