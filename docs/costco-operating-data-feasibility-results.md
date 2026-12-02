# Costco monthly sales are usable inputs, with fiscal-calendar and EPS caveats

The fixed source pilot recovers all six October monthly-sales releases from2021–2026 and matches five completed first-quarter earnings exhibits. The partial-quarter sales information was published36–43 calendar days before those completed earnings reports. This supplies a possible operating-data input; no predictive correlation, new model, accuracy score or trading edge was calculated.

| October release year | Fiscal Q1 | Partial fiscal weeks | Current partial net sales, billions | Prior comparable partial net sales, billions |
| --- | --- | ---: | ---: | ---: |
|2021|FY2022|9|$35.97|$30.66|
|2022|FY2023|9|$39.19|$35.97|
|2023|FY2024|8|$36.57|$34.74|
|2024|FY2025|9|$44.65|$41.33|
|2025|FY2026|9|$48.33|$44.65|
|2026|FY2027|9|$54.52|$48.33|

The current [November4 issuer sales release](https://www.globenewswire.com/de/news-release/2026/11/04/3395861/0/en/costco-wholesale-corporation-reports-october-sales-results.html) provides the final row. Its nine-week reported comparable-sales growth is11.3%, versus7.5% excluding fuel/FX effects; neither is the same quantity as12.8% total net-sales growth. These figures were already public weeks before this project acquired them and may already be reflected in analyst expectations.

## Material alignment findings

The [2023 issuer release](https://investor.costco.com/news/news-details/2023/Costco-Wholesale-Corporation-Reports-October-Sales-Results/default.aspx) covers eight fiscal weeks, not nine. It compares with eight weeks ending October23,2022, rather than the prior October release's nine-week total. The following year’s nine-week prior comparison is therefore not the same observation as the2023 October eight-week total. A model must retain each explicitly stated comparable interval and fiscal coverage. No universal9-to12-week scale was imposed.

All five completed earnings exhibits cover12weeks. Their partial-sales lead times are36,36,43,36 and36days. The2022 cached metadata labels the source December9, but the issuer exhibit itself is datedDecember8. The pilot uses the issuer date and retains that metadata conflict. The already corrected forecasting history separately usesDecember8 for that quarter; it was not changed by this pilot. The pending live-provider Costco forecast's selected last-eight history does not contain that excluded first-quarter EPS case.

Net sales exclude membership-fee revenue. They cannot be compared directly with a provider's total-revenue forecast without a membership-fee bridge. Fuel/FX-adjusted comparable sales also differ from net sales, revenue and physical unit demand; their adjustment does not remove every price/inflation effect. No cross-definition substitution or analyst-surprise calculation was made.

Every inspected first-quarter EPS release contains separately disclosed tax benefits, and some disclose charges. GAAP diluted EPS is retained as GAAP; no analyst-compatible core EPS is manufactured by subtracting selected items. For example, the [FY2026 Q1 exhibit](https://www.sec.gov/Archives/edgar/data/909832/000090983225000164/costex9918-k121125.htm) reports$4.50 GAAP diluted EPS and a$0.16 stock-compensation tax benefit. Whether a provider’s forecast targets that same earnings definition requires evidence rather than a numerically convenient adjustment.

## Readiness decision

A dated operating-input dataset is feasible. A regression or analyst-beating EPS test is **not yet ready** from these five completed annual-quarter pairs: fiscal coverage and revenue/earnings definitions must remain explicit, and the small pilot is insufficient to validate incremental forecasting value. The existing pending Costco and Kroger predictions remain unchanged. FY2027 Q1's future actual was not requested.

The next defensible extension is a consistently aligned quarterly operating panel, including net sales, membership fees, operating income, tax items and diluted shares. A separate fixed model specification must precede fitting/scoring. Demand growth and profit-margin/tax changes should remain distinct; a customer price or earnings increase need not describe the same economic signal as an increase in supplier demand. Those are research mechanisms to test, not demonstrated causal findings or trading instructions.

## Evidence and verification

All six source cases remain in `output/costco_operating_pilot_v1/source_alignment.json`. A separate source-fact replay checks66 reviewed fields, all six partial-window lengths, five completed quarterly pairs, the issuer-date ordering and preserved unknown EPS/target states without importing the extraction program. It uses manually reviewed primary-source facts from the same retained captures, not an independent publisher re-fetch. All input and existing forecast-ledger hashes remain intact.

The manifest and `independent_source_fact_replay.json` report zero approved analyst-compatible EPS targets and zero future outcome requests. All already issued forecasts and previous trading results are preserved. The source captures and pre-assembly freeze are in `data/acquired/costco_operating_pilot_20261127/`; the fixed protocol is [here](protocol-costco-operating-data-feasibility.md).

This is source feasibility for a different possible earnings-forecasting mechanism. It does not rescue the failed customer-reaction trading strategy, establish a forecast advantage or complete the profitable-edge goal.
