# Merger claims implemented; profitability remains unassessable

The new source-only conversion logic is implemented and verified against the complete 101-case inventory. It constructs legal cash receivables, successor-share entitlements and contingent-right quantities. It does **not** apply those claims to the original accounts, mark them as paid, invent an exit fill or calculate a new return. The first stopped account results and all fixed targets remain unchanged.

All 94 merger completion dates now have explicit clause or acquirer retrospective support. The remaining17 date checks are saved in `primary_term_date_followup_batch03.json`; Martek's acquirer confirms February25,2011 closing, distinct from its February28 announcement. [DSM retrospective Q1 report, page6](https://www.dsm-firmenich.com/content/dam/dsm-firmenich/investors/documents/historical-information/results-pressreleases-publications/pres-to-investors-edition-q1-2011.pdf).

Three of the five election-dependent outcomes now have reviewed passive/non-election allocations:

| Security | Observed non-election outcome per old common share |
| --- | --- |
| Broadcom Corporation2016 | Approximately $51.4829 plus0.0242 Broadcom Limited ordinary shares |
| Switch and Data2010 | $7.94189104 plus0.11321688 Equinix common shares |
| VMware2023 | $142.50 cash; no Broadcom stock allocation |

These are contractual source observations, not instructions to make an election or proof of a particular broker's behavior. Broadcom2016's published amounts are approximate. Fractional-share cash, actual delivery/payment availability and dated successor trading identities remain separate work. [Broadcom2016 final election release](https://www.sec.gov/Archives/edgar/data/1649345/000119312516446881/d114853dex992.htm), [Equinix final acquisition report](https://investor.equinix.com/sec-filings/all-sec-filings/content/0001193125-10-104230/d8k.htm), [VMware final election update](https://www.broadcom.com/company/news/financial-releases/61501).

PepsiAmericas and Pepsi Bottling Group remain unresolved pending final proration. Knowing their default is stock subject to proration does not justify a pure-stock or deal-wide50/50 allocation. All seven nonmerger quote cases remain retained, including the two unavailable scheduled exits identified in the earlier review.

## Implementation and verification

The builder produces92 cases with proportional legal claims, two unresolved non-election allocations and seven unresolved quote cases. Across the92 cases there are87 cash receivables,21 successor-share entitlements and one contingent-right quantity. These counts are source components per one old share, not actual funded positions, dollars earned or completed trades. All109 components retain unknown valuation and unverified payment/delivery; none is immediately spendable or approved as an account override. The contingent right retains its quantity without a zero or milestone face-value mark.

An independent source-field replay, importing no production helper, reconstructs all101 cases and all109 component quantities with exact rational arithmetic. It checks original identifiers/dates, non-election source choice, decimal quantities, unknown states, source hashes and zero override/spending flags. This verifies transcription and arithmetic; it does not certify legal interpretation, broker elections or liquidity.

All267 project tests pass. Tests cover mixed cash/shares, fractional quantity arithmetic, VMware's non-election cash outcome, unresolved proration, an unvalued contingent right, contradictory source terms, duplicate/mismatched issuers and malformed/nonfinite/negative quantities. The first full-data build rejected SendGrid's explicit zero cash field because stock-only sources elsewhere use null. That validation attempt stopped before creating its output directory. The correction accepts an explicit decimal zero while still rejecting positive contradictory components; the source ledger was not changed. The failure and pre-rebuild correction record are preserved.

The implementation uses bounded decimal strings and safe JSON, fixed project-local paths, SHA256 source checks and exclusive new-output creation. It performs no credential handling, remote fetch, shell invocation or executable deserialization. CodeGuard input-validation and serialization rules were applied.

## What remains before a new account test

Resolve the two remaining proration outcomes. Reconcile event ordering, successor identity, cash availability and fractional delivery. Add separately verified handling for an intermediate missing mark versus an unavailable scheduled-exit trade. Preserve the nonmarketable contingent right explicitly. Any account convention for receipts or valuations must be documented as a convention and frozen before resumed payoff; a legal entitlement alone is not broker cash. The original strategy's economic evidence remains incomplete, and no profitable edge or analyst-baseline superiority has been established.

The [pre-implementation protocol](protocol-filing-reaction-entitlement-ledger.md), source index `term_review_status_batch04.json`, `contingent_right_terms_observations.json`, code and tests are preserved. Generated claims, manifest and source-field audit are in `output/filing_customer_reaction_v1/corporate_source_recovery_v1/entitlement_ledger_v1/`. All files are inside the project; Downloads is untouched.
