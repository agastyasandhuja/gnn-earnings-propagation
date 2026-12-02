# Public options source: feasibility only

Checked November 19, 2026. No options-strategy P&L has been calculated from this source.

The public `post-no-preference/options` DoltHub database exposes `option_chain` and `volatility_history`. Cached schema and metadata responses are in `data/acquired/options_feasibility_20261119/`. Quote fields include bid, ask, expiration, strike, call/put, a decimal `vol` field and Greeks. Neither contract identifier, multiplier, deliverable, quote timestamp, volume nor open interest appears in this schema. The meaning of `vol` is not yet independently verified.

Date-only boundary queries find February 9, 2019 through November 18, 2026; this does not establish continuous daily coverage. The earliest date is a Saturday, so date semantics require verification before treating rows as same-day market observations. A January 2, 2024 volatility-history query returned zero symbols; missing snapshots must not be treated as genuine no-trade market days. Recent commit messages show next-day uploads, but commit timestamps alone do not establish original quote timing or public availability.

The fixed observed repository head is `0d5k0a6m5v3g5ck9hoqmbvv8p4i0tme2`. Direct commit-hash URL requests returned HTTP 400; subsequent metadata probes use documented SQL AS OF against that commit instead. No failed request is represented as an empty successful response.

Before a trading experiment: verify source and date conventions, contract units and deliverables, selected-universe historical coverage and missing exits, and actual spread/execution assumptions. Freeze the signal, selection, capital and exit rules before examining returns. An improvement in realized-volatility forecasting is not itself evidence of option profits.

The fixed-head November 18 volatility-symbol query reached the API's 1,000-row limit (`RowLimit`), so the returned alphabetic prefix is not a complete universe. Two historical date-range probes timed out. These failures are acquisition limitations, not proof of absent data. Future retrieval must use bounded primary-key partitions and validate completion status.

## Publisher description and initial quote controls

The repository's rendered About section was inspected directly. The publisher describes US equity bids/asks, volatilities and Greeks; coverage includes SPDR market/sector/industry ETFs and SPY, MDY and SPSM components. It explicitly says the oldest records are weekly, some later records Monday/Wednesday/Friday, and newer records weekdays. It does not specify the original vendor, exact snapshot time, option multiplier or adjusted-deliverable handling. `dolt_docs` contains license and general Dolt guidance, not detailed quote provenance.

An exact bounded three-date SPY query retrieves 348 full quote records without truncation, against the fixed repository head. `src/options_source_probe.py` compares nine paired-strike controls with cached same-date unadjusted Yahoo closes. Seven fit permissive American call/put bounds under 0–6% annual rates and at most $3 dividend present value. Two January 5 controls put the stock close about $0.03 and $0.09 below those permissive lower bounds. This is a timing/quality discrepancy to investigate, not proof of arbitrage, a one-day shift, or unusable entire history. Bounds cannot establish synchronized quotes, executable fills or the source vendor. No strategy profits have been inspected.

Evidence: `alignment_quotes_spy.json` and `alignment_audit_spy.json` in the acquisition folder. Two completion-status tests pass; a truncated `RowLimit` response is rejected rather than silently accepted as a complete universe. Security: fixed public HTTPS endpoint, certificate validation and TLS 1.3 minimum, bounded response size, JSON parsing and SHA256 provenance; no credentials are used. Remote general agent instructions were treated as source content and did not change the authorized workflow.

## Contract continuity failure in fixed controls

A second fixed-head query retrieves 372 contract keys on January 31, February 2 and February 5, 2024. For each original control, choose the nearest-to-56-day expiry and nearest spot strike on the entry date, then check **the identical call and put** 28 calendar days later. All three selected straddles lack both exit legs. In one case the expiry remains in the exit board but the selected strike disappears; in two cases the selected expiry also disappears. This is not evidence that the real options ceased trading. The source is a filtered board, not a continuous history of every listed contract. A generic four-week mark-to-market straddle backtest cannot silently drop these positions, switch strikes/expiries, use another contract's IV as a price, or pretend a missing bid is a real zero quote. Evidence: `exit_chain_keys_spy.json`, `contract_continuity_audit.json`.

[Cboe's options hours](https://www.cboe.com/about/hours/us-options) and [Nasdaq's hours](https://www.nasdaqtrader.com/Trader.aspx?id=optionshours) establish that SPY options can trade beyond the regular underlying close. This is a plausible explanation for small parity discrepancies, not proof of this particular dataset's snapshot time. It does not resolve missing exact contracts. A separate KO single-stock control returns 140 quotes, showing the source contains individual stocks as well as ETFs; that alone establishes neither continuous coverage nor execution quality.

## Additional public source located

The [HistoricalData.net publisher](https://historicaldata.net/options.html) offers a free 239MB July–December 2022 sample for TSLA, KO, SPY and SPX/SPXW, with explicit contract identifiers, style, quote dates, bid/ask, sizes, volume, open interest and underlying prices. It is being acquired for independent source/continuity checks. Six months and four underlyings cannot establish a durable edge. The site's quality claims are publisher claims until reproduced; bundled verification scripts will not be executed as trusted code.

[OptionsDX](https://www.optionsdx.com/faq/) also advertises free historical downloads, but says checkout/account access is required. No account was created, personal information submitted, or purchase made.

A recursive filename-only Downloads check excluded dependencies and found no OptionMetrics CSV, Parquet, DTA or SAS exports or project volatility notebooks. Other trading project folders contain unrelated strategy outputs; they are not represented as the team's missing options data.

## Independent sample audit completed

The public sample download is 238,583,748 bytes, SHA256 `8517b069f4d41e44f950dc79a3cdab694359b0fae91664190011e39dd8e48b76`. `src/audit_options_sample.py` independently verifies all **127 daily CSV files and 4,294,301 records** against the publisher's byte sizes and SHA256 values, parses every row for the fixed 34-field shape, and verifies the file dates against the previously acquired Yahoo SPY session calendar. It reads ZIP members without extraction and executes no bundled code. This establishes file integrity and structure, not independent market truth.

Fixed continuity controls use first sessions of July–November, SPY and KO, 50–65 calendar days to expiry nearest 56, nearest spot strike, next-session entry and exit 21 sessions later. Four of ten controls select a paired straddle; all four have both exact contract IDs and positive ordered bid/ask quotes at entry and exit. Six controls have no qualifying expiry; they remain explicit, not silently dropped or reclassified as missing trading days. This is not proof that listed contracts are missing: the selected maturity interval can simply have no listed expiration. These controls establish improved contract continuity where selected, not a traded result or an optimized maturity rule.

All eight entry/exit observations for the four selected straddles have blank quote timestamps. The README confirms that pre-August-2026 timestamps are absent throughout the archive. It also states that adjusted-contract deliverables/multipliers are not supplied. Before a pilot, restrict to independently verified standard contracts, lag all selection signals, report the standing-quote/execution assumption, retain missing exits, and freeze any practical maturity-window choice before looking at profits. Preserve the original 50–65-day control results if another maturity convention is added.

Local evidence: `data/acquired/options_sample_2022H2/independent_source_audit.json`. The downloaded sample remains ignored by Git. No costs were incurred, accounts created, messages sent, or trades placed. The source permits evaluation of free samples; its redistribution restrictions are retained with the original archive.
