# Historical earnings identity: mapped and independently checked

The broad SEC earnings test now has a historical issuer-to-stock mapping source. This is completed identity/source work, not a profitable strategy result. The [acquisition protocol](protocol-wrds-sec-historical-identity.md) was frozen before the new WRDS request.

WRDS query **11956032**, document **29925624**, returned **1,109,904 rows**, all eight link classes and all companies, with no date, survivor or outcome filter. The 8,617,095-byte gzip source has SHA256 `31e42df02e8b1db2c7c46c35ceb5ea1c7bcc8777b872a8f510e1ef377a280764`. Its full stream checks 123,147,311 decompressed bytes. The retained project copy was rehashed before removing the matching Downloads file.

The export supplies the stock link's effective dates and company-description history's effective dates, plus historical CIK (`HCIK`). The current CIK is retained only to diagnose differences. The [official WRDS overview](https://wrds-www.wharton.upenn.edu/pages/support/manuals-and-overviews/crsp/crspcompustat-merged-ccm/wrds-overview-crspcompustat-merged-ccm/) defines first/last effective link dates, open-ended SAS B/E codes, link classes and primary/secondary issues. Historical-description endpoints are inclusive. In this CSV, the E marker is explicit; an empty date is not silently considered open.

Intersecting both inclusive date ranges produces **150,269 distinct usable historical identity intervals**, retaining all link classes for QA. Raw rows are quarantined in a fixed sequence:

| Reason | Raw rows |
| --- | ---: |
| No positive linked PERMNO | 714,489 |
| Missing/invalid historical CIK after a valid PERMNO | 70,807 |
| Non-overlapping stock-link and company-description intervals | 174,339 |

There are no unknown/inverted date endpoints among the other candidates. All source rows are exact-distinct. There are **34,502 raw rows** with a valid historical CIK different from the valid current CIK; this is a row count, not a count of companies. Substituting current CIK for the dated field would therefore change identities. Multiple securities and overlapping legal identifiers also remain explicit, rather than being resolved by current ticker or a favorable return.

## Coverage against the existing fixed formation panel

| Dated formation-row outcome | Count |
| --- | ---: |
| One historical CIK | 165,974 |
| Missing historical mapping | 21,393 |
| Competing historical CIKs | 126 |
| Total existing stock/month formation rows | 187,493 |

The early missingness is substantial: all 8,838 formation rows in 2005 lack a dated historical CIK, and the main company-description history starts in 2007. This does not justify copying today's identifier backward. For 2013–2025, 124,534 of 124,872 rows have one historical CIK; 247 are missing and 91 have competing CIKs. These counts use all link classes for source QA and do not define final trading eligibility. A source-unique CIK is also not automatically a unique tradable share class.

The four SEC pilot issuers resolve to PG→PERMNO 18163, KO→11308, WMT→55976 and KHC→15408. KHC's historical CIK intersection starts in July 2015; predecessor earnings must not be transferred backward merely because a current brand/ticker matches. The source preserves 11,553 CIK/snapshot cases with simultaneous multiple securities across all classes, relevant to primary-issue checks.

A separate SQL reconstruction reads the original licensed gzip without importing the preflight engine. It verifies every normalized identity interval, every dated formation-coverage row, quarantine precedence, special endpoints, current-versus-historical differences and the historical CIK set. All **150,269 intervals and 187,493 dated coverage rows** agree exactly. Four additional identity tests cover missing historical CIKs, disjoint intervals, inclusive one-day validity and explicit versus missing open-date markers. With acquisition-response tests, the project suite passes **134 tests**.

Private artifacts: `data/acquired/wrds_sec_identity_20261126/` and `output/wrds_sec_identity_preflight/`. Source license restrictions remain in force. Historical validity dates are identity evidence, not proof of original vendor delivery or absence of historical revisions.

## Earnings experiment now acquiring data

The broader source list contains **4,153 historical CIKs** attached at the corresponding month to graph-mapped securities in 2009–2025, including potential customers outside the supplier cohort and identities of companies that later disappeared. It is not today's ticker list. Competing/all-class identities are retained for acquisition coverage; final eligibility uses the stricter frozen rules.

The [reported-earnings graph protocol](protocol-sec-reported-earnings-graph.md) fixes one new hypothesis before the broad download: customers' same-filing, split-consistent year-over-year GAAP EPS growth predicting supplier returns. It retains long-only industry allocation, next-session-close execution, 25 bp costs, unresolved outcomes and six fixed comparators. It does not use analyst consensus or claim forecast accuracy against analysts.

The official individual SEC concept API acquisition is running with a fixed 8,306-job schedule, bounded responses, at most two sequential requests per second and a stop on access/rate-limit denial. A single public bulk-archive metadata request returned HTTP 403 and was not retried. Source acquisition uses the separately documented individual API that served the fixed pilot; no alternate user agent, proxy or credential is used. No new hypothesis payoff, model fit or profitable edge has been evaluated. The current execution handle must be checked live before any resume; a status file alone is not proof that the process is running.
