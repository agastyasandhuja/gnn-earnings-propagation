# Received-stock inputs recovered and source conventions compared

All five published non-election allocations are now collected. The final Pepsi announcement supplies the last two: its percentages are approximate, so the derived proportional amounts retain that limitation. Broadcom2016 also reports an approximate allocation. None is approved as an exact settlement record. [PepsiCo final announcement](https://pepsico.mediaroom.com/index.php?item=266&s=43).

The updated source-only ledger retains all101 cases:94 with legal claims and seven nonmerger quote cases. Its components are89 cash receivables,23 successor-share entitlements and one unpriced contingent right. These are per-old-share components, not actual funded trades or profits. Every claim remains unverified for spending, payment and delivery. The earlier92-claim-case ledger and its audit are preserved.

## Received-stock source coverage

The23 successor-stock cases have132 distinct required stock-days, fixed from two actual sessions before completion through each original latest exit. All132 are present in the unchanged full WRDS gzip, with no missing or ambiguous effective used-field rows. All carry TR/A/RW/N source flags. A separate Python CSV parser scanned all40,564,664 original rows and exactly reproduced the selected raw rows, effective rows and calendar keys against DuckDB's extraction. This is a source-field audit, not a certificate of broker fills or delivery.

Each case has one discovered candidate PERMNO after distinguishing the actual named issuer from similarly named entities such as Enbridge partnerships. Historical name/link candidates are not automatically approved legal mappings. Broadcom2016 remains an explicit exception: the dated provider row still names Avago/CIK0001441634 while the merger documents identify new Broadcom Limited. The daily source changes its CUSIP from Y0486S10 on January29 to Y0982710 on February1 under PERMNO93002. The new issuer/class and this dated source continuity must be reconciled in a scoped mapping; the original identity dataset is unchanged. [Primary merger description](https://www.sec.gov/Archives/edgar/data/1054374/000119312516446902/d114920d8k.htm), [later institutional filing identifying Broadcom Limited's Y09827109 common class](https://www.sec.gov/Archives/edgar/data/102909/000093247117001861/broadcomltd.htm).

## Why vendor terminal values need reconciliation

The frozen comparison displays both legal-day and source-gap-day references. It retains the contingent right as unpriced, flags Dell's separate dividend and never chooses whichever date matches better. It compares91 vendor-terminal unit values across all101 retained cases; the three merger quote cases without a terminal flag are not misclassified as terminal returns. Independent Fraction arithmetic verifies all188 date-specific reference rows and the two newly derived Pepsi allocations.

Examples below compare the vendor terminal implied value with the published cash-plus-candidate-stock reference on the source-gap day. They are dollars per old common share, not portfolio returns or independently verified broker proceeds.

| Case | Vendor implied unit | Source-gap reference | Interpretation requiring treatment |
| --- | ---: | ---: | --- |
| VMware |195.87324016|142.50|Published non-election cash differs from the vendor terminal convention |
| RTI |27.18238968|28.201740|Received Alcoa shares must retain dated equity exposure; clocks/conventions differ |
| Switch and Data |20.04999985|19.6360625752|Final non-election mix differs from headline alternatives |
| Dell |13.87999998|13.75|The$0.12999998 residual is consistent with the separately described$0.13 dividend; holder eligibility and prior credits still require reconciliation |

Dell's original filing explicitly describes the separate dividend for shares held at the October28 close and withdrawal effective at the October29 trading close. These are distinct from the vendor's October30 terminal row. A cash amount or date must not be silently substituted for the other. [Dell completion report](https://www.sec.gov/Archives/edgar/data/826083/000119312513416110/d619138d8k.htm).

These differences do not establish that either source is wrong, or that the strategy works. They establish why treating every terminal return as immediate cash, or valuing a stock merger at a single headline number, would not implement the specified holder policy.

## Current next step

Implement the received-asset account with explicit treatment of the legal conversion clock, separate distributions, cash availability, successor identity, fractional-share proceeds and the nonmarketable right. Distinguish a missing intermediate mark from an unavailable scheduled-exit trade. Any research convention for delivery, fractional holdings or valuation must be named, frozen and independently checked before resumed scoring; it cannot be called observed execution or replace the original strict test. No portfolio score has been resumed, and no profitable edge has been verified.

Artifacts are in `corporate_source_recovery_v1/received_asset_inputs_v1/` and `corporate_unit_reconciliation_v1/`. The former contains the new per-old-share claims, candidate requests, fixed132-key CSV, compact database and separate-parser audit. The latter contains every unit comparison and the independent rational-arithmetic audit. Source/implementation freezes and terminal logs remain in the project data directory. Downloads is unchanged.
