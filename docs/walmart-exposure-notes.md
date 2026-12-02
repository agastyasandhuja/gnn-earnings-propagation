# Walmart supplier revenue exposure

The [exposure table](../data/ecosystems/staples/walmart_exposure.csv) contains 54 observations, covering fiscal 2017 through 2025 for Kraft Heinz, Conagra, Procter & Gamble, Campbell, Kimberly-Clark and General Mills. Each observation uses the revenue share reported in that fiscal year's original annual Form 10-K, its fiscal period end and the SEC filing date. The SEC submissions metadata supplies the filing date and period, and each cited filing explicitly names Walmart or Walmart and its affiliates. Shares are fractions of the supplier's reported revenue, with the denominator described in the evidence field.

| Supplier | FY2017 share | FY2024 share | FY2025 share | Availability of FY2025 observation |
|---|---:|---:|---:|---|
| KHC | 21% | 21% | 21% | February 13, 2026 |
| CAG | 24% | 28% | 29% | July 11, 2025 |
| PG | 16% | 16% | 16% | August 5, 2025 |
| CPB | 20% | 22% | 21% | September 19, 2025 |
| KMB | 14% | 14% | 16% | February 13, 2026 |
| GIS | 20% | 22% | 22% | June 27, 2025 |

The availability date is one calendar day after the filing date. A source timestamp that demonstrates earlier knowledge could refine that convention. The experiment must select the most recent eligible fiscal observation at the historical decision date and exclude stale observations using its declared 550-day period-age rule. FY2025 observations filed during 2026 cannot enter a 2018–2025 forecast.

## Annual-vintage findings

- Campbell's original FY2018 filing reported Walmart and affiliates at about 18% of consolidated sales. Its FY2019 filing recast the earlier FY2018 comparative figure as about 22% of continuing-operations sales. The table retains the 18% vintage until an eligible later fiscal observation arrives. For FY2019 through FY2022 the reported denominator explicitly uses continuing operations. [FY2018 filing](https://www.sec.gov/Archives/edgar/data/16732/000001673218000062/cpb-7292018x10xk.htm)
- Kimberly-Clark reported Walmart at about 14% of consolidated FY2024 sales in its FY2024 filing. Its FY2025 filing reports 16% of continuing-operations sales for both FY2025 and the FY2024 comparative period. The table retains the original 14% FY2024 observation. A changing denominator can affect changes in measured dependence. [FY2024 filing](https://www.sec.gov/Archives/edgar/data/55785/000005578525000013/kmb-20241231.htm) [FY2025 filing](https://www.sec.gov/Archives/edgar/data/55785/000162828026007567/kmb-20251231.htm)
- Kraft Heinz filed its FY2018 annual report on June 7, 2019. Using an assumed February publication would expose historical predictions to unavailable information. The table records June 8 availability. [FY2018 filing](https://www.sec.gov/Archives/edgar/data/1637459/000163745919000049/form10-k2018.htm)
- General Mills reports both consolidated and North America Retail customer dependence. The table uses the consolidated percentage. For FY2025, the respective numbers are 22% and 31%. [FY2025 filing](https://www.sec.gov/Archives/edgar/data/40704/000119312525147079/d938443d10k.htm)

## Interpretation

Revenue concentration describes the seller's reliance on the customer. The proposed experiment observes Walmart's announcement reaction and subsequently measures suppliers' returns. A stronger response for higher-exposure suppliers should align with the sign of Walmart's unexpected reaction. An unsigned cross-sectional correlation of exposure and supplier returns is a descriptive quantity. The direction-conditioned dose-response or a shock-by-exposure interaction expresses the proposed economic test.

The shares are approximate annual revenue concentrations. They measure historical realized sales and can reflect business mix, acquisitions, divestitures or supplier prices. They provide an exposure variable for a narrow hypothesis. Event timing, recipient earnings, market and industry exposures, forecast baselines and selection of the six suppliers remain relevant to inference. The CSV's source URL and exact annual vintage permit direct review.
