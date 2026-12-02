# Supplier revenue sources assembled; predictive value not yet tested

The corrected revenue cohort contains **132 intended reports**, one for each of six suppliers after 22 fixed Walmart announcements. **98 revenue amounts** match standalone USD facts in the quarter's first original 10-Q. The remaining **34 reports** require original quarterly issuer-release amounts, including annual fourth quarters. Local release candidates already exist for 32 of those 34; the other two have issuer sources identified. No revenue model has been fitted, no accuracy loss has been scored and no trading edge has been established.

The first assembly used the older reviewed EPS report list. A separate 138-row calendar check exposed seven earlier reports absent from that list. Company releases and SEC announcements confirm those dates. The [selection correction](supplier-revenue-target-selection-correction.md) adds those reports before repeating the fixed first-report and deduplication rules. Version 1 remains preserved. The corrected list contains no earlier unresolved event in the captured calendar, though a vendor calendar is not an exhaustive issuer-history certificate.

The six official SEC revenue concepts were acquired with issuer/concept/USD checks and source hashes. Matching requires the original accession, filing date, quarter end and a standalone 60–110-day duration; later comparative or amended amounts do not fill missing originals. The label's availability is no earlier than both its reported release date and the actual source filing date. An independent SQL reconstruction reproduces all 132 target choices, and a separate direct-source replay verifies all 98 amounts. Six focused tests and the full 306-test project suite pass. This verifies source assembly, not forecast quality.

## Analyst comparison coverage

The comparison uses exact supplier fiscal months and records both the earlier pre-Walmart and later pre-supplier-report clocks. Complete public queries were retained, including empty responses. Across the corrected cohort:

| Source clock | Intended reports | Exact-period dated consensus within seven days | Unresolved |
| --- | ---: | ---: | ---: |
| Before Walmart, training and evaluation | 132 | 126 | 6 outside the current freshness filter |
| Before supplier, fixed 2025–2026 decision cohort | 42 | 40 | 2 without captured fresh consensus |

The seven-day filter is a source-coverage rule and must remain explicit in the eventual model protocol. Missing cases remain in the intended cohort; they do not become zero-error observations or disappear from the denominator.

The two later gaps are KMB's April 22, 2025 report and PG's April 24, 2025 report. A separate available pre-report database snapshot also returns no fresh sales rows in the examined interval. No older quote is relabeled current. This is evidence about the captured archive, not proof that no analyst published an update elsewhere.

Selecting the newest database update before matching the intended fiscal quarter initially missed usable observations. The corrected source lookup chooses the latest **exact-quarter** observation within the same fixed seven-day interval at the same pre-cutoff commit. This recovers 12 earlier and four later observations while keeping company, fiscal target and cutoff unchanged. The initial matches remain preserved separately. Fifty newly requested benchmark/window queries completed successfully; they are source requests, not 50 independent forecasts.

Captured rows do not yet certify analyst accounting scope. Revenue may change with divestitures, acquisitions, continuing operations, net/gross presentation, assessed taxes and fiscal calendars. First-public preliminary releases can also precede a final quarterly filing. Original-quarter XBRL and a matching vendor fiscal month are necessary source checks, not sufficient permission to score unlike targets.

## What remains before the experiment

Extract and verify all 34 original quarterly release amounts without deriving Q4 from incompatible annual/YTD periods. Resolve fiscal and accounting scope against each intended analyst target. Preserve the eight freshness gaps and document any independently sourced replacement benchmark before fitting. Then freeze the own-information and customer-information model equations, train/evaluation timing, missing-data policy, coverage gates and paired comparisons. Assess the customer term against both own-information forecasts and later updated analyst estimates. The old EPS and price outcomes remain consumed development evidence; even a positive revenue result would still require fresh observations and a separate execution-cost return test.

Artifacts: `output/supplier_revenue_sources_v2/` contains the corrected queue, original matches, independent source audit, quarterly-release recovery queue and both initial and corrected benchmark-match files. `data/acquired/supplier_revenue_assembly_20261128/` retains official concepts, acquisition plans, complete public responses, metadata supplements and all freezes. The assembly uses fixed project paths, bounded JSON and SHA-256 hashes, with no credentials, certificates or executable deserialization. All new files remain inside the project; this stage created no Downloads files.
