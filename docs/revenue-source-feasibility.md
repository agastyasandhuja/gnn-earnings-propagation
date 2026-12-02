# Revenue propagation: sources available, forecasting value untested

After the adjusted Costco operating model lost to analysts, the next distinct mechanism under consideration is customer demand predicting supplier revenue. This is a new target, not a reversal of failed return signals or a claim that a different accounting definition rescues the EPS results. No revenue forecast was fitted or scored during this source inventory.

The economic motivation is narrower than a trading claim: customer operating information can inform upstream demand. Existing research also finds that analysts covering both customers and suppliers incorporate customer earnings news into supplier forecasts. Therefore a model beating only the stale estimate from before a customer announcement would not establish useful information beyond updated analyst expectations. See the [authors' supply-chain analyst study](https://flora.insead.edu/fichiersti_wp/inseadwp2014/2014-21.pdf) and the [customer-guidance research abstract](https://www.sciencedirect.com/science/article/pii/S0278425421000636). These papers motivate a test; they do not validate the proposed model or stock-return predictability.

## Verified source inventory

- The public earnings archive has a `sales_estimate` table containing dated quarterly consensus, analyst count, high/low estimates and prior-year sales, plus a separate `income_statement` table. The successful schema queries and raw responses are preserved.
- An explicit historical commit, `o7j90khhcbbjjuodssgkbvtdfjcsj4g9`, dated November 23, 2026 at 03:01:35.419 UTC, supplies the November 22 current-quarter sales snapshot for **all 18** companies in the existing staples universe. No ticker was substituted or omitted.
- The project already contains **19 successful commit-pinned historical sales queries** for Walmart decision dates from 2021 through 2025. They supply **216 quarterly candidates** across CAG, CPB, GIS, KHC, KMB and PG. Candidates include both current and next quarter; they are not 216 independent forecast outcomes or verified upcoming-report targets. Empty successful snapshots remain in the inventory.
- The existing supplier SEC-fact file contains **450 revenue fact-vintage rows** for those six suppliers. These include repeated periods and varying revenue tags; they are not 450 independent original reports.
- The local inventory verifies query success, exact SQL commit identity, commit/snapshot dates before the customer decision, row-key uniqueness, expected issuer coverage and source-file hashes. It does not certify all revenue definitions or first-public timestamps.

Public revenue estimates appear scaled in dollars, but the integer SQL schema alone is not a unit certificate. Issuer reports must establish whether a forecast targets net sales or total revenue, tax-inclusive or tax-exclusive revenue, continuing operations or a reorganized business. The [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) describes the official company-concept and filing sources; presence in a later concept response does not make a later comparative usable at an earlier forecast date.

## Necessary next experiment

Retain the six previously selected Walmart suppliers and all fixed decision dates; disclose the earlier cohort selection and consumed outcomes. Select the first intended upcoming supplier fiscal report before evaluating actual quality, with no replacement by a later favorable quarter. Verify original issuer revenue and fiscal identities before labels enter a model. Repeated supplier-quarter targets across customer announcements must be deduplicated by a fixed rule.

Before inspecting revenue losses, specify a simple own-information model and a nested customer-information model, fixed training/evaluation dates, regularization and missing-data rules. Use only customer information public by the prediction time. Compare both with the identical-period pre-customer consensus and, crucially, the freshest eligible archived consensus before the supplier's own announcement. Keep missing or revised benchmarks explicit. Distinguish beating the earlier forecast from beating later analyst updates.

First test incremental revenue forecast accuracy, retaining all cases and comparisons. A positive result would still require new observations, broader coverage and a separately frozen executable return test after costs. A negative result must remain negative; do not search fiscal mappings, sectors, signal signs or horizons to improve it. No new profitable trading edge is established by this feasibility work.

Artifacts are under `data/acquired/revenue_source_preflight_20261128/`, including schema queries, the current 18-company snapshot and `historical_and_current_source_inventory.json`. Original forecast models, histories, scores and ledgers remain unchanged. All newly acquired files stay inside the project; this acquisition created no Downloads files.
