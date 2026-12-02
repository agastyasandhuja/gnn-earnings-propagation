# Archived actual EPS source agreement: full591-record inventory

All591 original broad-panel targets now have a source classification under the frozen [protocol](protocol-archive-eps-source-agreement.md). The check resolves all168 issuer/concept lookups for84 covered tickers:90 previously cached acquired concepts,24 newly acquired concepts and54 explicit404 concept absences. The34 new requests completed without an access-denial workaround. An absent US-GAAP concept is not evidence that a company published no earnings.

This is source verification, not a new forecasting or trading test. The 3.93% shared-calibration gain remains a post-hoc, source-qualified development result. No original actual, forecast, correction, model score or prospective ledger was replaced.

## What the exact-accession check found

The inventory uses the earliest original periodic filing candidate already frozen for each target. It requires the same accession, form, filing date and SEC report end; USD/share units; and a directly reported60–120-day EPS fact. Later comparative filings cannot supply replacement values. Annual EPS is not converted into fourth-quarter EPS by subtracting per-share figures.

| Classification | Reports | Meaning |
| --- | ---: | --- |
| Exact numeric agreement with a unique direct-quarter GAAP fact |162|Agreement alone does not certify the provider or consensus basis|
| Numeric disagreement with a unique direct-quarter GAAP fact |263|Requires definition/share/period review; not automatically an archive error|
| Annual filing without a supported direct-quarter EPS fact |146|No inferred fourth-quarter EPS or automatic exclusion|
| No supported direct current-quarter USD/share fact |20|Includes missing concepts or contexts; source remains unresolved|
| Total |591|Every original target retained|

No source conflicts or unresolved lookup jobs occurred in this extraction. The166 unsupported direct-quarter extractions are not proof that the corresponding issuer releases lack the number. None of the591 consensus accounting-basis or exhaustive-first-release approval flags was automatically granted. There is no performance result for a selected matching subset.

## Three illustrative disagreements are legitimate adjusted-EPS matches

The first disagreement in the original panel order was reviewed for each of three named issuers, TT, WDAY and DHR. This illustrative selection was recorded before opening their original releases; it is not a representative validation sample for all263 differences. All three archived actuals match a named adjusted measure in the corresponding issuer release.

| Issuer and target period | Archived actual | Original direct-quarter GAAP net diluted EPS | Issuer adjusted figure matching the archive |
| --- | ---: | ---: | --- |
| TT, March2025 |$2.45|$2.67|$2.45 adjusted continuing EPS|
| WDAY, April2025 |$2.23|$0.25|$2.23 non-GAAP diluted net income/share|
| DHR, vendor March2025 / issuer March28 |$1.88|$1.32|$1.88 adjusted diluted net earnings/share|

Trane's [original release](https://www.sec.gov/Archives/edgar/data/1466258/000146625825000121/exhibit991-q12025earningsr.htm) distinguishes GAAP **net** EPS of2.67, GAAP **continuing** EPS of2.71 and adjusted continuing EPS of2.45. Its reported continuing-EPS reconciliation is2.71−0.26=2.45. Those are different measures of the same quarter;2.67 must not be mislabeled continuing EPS or substituted for the archive target without a basis bridge.

Workday's [original release](https://www.sec.gov/Archives/edgar/data/1327811/000132781125000105/wday-04302025x991.htm) reports both0.25 diluted net EPS and2.23 non-GAAP diluted net EPS. The reported per-share reconciliation includes stock compensation, related payroll taxes, acquisition-related items, restructuring and tax effects. Its listed adjustments replay from0.25 to2.23.

Danaher's [original release](https://www.sec.gov/Archives/edgar/data/313616/000031361625000090/dhr-20250422xex991.htm) reports1.32 GAAP and1.88 adjusted diluted net earnings/share for the period ended March28,2025. Its listed adjustment and tax/rounding lines replay to1.88. The three-day difference from the vendor's normalized March31 label is preserved explicitly.

These source matches explain the three GAAP disagreements. They do not certify that the historical analyst estimate used the same definition, prove every other discrepancy is an adjustment, establish an exact first public release time, or independently validate the vendor's historical version. Raw issuer GAAP is therefore not a universal replacement for the archive actuals. A fair analyst comparison needs matching estimate/actual definitions within each firm-quarter; firms need not all have identical non-GAAP adjustments.

The named source metrics, source dates, per-share adjustment lists, original source URLs and unresolved approval flags are in `data/acquired/common_calibration_eps_source_bridge_20261128/illustrative_adjusted_eps_bridges.json`. The arithmetic reproduces the issuer's displayed reconciliation; it is not a new EPS forecasting model. Captured web excerpts are labeled as excerpts rather than complete original HTML.

## Independent verification

`src/audit_archive_eps_source_agreement.py` imports no extraction/classification functions. It verifies the complete frozen source hash set and all34 new requests, loads16987 raw facts into an independent SQLite representation, reconstructs the exact original filing selection, all quarterly context/evidence multisets, Decimal comparisons and all591 classifications. It verifies that every target remains present with no automatic consensus-basis approval or changed score. The audit passes.

Five targeted guard tests also pass: later comparative filings cannot replace original values; annual EPS is not a quarter fact; a conflicting value cannot be chosen because it matches the archive; an unresolved alternate concept prevents a positive match; and a CAD/share value cannot silently become USD/share EPS. These synthetic checks test source-selection behavior, not empirical forecasting performance.

```sh
.venv/bin/python src/audit_archive_eps_source_agreement.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/test_archive_eps_source_agreement.py
```

The evaluator refuses to overwrite the first classification output. Its original plans, input hashes, new public SEC records and receipts are in `data/acquired/common_calibration_eps_source_bridge_20261128/`; all target records, counts and the independent audit are in `output/common_calibration_eps_source_agreement/`. Earlier source audits and model artifacts remain intact. No file was placed in Downloads, credential exported, browser control resumed during manual takeover, message sent, purchase made or trade placed.

## Remaining validation gate

**Access follow-up:** after the observation below, the user restored browser access. The authenticated check found an explicit institutional Zacks denial and no full I/B/E/S or Estimize subscription check. See the [new access record](wrds-estimates-access-followup.md). The earlier pending-authentication account below remains a historical observation; no source-inventory or model score changed.

This completes the declared source-agreement inventory, not the full strategy objective. The next clean calibration test requires a matched historical consensus product with documented target definitions and pre-release availability. The [Zacks/WRDS preflight](zacks-estimates-source-preflight.md) found two provider EPS products and an expired WRDS session; institutional Zacks entitlement is still unknown because manual authentication/browser return remains pending. No current browser check was attempted while control remained with the user.

The existing retrospective corrections cannot yet be promoted as a verified analyst-beating tool. Existing KR/COST forecasts remain frozen for their future releases. No profitable trading edge is verified. Once access returns, inspect product semantics before freezing and evaluating the next disjoint calibration cohort; do not score a favorable GAAP-matching subset of this consumed panel.
