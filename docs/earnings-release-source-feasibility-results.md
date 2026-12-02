# Earlier earnings-event sources are available, with timing limits

The existing local SEC histories contain **174,603 unique original Form8-K Item2.02 candidate filings across4,096 issuers** during2009–2025. All have an offset-aware acceptance timestamp and a usable primary-document URL. A separate metadata reconstruction verifies all candidates, field values, raw-file provenance and the fixed12-issuer pilot selection. This is a useful source lead for a different event-timing hypothesis, not a profitable strategy result.

The scan rehashes all6,225 canonical source files (944,995,041 bytes). It encounters546,213 original8-K source rows and13,613 amended8-K source rows; one original source row lacks item metadata. Those are source-row counts, distinct from unique earnings-related candidates. Amended reports are counted but not silently promoted to original announcements. The issuer universe remains the prior dated historical source union, rather than today's surviving tickers. Absence of an Item2.02 candidate does not establish absence of earnings: foreign/private issuers and other disclosure paths are not made complete by this inventory.

The [SEC Form8-K instructions](https://www.sec.gov/forms/form8-k.pdf) require Item2.02 to identify a related results announcement/date and include its text. The [SEC timestamp explanation](https://www.sec.gov/about/webmaster-frequently-asked-questions) distinguishes EDGAR acceptance and the official filing date. None of these metadata fields alone proves when investors first saw earnings. The cover's earliest-event date can refer to another item in the same filing.

## Fixed content pilot

All12 samples were fixed by accession/CIK hash before content review, with no return or EPS-sign selection. Every selected primary8-K and linked release exhibit was accessible through normal public web-tool extraction. All12 identify an issuer-stated release date and economic fiscal-period end. These observations are a manual content review; the independent metadata audit does not independently re-retrieve or certify those document readings. No raw HTML capture or first-public dissemination timestamp is claimed.

| Issuer | Stated earnings-release date | Fiscal-period end | SEC filing date |
| --- | --- | --- | --- |
| Liberty Media |2025-02-27|2024-12-31|2025-02-28|
| DocuSign |2020-03-12|2020-01-31|2020-03-12|
| Definitive Healthcare |2024-05-07|2024-03-31|2024-05-07|
| CBIZ |2022-07-28|2022-06-30|2022-07-29|
| Kura Sushi USA |2025-04-08|2025-02-28|2025-04-08|
| PG&E Corporation |2023-05-04|2023-03-31|2023-05-04|
| FTC Solar |2022-05-10|2022-03-31|2022-05-10|
| SiteOne Landscape Supply |2020-02-18|2019-12-29|2020-02-18|
| Celldex Therapeutics |2020-03-26|2019-12-31|2020-03-26|
| John Bean Technologies |2024-02-20|2023-12-31|2024-02-20|
| Snap-on |2020-04-21|2020-03-28|2020-04-21|
| Cboe Global Markets |2020-05-01|2020-03-31|2020-05-01|

DocuSign demonstrates a concrete date error that a metadata-only backtest could make: its cover/`reportDate` is March10, while Item2.02 and the exhibit state that earnings were reported March12. March10 refers to a CEO letter agreement under a different item. Treating the cover date as the earnings event would introduce a two-day timing error. [Original8-K](https://www.sec.gov/Archives/edgar/data/1261333/000126133320000015/docu-20200310.htm), [earnings exhibit](https://www.sec.gov/Archives/edgar/data/1261333/000126133320000015/q420ex-991er.htm).

Liberty Media and CBIZ furnish their results a calendar day after the stated release. Their SEC acceptance cannot be assumed to capture the first market reaction. [Liberty8-K](https://www.sec.gov/Archives/edgar/data/1560385/000156038525000006/lmca-20250227x8k.htm), [CBIZ8-K](https://www.sec.gov/Archives/edgar/data/944148/000162828022019785/cbz-20220728.htm). Fiscal periods also cannot be normalized silently: SiteOne ends December29 and Snap-on ends March28. Conference-call times, such as Kura Sushi's5pmEDT call, remain separate from release clocks. [SiteOne8-K](https://www.sec.gov/Archives/edgar/data/1650729/000110465920022201/tm209237d1_8k.htm), [Snap-on8-K](https://www.sec.gov/Archives/edgar/data/91440/000115752320000548/a52206739.htm), [Kura Sushi8-K](https://www.sec.gov/Archives/edgar/data/1772177/000095017025052076/krus-20250408.htm).

No first-public release clock has been verified in this pilot. The documents contain GAAP/adjusted figures, guidance and other news; incidental numerical headlines were visible during content review, but no EPS signal, accounting match to analyst consensus or payoff was computed. No existing10-Q EPS value has been backdated to an8-K event. The small pilot does not establish scalable raw-document acquisition, general announcement coverage or the accuracy of automatically extracted dates.

## Decision for the next experiment

Immediate-announcement trading is **not ready** from these metadata alone. It requires release-time sourcing and corresponding price/forecast availability. A separately defined, conservatively delayed **SEC-filing-anchored** customer-price reaction could be studied using the acceptance/filing anchor as what it actually measures; it must not be advertised as the immediate earnings surprise or first announcement. Such a different economic hypothesis needs its own frozen graph/date, signal-window, comparator, execution/cost, unknown-outcome and statistical rules before additional returns are examined. Existing failed outcomes remain consumed.

Protocol: `docs/protocol-earnings-release-source-feasibility.md`. Inventory, fixed sample and independent metadata audit: `output/earnings_release_source_inventory_v1/`. Freeze, full pilot ledger with all24 source URLs, and terminal execution logs: `data/acquired/earnings_release_source_feasibility_20261127/`. New files stay inside the project; Downloads is unchanged. The profitable-edge goal remains unmet.
