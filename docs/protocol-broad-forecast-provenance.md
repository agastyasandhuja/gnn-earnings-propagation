# Broad forecast provenance feasibility audit

Recorded November 19, 2026 before retrieving these additional consensus snapshots. This stage checks data availability and timing; it does **not** score a new EPS correction, infer a trading edge, or reuse post-release history estimates as pre-release forecasts.

Keep the already fixed 100-company universe and the already predeclared 24-record issuer QA sample without replacement. The latter has 21 distinct companies and is a source-quality sample, not a representative new performance holdout. Its EPS outcomes and stock outcomes have been inspected in prior work.

Extract the release date stated in the exact issuer exhibit referenced by the QA ledger. Preserve a short dateline snippet and URL. A filing date by itself proves public disclosure no later than filing, not the first release date. If the cached exact source is absent, the dateline is ambiguous, or the earliest-public-release status is unverified, retain that limitation rather than silently certifying a first announcement clock.

For each dated release, choose the latest `eps_estimate` commit whose metadata timestamp is strictly before midnight at the start of the release date in New York. Its snapshot date must also precede release and be no more than 14 calendar days old. Query only Current Quarter and Next Quarter; match the exact vendor `period_end_date`. Preserve both matching rows if the source produces an ambiguity. Store consensus, analyst count, period type, snapshot date, commit, commit time and source query. A missing quarter must not be substituted with the next report.

Report whether the pre-release snapshot consensus differs from the estimate later stored with the first complete EPS history row. This is a **vintage comparison**, not forecast-error scoring or evidence of actual analyst revisions: the source can use different horizons/definitions. Archive commit metadata does not independently establish public push time. Date-line evidence does not exhaustively rule out earlier preliminary results. These limits must remain explicit.

Also recover the fixed baseline September 29, 2024 Current/Next Quarter snapshot for all 100 names in the original September-30 baseline commit, using bounded requests. This describes available forward estimates, not a substitute for a fresh pre-release consensus test. Retain already-reported, prospective, unmatched and ambiguous targets separately; do not present long-horizon estimates as the latest Street expectation at the earnings release.

The existing correction rule requires at least four comparable completed **fresh pre-release** historical errors, with a last-eight median. This timing/coverage audit alone does not supply that history or validate accounting bridges. No extra forecast accuracy result is authorized by counting matched snapshot rows. Decide any later analysis protocol only after the provenance limitations and missing inputs are visible.
