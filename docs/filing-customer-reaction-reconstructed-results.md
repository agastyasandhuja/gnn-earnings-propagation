# Reconstructed filing-reaction strategy: negative after costs

The fixed 2019–2025 customer-reaction strategy fails its numerical profitability screen under all four prespecified reconstruction scenarios. The independently replayed primary reconstruction loses money and trails every control. This is evidence against this particular five-session strategy, not a proof that all earnings or company-network hypotheses fail. No profitable edge is established.

The original strict accounts remain unchanged and incomplete. The new accounts use the separately frozen [research reconstruction protocol](protocol-filing-reaction-reconstructed-research-accounts.md): separate successor shares, non-election cash, locked receivables, explicitly assumed release delays, continuous fractional shares and unknown internal daily marks. These assumptions are not observed broker settlement or executable fills. The history was already consumed; it is not a fresh holdout.

## Primary reconstruction: five-session payment delay

All books start with $100,000. Net figures include the original 25bp cost on actual one-way orders, modeled cash interest and the original five independent sleeves.

| Book | Annualized return | Ending modeled wealth |
| --- | ---: | ---: |
| Customer-reaction strategy | -1.90% | $87,409.51 |
| Matched equal-weight control | +0.53% | $103,776.02 |
| Own-price control | -1.61% | $89,268.31 |
| Market proxy | +15.49% | $274,070.51 |
| Cash proxy | +2.62% | $119,834.85 |

The customer book has 84 known monthly returns, 1,187 filled stocks, 28 populated quarters and mean gross equity exposure of 26.70%. It incurs $40,976.96 in cumulative actual-order fees. Exposure passes the original breadth gate, but the mean monthly customer-minus-control difference is negative for all four controls, and every corresponding one-sided lower confidence limit is negative. No comparison passes. The market book carries much greater equity exposure; the matched equal-weight control and cash comparison also fail, so the negative conclusion does not depend on treating market exposure as matched.

## Fixed sensitivities

| Cash release assumption | Customer annualized return | Equal-weight annualized return | Screen |
| --- | ---: | ---: | --- |
| 0 sessions, release after orders | -1.918% | +0.526% | Fail |
| 5 sessions, release after orders | -1.904% | +0.531% | Fail |
| 10 sessions, release after orders | -1.910% | +0.530% | Fail |
| 5 sessions, omit Dell special dividend | -1.904% | +0.531% | Fail |

The Dell sensitivity affects the earlier validation period, so its recent-period result is identical by construction. The three cash-delay assumptions give customer ending wealth of approximately $87,325–$87,410; settlement timing does not rescue the tested strategy.

## Limits and verification

The customer book retains 20.807781 unlisted Chinook CVRs, separately counted with unknown valuation. Its reported wealth excludes those rights; this is not a fully liquidated total-property account. The contractual maximum is $4 per right, approximately $83.23 nominal for this holding, not an observed price or cash receipt. Equal/own-price books each have one unknown internal daily mark that is later recovered with an endpoint-verified P1 spanning return; monthly endpoints are known, but a complete daily drawdown or full-day exposure statistic for those books is unavailable. Their serialized primary summary uses a zero exposure-gate sentinel together with `exposure_gate_verified=false`; it is not a measured zero-exposure estimate. The customer book has every daily mark, so its reported26.70% exposure and breadth test are unaffected.

The primary numerical results cover all 84 months. Some earlier development/validation controls remain stopped at unavailable scheduled closing executions (Kronos/Pacira); no later exit or bid/ask substitute was used. Results for every scenario and phase, including those failures, are retained.

All positive target rows were checked against the 94 legal merger dates: 123 plans cross a legal date and 49 have a legal-day entry or expiry. All 64 replacement-stock keys required by those crossing plans are covered by the already audited 132-key supplemental selection; no additional quotes or outcome-based exclusions were needed.

Independent replay covers 36 equity books across four scenarios, 3,443,656 trace events, 548 conversions and 8,415,080 monetary checks using 50-digit Decimal arithmetic and a signed linear fee solver. Maximum money difference is $0.0000000034. It independently matches 420,867 distinct emitted return keys to compact source fields, with zero mismatches. This checks the accounting arithmetic and emitted returns under the stated model, not broker delivery, legal intraday timing or CVR liquidity. All 284 project tests pass.

Authoritative outputs: `output/filing_customer_reaction_v1/reconstructed_research_accounts_v1/research_results.json`, scenario account/trace files and companion `independent_money_replay.json`. The result JSON preserves the audit-not-yet-run creation state; the companion audit is authoritative for the completed independent replay.

## Next research decision

Do not tune the sign, holding period, sector selection or costs against these failed recent results and present the winner as new evidence. A separately labeled zero-cost diagnostic can distinguish transaction friction from an inferior signal; it cannot establish a tradable edge. Any successor trading hypothesis needs a frozen economic rationale and an untouched later-period test. Earnings forecasting remains a fallback only if it improves on its stated baseline out of sample; that superiority has not been demonstrated. The profitable-edge goal remains unmet.
