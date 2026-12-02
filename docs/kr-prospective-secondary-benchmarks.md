# Kroger forecast now has additional pre-report benchmarks

The unchanged Kroger forecast is $1.2115852273 EPS, issued November26 before the scheduled December3 report. On November27, three additional public expectations were separately captured and locally anchored without changing that primary forecast, its original $1.17 archived benchmark or its score ledger. No new actual was requested or scored.

| Captured expectation | EPS | Our forecast minus display |
| --- | ---: | ---: |
| Earnings Whispers consensus | $1.17 | +$0.041585 |
| Earnings Whispers proprietary whisper | $1.20 | +$0.011585 |
| MarketBeat upcoming consensus, Fiscal.ai source | $1.16 | +$0.051585 |

Sources: [Earnings Whispers upcoming Kroger display](https://www.earningswhispers.com/stocks/KR), [MarketBeat upcoming Kroger consensus](https://www.marketbeat.com/stocks/NYSE/KR/earnings/). The numbers were selected before the future outcome, after their display values were seen. They are not a provider-blind selection or a backdated baseline at the original model issuance. Web extraction establishes what was captured, without proving publisher update time or that these are the latest available forecasts.

The model is only about1.16 cents above the published whisper. That is a stronger comparison than assuming the entire difference from the original weekly consensus is unique information. Neither numerical proximity nor a different website establishes an independently sourced analyst panel, an earnings forecast winner, market mispricing or a profitable trade. The [provider describes](https://www.earningswhispers.com/about) its whisper as a measure distinct from published consensus; its marketing accuracy/return claims were not treated as verified project evidence.

The primary forecast remains a trailing-eight historical-bias correction, not a GNN, network estimate or stock-return prediction. All three additional observations are retained regardless of what Kroger later reports. They are secondary benchmark observations, not replacement primary forecasts.

## Compatibility still requires checking

MarketBeat's dated upcoming card says December3,2026 with $1.16, but surrounding text inconsistently labels the fiscal quarter Q3-2027 and Q3-2026. The previous-quarter card's $1.05 is explicitly not used as the upcoming estimate. The dated future event provides provisional alignment; it does not resolve the fiscal-label conflict. The archive's standardized target key2026-10 remains distinct from the issuer's economic quarter-end convention.

Earnings Whispers' prior-report page maps September11,2026 to its vendor-standardized July2026 quarter. Its displayed $1.09 actual agrees with adjusted EPS in the attached issuer release, which separately identifies $1.05 GAAP and an August15 economic quarter end. This is supporting evidence of an adjusted-EPS comparison in that earlier quarter, not a certification of the upcoming forecast's basis or every future nonrecurring adjustment. [Prior publisher report and attached release](https://www.earningswhispers.com/epsdetails/KR/202607).

All new records initially retain `eps_basis_verified=false`, `approved_for_scoring=false`, unknown publisher-update time and unverified independence of upstream analyst populations. Zacks' attempted article returned a bot interruption and supplies no numeric benchmark. That interruption was not bypassed. No account, subscription, purchase, message or trade was made.

## Fixed future scoring

After Kroger reports, verify the issuer's adjusted/core actual, fiscal period and each provider's target definition. Score every compatible captured expectation using absolute EPS error and the unchanged primary consensus denominator; retain incompatible sources as unscored with explicit reasons. Do not change the model, substitute a later benchmark or select the best provider/vintage after observing the result.

For arithmetic context only, our forecast and the $1.20 whisper have equal absolute error at an actual EPS of $1.2057926136. Above that value our higher forecast is closer; below it the whisper is closer. This is an error-distance identity, not a probability estimate, a trading threshold or proof of accounting compatibility. The analogous midpoints are $1.1907926136 against $1.17 and $1.1857926136 against $1.16. Future actuals have not been inferred from these cutoffs.

An independent audit parses the retained source contexts, matches all three numbers, reproduces exact Decimal differences/midpoints, checks the future-report chronology and locally anchored ledger bytes, and confirms that primary forecast/score files are unchanged. It does not independently re-fetch the publishers or certify source accounting semantics. The source capture is web-tool extracted text rather than raw HTML, and local hash anchoring is not trusted third-party timestamping.

Inputs and audit: `data/acquired/kr_secondary_benchmarks_20261127/`. Append-only observations: `output/paper_eps_forecasts/secondary_benchmark_ledger.jsonl` and its companion anchors. Protocol: [secondary benchmark capture](protocol-kr-secondary-benchmarks.md). Audit reproduction: `python3 src/audit_kr_secondary_benchmarks_20261127.py` (writes its first audit exclusively; preserve the existing audit rather than overwrite it).

This is progress toward a stronger prospective forecasting test. No new forecast accuracy or trading result exists. The existing one scored Smucker outcome and pending Kroger report do not satisfy the at-least20-report/four-quarter evidence milestone. The goal of a verified profitable edge, or general analyst-beating forecasting fallback, remains unmet.
