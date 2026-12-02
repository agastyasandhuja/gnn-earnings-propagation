# Shared-calibration source clocks: all36 flags reviewed

The remaining24 original SEC main forms have been reviewed, completing all36 flagged primary records. This closes the flagged-form review queue; it does **not** certify all earnings dates, accounting definitions or the 3.93% post-hoc forecasting gain. The trading goal remains unachieved, and the existing scores and forecasts are unchanged.

## Review scope and findings

The [original diagnostic](common-calibration-diagnostic-results.md) inventoried591 forecasts and identified35 archive-observation gaps above14 days plus one negative gap. The twelve largest positive gaps were already reviewed. This follow-up froze the remaining24 URLs without selecting by forecast error or dropping any observation.

| Main-form review category | Records |
| --- | ---: |
| Preliminary, partial, guidance, cash, commodity or other non-results updates |34|
| Annual-results release requiring a quarterly EPS bridge |1|
| Quarterly-results press release after a10-Q containing the same quarterly EPS |1|
| Total flagged records reviewed |36|

The classifications are manual source review, with selected exhibits additionally inspected. “Partial update” does not mean no financially useful information was public: preliminary revenues, guidance and tax changes may matter before final EPS. It means the form is not a certified complete exact-quarter EPS release clock. The eleven earlier partial forms and23 newly reviewed partial/other forms remain in the original performance panel.

Concrete examples include [Workday's restructuring and guidance update](https://www.sec.gov/Archives/edgar/data/1327811/000132781125000030/wday-20250205.htm), [Crown Castle's lease-termination announcement](https://www.sec.gov/Archives/edgar/data/1051470/000105147026000003/cci-20260112.htm), and [Cinemark's box-office achievements release](https://www.sec.gov/Archives/edgar/data/1385280/000119312526004875/cnk-ex99_1.htm). All were discoverable under an Item2.02 rule, but their content does not supply the required final quarterly EPS date. A generic item code is insufficient for matching an earnings target.

## Independent periodic-filing inventory for the full591

The separately frozen [inventory protocol](protocol-periodic-earnings-clock-inventory.md) checks every original primary forecast against cached original10-Q/10-K metadata, admitting report dates within seven calendar days of the vendor target period for source discovery. This window accommodates week-based fiscal periods; it does not certify the mapping. Amendments are not substituted for original filings. Annual filings are not silently treated as directly reported standalone fourth-quarter EPS.

| Inventory finding | Records |
| --- | ---: |
| Forecasts with at least one periodic-filing source candidate |591 of591|
| Distinct issuers |84|
| Missing candidate or ambiguous distinct report dates |0|
| Earliest periodic filing before selected Item2.02 proxy |2|
| Earliest periodic filing before forecast commit's New York date |0|
| Earliest periodic filing on forecast commit's New York date |0|
| Earliest periodic filing before archive actual observation's New York date |444|
| Automatically approved exact-quarter EPS clocks or consensus bases |0|

These results check one specific publication channel. They do **not** prove every forecast preceded the first public press release, nor prove that a possibly adjusted archive EPS target appeared in the periodic filing. Matching records provide documents to inspect, not certified model labels. Cached submissions can omit sources. No candidate was chosen or excluded based on its effect on MAE.

## The negative gap has an ordinary source explanation

For GOSS's March2026 quarter, the archive's dated actual observation falls on May17 in New York, before the selected May18 results8-K. That alone might look suspicious. However, the [original quarterly filing](https://www.sec.gov/Archives/edgar/data/1728117/000172811726000032/goss-20260331.htm) already reports basic and diluted quarterly GAAP EPS of−$0.20, matching the archived value. Its [SEC filing index](https://www.sec.gov/Archives/edgar/data/1728117/000172811726000032/0001728117-26-000032-index.htm) records filing on May15. The [May18 press release](https://www.sec.gov/Archives/edgar/data/1728117/000172811726000036/goss-20260518xexx991xearni.htm) repeats that quarter's result.

Thus the observed ordering is consistent with the number being publicly available in the10-Q before archive ingestion and the later press release. It is not evidence of future-label access. May15 is a demonstrated latest-publication bound, not an exhaustively established first disclosure. The forecast used a May3 snapshot; it is earlier than this identified filing. The consensus accounting definition and exact historical public push time remain unverified, so this one source match does not certify the full forecast comparison.

## Verification and interpretation

`src/audit_periodic_earnings_clock_inventory.py` imports no inventory implementation. It independently reconstructs all591 candidate sets and chronology flags from metadata, verifies the entire36-record flagged selection, checks source hashes and that short evidence anchors occur in the corresponding page excerpts, confirms the GOSS value/period/publication bridge, and checks that no score exclusion or EPS-basis approval was created. All checks pass. Mechanical source-anchor checks do not independently certify the manual interpretation or exhaustive first public disclosure.

Reproduction:

```sh
.venv/bin/python src/audit_periodic_earnings_clock_inventory.py
```

The original twelve-form review remains preserved. New source excerpts and the complete36-form review are in `data/acquired/common_calibration_clock_followup_20261128/`; all591 filing candidates and the independent audit are in `output/common_calibration_periodic_clock_inventory/`. Excerpts are labeled as excerpts, not complete saved HTML. All task files remain in the project.

The next forecast validation must reconcile the true target period, first relevant EPS disclosure and consensus/actual basis, then compare the unchanged shared correction against a same-time consensus on unused data. The [WRDS/Zacks source check](zacks-estimates-source-preflight.md) is still awaiting the requested sign-in; no browser control was resumed while user takeover was pending. No new forecast fit, error score, trading result, live order or purchase occurred in this follow-up.
