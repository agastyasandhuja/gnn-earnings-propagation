# Historical consensus source preflight: Zacks via WRDS

**Later access observation:** authentication was restored on November 28. The live Zacks page explicitly denied institutional `zacks_all` access, and the products table showed no subscription check for full Zacks, I/B/E/S or Estimize. See the [authenticated follow-up](wrds-estimates-access-followup.md). The expired-session account below is preserved as the earlier observation, not the current access state.

The shared-calibration development result is positive but remains post-hoc and source-qualified. Before another model or return test, check whether the authorized UMass WRDS account has **Zacks EPS Consensus and EPS Surprise/Actuals**. I/B/E/S was unavailable at the earlier account check; this does not establish Zacks entitlement either way.

## Current access observation

On November28,2026 the old Chrome query page still displayed an account header. Following its visible AllData navigation reached an explicit **PleaseLogin** page stating that login is required. A newly opened WRDS home tab also showed anonymous login fields. The stale query header therefore did not prove a live session. No new dataset entitlement was inspected, query submitted or result downloaded. Zacks access is **unknown pending authentication**, not unavailable. The original query was11950952; its already cached project export remains local, and no rerun was requested.

Only the existing WRDS sign-in needs user action. Do not request the password in chat, extract credentials/cookies, change credentials, or purchase access. Once signed in, inspect the subscribed product navigation and its documentation before acquiring any numerical evaluation outcomes.

## Primary-source findings that affect the next test

The current [Zacks provider FAQ](https://zacksdata.com/consensus/faq/) distinguishes two EPS products: the proprietary BNRI definition and a Street definition. Both estimates and actual EPS must come from the same documented definition. A generic “adjusted EPS” label or matching number does not establish comparability. The provider specifically identifies stock-compensation treatment as a source of differences. Its retail website uses Street consensus, while quantitative research products can use BNRI. Thus a clean WRDS extraction would not automatically reproduce the public archive's or Robinhood's target, nor prove an independent analyst population.

The older [WRDS Zacks overview](https://wrds-www.wharton.upenn.edu/documents/1174/Zacks-One-Sheet.pdf) describes BNRI adjustment and historical consensus/actual/surprise products. The current FAQ and older overview are context, not proof of the semantics or historical rules of the particular subscribed table. Read that table's own dictionary and historical revisions. Keep differing guidance/outlier descriptions in older and newer documents visible rather than assuming rules have never changed.

The [provider's historical-data description](https://www.zackspro.com/historical.asp) lists report date, entry date, fiscal quarter, actual, consensus and adjustments among surprise fields. A reported-date consensus stored alongside an actual is not automatically a forecast observed before public release. A valid test needs separate estimate observation/availability timing, exact target period and actual availability, with corporate-action and definition metadata.

## Acquisition gate before a new test

1. Verify institutional entitlement by the live product page. Preserve an access-denied outcome without trying alternate credentials or purchasing a subscription.
2. Inspect EPSConsensus and Surprise/Actuals dictionaries, coverage, stable security IDs, issuer/name histories, fiscal target periods, currencies, per-share adjustments, report/entry/observation dates, correction policies and EPS-definition fields. Capture definitions before numerical outcomes. Avoid treating a current master ticker as historical identity.
3. Determine whether the source supports strictly pre-announcement snapshots and information availability, rather than merely current revised history. When release time is absent, use a decision strictly before the release calendar day. Backfilled actuals cannot train a prediction before their entry/availability date. A post-report estimate cannot be a baseline.
4. Once the table semantics are known, freeze one disjoint calibration cohort, one unchanged shared-median rule, its training/evaluation periods and one same-information-set consensus baseline before looking at that cohort's EPS errors. Recompute historical corrections within the documented product; do not transfer a coefficient from mixed public-archive targets. Date-only, revised-history and shared-upstream-provider limitations must remain explicit.
5. Require independent issuer/period/EPS-basis checks, chronological source reconstruction, whole-period uncertainty and an independent numerical replay. A favorable historical calibration result is forecasting evidence, not a profit result. It cannot alone complete the trading objective.

If this subscription lacks the needed data, retain the access result and continue the public source-clock reconciliation. Keep the existing forecasts and prospective ledgers unchanged. No scores, forecasts, trades or purchases were produced during this source preflight. All task artifacts belong in the working project, not Downloads.
