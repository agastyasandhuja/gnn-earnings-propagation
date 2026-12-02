# Restore missing first reports before any revenue fit

The first source-assembly queue selected the first report present in the older EPS review files. Its independent SQL replay verified that selection and 93 original-quarter amounts, but did not establish completeness of the input report calendar. A separate 138-row earnings-calendar query found seven earlier candidates. Issuer result releases or SEC announcements confirm all seven reports.

| Supplier | Report date | Exact issuer quarter end | Vendor fiscal month |
| --- | --- | --- | --- |
| CPB | 2021-06-09 | 2021-05-02 | 2021-04 |
| CPB | 2021-09-01 | 2021-08-01 | 2021-07 |
| CPB | 2022-06-08 | 2022-05-01 | 2022-04 |
| KHC | 2023-05-03 | 2023-04-01 | 2023-03 |
| KHC | 2023-08-02 | 2023-07-01 | 2023-06 |
| CPB | 2025-09-03 | 2025-08-03 | 2025-07 |
| CPB | 2025-12-09 | 2025-11-02 | 2025-10 |

The issuer links and explicit fiscal bridges are recorded in `data/acquired/supplier_revenue_assembly_20261128/issuer_report_metadata_supplement.json`. Original filenames, source matches, source audit and all prior forecast results remain preserved. The source audit's success refers to its supplied reviewed-report inputs and individual XBRL matches, not calendar completeness or predictive validity.

Version 2 adds these seven metadata records before repeating the identical first-subsequent-report and deduplication rules. This restores intended reports before any revenue model fit or error scoring; it does not pick reports by revenue values, EPS quality or forecast performance. Annual Q4 labels still require original quarterly issuer-release amounts. A matched original revenue amount still does not certify analyst accounting compatibility.

Later-consensus acquisition was already running for the version 1 queue. Preserve its completed responses and treat them only as reusable source records. The corrected queue, not the availability of those responses, determines the evaluation cohort; add any newly required benchmark queries rather than excluding restored targets. This is a source-selection correction for the new revenue experiment. It does not rewrite the methodology, predictions or scores of the earlier EPS studies, which used their stated reviewed-report cohorts.
