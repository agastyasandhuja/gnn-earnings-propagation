# Shared earnings calibration: positive development lead, source validation incomplete

A shared correction to captured analyst consensus has a **3.93% relative reduction in historical normalized EPS error** on the existing broad panel. This is the most concrete new lead from this follow-up: test a common, historically learned correction before adding company-specific or graph complexity. It does **not** establish an analyst-beating tool or profitable trading edge. The result is post-hoc, the outcomes were already consumed, and target accounting definitions and exact earnings clocks remain unverified.

The [diagnostic protocol](protocol-common-calibration-diagnostic.md) preserves the original failed company-correction experiment. No existing forecast, history, source or score was overwritten. No new correction was fitted: this follow-up compares the already saved common baseline directly with the already saved unchanged consensus. The baseline uses the median of previously available normalized errors across the covered firms, not a constant chosen from current outcomes:

`forecast EPS = captured consensus + abs(captured consensus) * median(previously available normalized errors)`.

This is calibration of a provider archive's EPS target. It supplies no graph information and makes no stock-price prediction. Systematic historical EPS beats need not be unexpected by investors.

## Numerical evidence

| Existing fixed panel | Reports | Companies | Unchanged consensus error | Common correction error | Improvement |
| --- | ---: | ---: | ---: | ---: | ---: |
| Primary | 591 | 84 | 33.3850% | 32.0745% | 1.3104pp |
| Original equal-event/filing-date sensitivity | 532 | 82 | 33.4721% | 31.9588% | 1.5133pp |

Error is issuer-equal mean `abs(actual EPS - forecast EPS) / abs(captured consensus)`. It is not a return, hit rate or percentage of predictions that were correct. The original $0.01 denominator floor remains fixed; errors above it are not clipped. Comparisons use identical records, targets and denominators.

On the primary panel, **64 of 84 issuers improve**, as do all **eight filing-calendar-quarter blocks**. The descriptive 95% whole-quarter bootstrap interval for improvement is **[0.9443, 1.6498] percentage points**, from 5000 resamples with seed17. The original date sensitivity gives [1.0991, 1.9426]pp. These are newly calculated post-hoc uncertainty summaries, not prespecified success gates, fresh independent confirmations or project-wide multiplicity corrections. Eight blocks and source ambiguity limit inference.

The unchanged company-specific correction still fails its original primary comparison. A positive baseline follow-up cannot reverse that decision. Likewise, this result does not prove superiority to the latest properly matched Street estimate: the original forecast observation is chosen relative to a provisional filing clock and can be materially earlier than a true EPS release.

## Full timing inventory and primary-source review

All591 primary records were checked for the gap between the selected Item2.02 filing proxy and the first archive observation of the stored actual, using New York dates. **35** gaps exceed14 days; **23** exceed30 days; the largest is74 days. One is−1 day, which can reflect after-hours/UTC observation conventions and is not itself proof of leakage. A gap is a review flag, not an automatic date error or performance exclusion. The other records are not thereby certified.

The twelve largest positive gaps were selected before reviewing their documents, with ticker/quarter tie breaks and no reference to forecast losses. All twelve primary SEC forms were reviewed. Eleven concern preliminary, partial, guidance, cash or commodity information; the remaining form is an annual-results announcement requiring a quarterly EPS bridge. None of these twelve received an approved exact-quarter EPS clock or consensus accounting-basis flag. No record was dropped or rescored.

| Issuer and vendor target quarter | Proxy filing | What the reviewed main form describes |
| --- | --- | --- |
| FDMT Dec2025 | Jan7,2026 | Preliminary year-end cash, expressly incomplete financial results |
| ADCT Dec2025 | Jan8,2026 | Preliminary revenue and cash |
| FWRG Dec2024 | Jan13,2025 | Preliminary operating results; issuer year ends Dec29 |
| PRLD Dec2025 | Mar10,2026 | Full-year results; exact quarterly EPS bridge and delayed archive observation unresolved |
| FDMT Dec2024 | Jan10,2025 | Pipeline and cash-runway update |
| ANIP Dec2024 | Jan13,2025 | Selected preliminary financial results and guidance |
| ANIP Dec2025 | Jan12,2026 | Selected preliminary financial results and guidance |
| EOG Dec2025 | Jan12,2026 | Commodity derivatives, cash settlements and price realizations |
| FWRG Dec2025 | Jan12,2026 | Preliminary operating results; issuer year ends Dec28 |
| MDGL Dec2024 | Jan13,2025 | Preliminary sales and cash |
| AMRX Dec2025 | Jan13,2026 | Investor-conference full-year guidance update |
| PRAX Dec2025 | Jan6,2026 | Preliminary cash balance |

The [FDMT January2025 filing](https://www.sec.gov/Archives/edgar/data/1650648/000095017025003832/fdmt-20250110.htm) concerns pipeline and cash runway; its later [February28 annual-results filing](https://www.sec.gov/Archives/edgar/data/1650648/000095017025030020/fdmt-20250228.htm) explicitly announces2024 results. This establishes a concrete distinction between the selected partial update and the later results announcement. It does not automatically certify the vendor's quarter or EPS basis.

The [PRLD annual-results filing](https://www.sec.gov/Archives/edgar/data/1678660/000119312526099424/prld-20260310.htm) is a counterexample to treating every large lag as a wrong filing: it announces the year ended2025. Its inspected exhibit supplies annual EPS, which cannot simply replace a quarterly target. Do not derive quarter EPS by subtracting annual and nine-month per-share figures with different denominators. Likewise, preliminary revenue information may be relevant before final EPS, but that does not make it the exact EPS announcement clock.

Every reviewed URL, short evidence anchor, interpretation and unresolved flag is retained in `data/acquired/common_calibration_diagnostic_20261128/source_clock_review.json`. Saved web-tool excerpts are explicitly labeled excerpts rather than complete original HTML; incidental secondary search results were not used for certification. The table reflects manual main-form review, with selected exhibits also inspected, not a claim that every exhibit or earlier preliminary disclosure was exhausted.

## Verification and next decision

The [complete clock follow-up](common-calibration-clock-followup-results.md) subsequently reviewed all36 flagged forms and inventoried periodic-filing candidates for all591 primary reports. Most flagged forms describe partial or other non-results updates; none was automatically promoted into a certified EPS clock or removed from the old scores. The single negative gap is explained by an earlier10-Q containing the same quarterly GAAP EPS before the later results press release.

The subsequent [full EPS source inventory](archive-eps-source-agreement-results.md) classified all591 archived actuals against original direct-quarter GAAP contexts. Three inspected disagreements match legitimate issuer-adjusted EPS figures, reinforcing the need to match the estimate and actual definitions rather than replace all targets with GAAP. No matching subset was rescored or promoted as confirmation.

`src/audit_common_calibration_diagnostic.py` imports no scorer functions. It reconstructs Decimal losses, builds separate issuer/quarter sum-and-count matrices, regenerates all5000 bootstrap samples for both panels, checks every issuer and quarter comparison, reconstructs all591 timing rows and the twelve-record queue, and verifies source hashes and that each evidence anchor occurs in its corresponding captured page excerpt. Numerical and provenance checks pass. Checking anchors does not independently certify the manual interpretation, EPS basis, public availability or source completeness.

The first numerical audit is preserved separately from the later audit with source-anchor checks. The source/prediction/protocol freeze precedes this new diagnostic calculation, not the already consumed original outcomes. Results are in `output/common_calibration_diagnostic/`; source records are in the project acquisition directory. Nothing was written to Downloads.

```sh
.venv/bin/python src/audit_common_calibration_diagnostic.py
```

The next useful work is to reconcile exact report periods, first EPS release clocks and consensus/actual accounting definitions, then test the unchanged shared correction on unconsumed companies or genuinely future reports. A subsequent [Zacks source preflight](zacks-estimates-source-preflight.md) identifies distinct Street and BNRI definitions; the WRDS session currently requires a new sign-in before institutional entitlement or table metadata can be checked. No access denial for Zacks has been established. Keep the existing KR/COST prospective forecasts unchanged. Do not select a favorable corrected subset, create another stock-price rule from this retrospective gain, or call the trading goal complete. The current evidence supports a **forecasting research lead**, with source repair and independent validation still required.
