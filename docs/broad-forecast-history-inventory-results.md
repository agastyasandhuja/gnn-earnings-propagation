# Broad historical earnings inputs: candidate coverage recovered

The next stage toward a broader forecast test recovered **2,170 historical earnings-calendar entries for all 100 fixed companies** from one immutable public archive commit. It assembled **2,261 vendor quarter records** from the original baseline history and first-complete observations, preserving baseline rows rather than overwriting them with later revisions. No model or trading performance was scored.

| Discovery check | Count |
|---|---:|
| Quarter records with a provisional calendar date | 2,194 |
| Quarter records with exactly one matching SEC Item 2.02 filing candidate | 1,566 |
| Records with multiple filing candidates | 1 |
| Quarter records sharing a provisional release date with another quarter | 200 |
| Single-filing candidates without a quarter/date collision | 1,450 |
| Companies missing a cached submissions file | 5 |
| Newly verified model-training records from this inventory | 0 |

The five missing cached submission files are BZH, ERJ, SHCO, SPNS and VRE. Missing metadata is not evidence that no filing exists. Foreign issuers and 6-K cases are not covered by the Item 2.02 discovery rule. Cached recent submissions can also omit older filings. Calendar gaps can map an older quarter to the following quarter's release; the 200 collision records remain unresolved instead of being silently treated as valid dates.

A document-review queue contains the last eight vendor quarters before each of the 21 fixed QA issuers' earliest target quarter: **168 records**, including all gaps and collisions without replacement. Of these, 111 have a single, noncolliding filing candidate. A candidate means a document to inspect; it is not a verified fiscal quarter, adjusted EPS basis, first release clock, or usable training error.

## Primary-document spot checks

The first two fixed QA issuers, NBIX and TT, were checked for their September 2024 quarter. Both have October 27 observations in an October 28 commit, preceding the October 30 releases.

- Neurocrine's vendor actual is $1.24. The [issuer exhibit](https://www.sec.gov/Archives/edgar/data/914475/000091447524000210/q3-2024xearningsrelease.htm) identifies $1.24 as GAAP diluted EPS and separately reports $1.81 non-GAAP diluted EPS. The fresh archived consensus is $1.47. A [Zacks search-index excerpt](https://www.zacks.com/stock/news/2360311/neurocrine-biosciences-nbix-q3-earnings-miss-estimates) reports the same $1.24/$1.47 actual/consensus pair, but opening the full page produced a bot challenge. This is partial provider-pair evidence, not a complete consensus-basis bridge. Do not swap in $1.81 to manufacture a supposedly comparable adjusted-EPS error. This record does not fit the existing issuer adjusted/core EPS definition without further resolution.
- Trane's vendor actual of $3.37 matches adjusted continuing EPS in its [earnings exhibit](https://www.sec.gov/Archives/edgar/data/1466258/000146625824000242/exhibit991-q32024earningsr.htm); GAAP continuing EPS is $3.43. The fresh archived consensus is $3.23. The [main 8-K](https://www.sec.gov/Archives/edgar/data/1466258/000146625824000242/tt-20241030.htm) calls this first-quarter 2024, whereas its attached release explicitly identifies third-quarter 2024. The exhibit, rather than that inconsistent main-form wording, supplies the quarter bridge. A numeric actual match alone does not independently establish the consensus definition.

Both records retain unverified consensus-basis and exhaustive-first-release flags. Neither was silently added as verified training history. These probes establish that a universal assumption that every archived actual means issuer-adjusted EPS would be unsafe; they do not establish that the archive's provider pairs are necessarily incorrect.

## Next evidence needed

Review the queued primary exhibits for period, release chronology, splits and EPS definitions; acquire their corresponding fresh pre-release consensus observations; retain missing and incompatible cases. Only then can the unchanged last-eight correction be applied when at least four comparable historical errors were available before the current forecast. Freeze a separate performance protocol before scoring the broader panel, and acknowledge that these historical outcomes have already been inspected elsewhere. No threshold, company replacement or trading rule was chosen from these coverage results.

Reproduce acquisition and discovery with `python3 src/broad_forecast_history_inventory.py acquire`, followed by `inventory` and `queue`. Local files reside in `data/acquired/broad_forecast_history_20261119/`. `python3 src/audit_broad_forecast_history_inventory.py` independently reconstructs cached calendar pages, the full vendor-quarter key set, provisional dates, filing matches, collisions and queue membership, and checks that discovery records remain unusable for training. The audit passed. All 91 existing project tests also passed; those tests do not certify accounting equivalence or profitability.
