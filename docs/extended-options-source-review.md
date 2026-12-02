# Extended SPY options archive: source review

November 19, 2026. No extended-history option-strategy return has been calculated. The prior six-month pilot and its one small winning trade remain unchanged.

## Acquisition and independent checks

The public [Kaggle dataset by dudesurfin](https://www.kaggle.com/datasets/dudesurfin/spy-options-eod-volatility-surface-2010-2023), version 2 dated April 28, 2026, describes unfiltered OptionsDX SPY EOD records converted to Parquet, with restored Greeks in version 2. This is a third-party conversion of the [OptionsDX source](https://www.optionsdx.com/product/spy-option-chains/), not our independently acquired original vendor export. Treat its completeness and timing statements as source claims, not established execution facts.

The version-pinned ZIP is 509,202,154 bytes, SHA256 `b9925943a6c7e909d03deb8d5e43a1c64956132c9b93c47d4262164273dcf999`. Its 14 annual Parquet files match the public file list and byte sizes. Extraction permits only those 14 literal filenames, caps sizes and compression ratios, and retains each file's SHA256. The 33-field schemas agree across years. DuckDB 2.0.0 is installed only in the ignored workspace virtual environment from an official PyPI wheel pinned by SHA256; no global packages were updated. Metadata queries use local parameter-bound paths, a 512MB native query limit, two threads, and disabled extension auto-install/loading.

Independent inspection finds **9,468,584 paired call/put rows**, no duplicate timestamp/expiry/strike groups, no invalid strikes and consistently parseable quote-size strings. It also finds 33,460 crossed-quote rows, 1,282,195 rows without a positive IV on both sides, **26 missing exchange sessions**, and **12 non-exchange dates**. None of these is silently accepted as a valid trade. The original rows are preserved.

The non-exchange dates include the October 29–30, 2012 Sandy closures, December 5, 2018 national mourning closure and nine 2022 holidays. [SEC's contemporaneous account](https://www.sec.gov/files/rules/sro/nyse/2013/34-70099.pdf) confirms U.S. equities and options markets were closed on both Sandy dates. All sessions are checked against the previously cached SPY exchange-date calendar; holiday rows cannot supply fills. Quote records nominally decode to 16:00 New York time, except one 2010 record with a one-second timestamp difference versus minute-resolution labels. A snapshot label does not prove the bid/ask was updated at that instant.

A fixed July 4, 2022 holiday control has 4,564 expiry/strike keys shared with July 1, but no exact equality of the combined bid/ask/underlying payload. The holiday underlying is the prior official close. Do not interpret changed holiday records as trades or as proof of contemporaneous price discovery. Five fixed overlap controls against the other publisher's 2022 sample show different quotes and IVs for the same dates/contracts, consistent with potentially different snapshot/model conventions. No provider was selected based on profitable outcomes.

## Structural continuity controls

Use first exchange sessions in January–November of each year, 45–75-day expiry nearest 60, then nearest spot strike; require positive ordered bids/asks, provider IVs and sizes at selection. This is a structure check, not a trained signal or P&L evaluation. Jan–November controls avoid cross-year/right-censored exits consistently across all annual files. Keep the prior pilot's different IV construction separate.

Of **154 opportunities**, 143 select a paired structure; two selection dates are absent and nine have no eligible pair. One selected entry has unusable quotes/sizes. Two selected exits lack bids: the January 2010 $113 February-19 pair has source rows with both bids null; the July 2014 $197 August-15 pair exits on missing August 4. These cannot be omitted from results or filled with another contract. Additional missing daily marks remain recorded per structure. Observing a potential exit problem does not authorize filtering that trade out before scoring.

## Fields that prevent a direct pilot replication

The archive supplies generic `C_IV`/`P_IV`, not ask-side IV. [The vendor dictionary](https://www.optionsdx.com/option-chain-field-definitions/) does not establish the price/model behind those IVs. Do not call them ask-implied values or silently substitute them into the frozen pilot. Quotes and strike are per-share units; quote sizes are bid/ask pairs, whose ordering still requires confirmation. There is no explicit OSI identifier, root variant, standard-deliverable flag or multiplier field. A date/expiry/strike/type join is a source key, not an independent contract-term certificate.

Any longer test must disclose its IV adaptation and freeze it before P&L. Preserve the existing whole-contract budget, fees and every failed/unfilled observation if claiming continuity with the pilot. Keep cash interest separate from option profits, and do not present third-party standing-quote fills as verified execution. The extended source improves the available history but does not itself establish an edge.

Evidence: `data/acquired/options_extended_feasibility_20261119/{download_manifest,parquet_manifest,independent_metadata_audit,fixed_source_controls,monthly_contract_continuity}.json`; reproducible metadata audit: `src/audit_extended_options_source.py`; structural checks: `src/probe_extended_options_continuity.py`.
