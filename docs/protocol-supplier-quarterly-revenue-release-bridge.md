# Original quarterly release revenue bridge

Recover all 34 remaining reports from the fixed corrected 132-report cohort. This is source extraction before model fitting or revenue loss scoring. Some original release figures have been inspected while defining the format rules; no new accuracy or trading result is asserted.

Use the original dated issuer earnings release already linked by the report metadata. Thirty-two have local cached text; acquire the two missing CPB issuer HTML pages separately. Keep source identity, publication date, hashes and any failed extraction. A current issuer webpage is dated source evidence, not an immutable historical-capture certificate.

Read the consolidated quarterly income/earnings statement, in USD millions, and its first current-period net-sales amount. Require a quarterly marker before that row: Three Months, Quarter Ended or, for CAG, FOURTH QUARTER with a 13/14-week header. Reject annual/YTD-only blocks. If quarterly and annual columns share a statement, verify the quarterly columns appear first. Do not use organic sales, segment sales, rounded prose summaries, annual totals or annual-minus-nine-month arithmetic.

Recover the current issuer quarter-end from the statement header, including PG's split month/day/year heading. It must agree with an explicit existing fiscal bridge when one exists; otherwise it must fall in the intended vendor fiscal month. Multiple candidate statements or cached copies must agree on both the quarter end and net sales. Conflicts remain unresolved rather than being selected by forecast performance.

Record a short source context showing the consolidated heading, quarterly columns and net-sales row. Validate units and decimal scaling exactly: USD millions multiplied by 1,000,000. These are reported consolidated net-sales targets; matching analyst revenue accounting scope remains a separate gate. Label availability for a newly recovered quarterly release is no earlier than its verified report date, with current-retrieval/vintage limitations explicit.

Preserve the earlier original-XBRL source matches and all benchmark records. The extraction may produce a full source-label panel; it must not automatically approve analyst comparisons or claim a working forecasting/trading strategy. Implement with fixed project paths, bounded JSON/HTML, static parsing, SHA-256 hashes and no credentials, executable deserialization or browser-script execution.
