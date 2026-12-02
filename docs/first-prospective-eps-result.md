# First prospective EPS outcome: Smucker

The first frozen paper forecast was closer than its unchanged archived-consensus benchmark. This is **one observation**, not a validated forecasting or trading edge.

| Fixed comparison | EPS | Absolute error |
| --- | ---: | ---: |
| November 15 archived consensus, frozen November 19 | $2.500 | $0.700 |
| Forecast issued November 19 at 22:03:38 UTC | $2.622975455 | $0.577024545 |
| Issuer adjusted diluted actual, released November 24 | $3.200 | — |

The forecast reduced absolute error by $0.122975455, or **17.57%**, versus that particular benchmark. Relative errors using the frozen $2.50 denominator are 23.08% and 28.00%. Both estimates substantially underpredicted the actual.

The [issuer release](https://investors.jmsmucker.com/news/news-details/2026/The-J-M--Smucker-Co--Announces-Fiscal-Year-2027-Second-Quarter-Results-and-Updates-Full-Year-Fiscal-2027-Outlook/default.aspx) identifies the quarter ended October 31, 2026, adjusted diluted EPS of $3.20 and GAAP diluted EPS of $2.32. Adjusted EPS includes a $0.22 tariff-refund benefit. The executive summary, consolidated results and adjusted-income reconciliation agree. We retain the announced adjusted figure, consistent with the historical basis; no post-outcome removal of the benefit or substitution of GAAP EPS was made.

The issuer's [PRNewswire distribution](https://www.prnewswire.com/news-releases/the-jm-smucker-co-announces-fiscal-year-2027-second-quarter-results-and-updates-full-year-fiscal-2027-outlook-302949379.html) displays November 24, 2026, 07:00 ET. This establishes a documented publication after the November 19 forecast, without claiming to establish the earliest dissemination across all channels. The scheduled release date was unchanged and the frozen snapshot remained within the protocol's 14-day limit.

The $2.50 benchmark is an archived weekly provider snapshot, **not the latest universal Street consensus**. Other providers displayed approximately $2.56–$2.57 when issuance was reviewed. We preserve the original benchmark rather than replace it after observing the outcome. This observation does not establish superiority over a timestamp-matched independent analyst feed.

## Evidence and reproduction

- Verified actual and source review: `data/ecosystems/staples/bias_confirmation/prospective_20261124/`.
- Unchanged forecast: `output/paper_eps_forecasts/forecast_ledger.jsonl`.
- Append-only outcome: `output/paper_eps_forecasts/score_ledger.jsonl`.
- Independent arithmetic and original-ledger anchor check: `output/paper_eps_forecasts/first_outcome_audit.json`.
- Cached primary issuer web response: `data/acquired/wrds_options_20261124/issuer_release_web.json`.

```sh
python3 src/paper_eps_forecasts.py report \
  --ledger output/paper_eps_forecasts/forecast_ledger.jsonl \
  --scores output/paper_eps_forecasts/score_ledger.jsonl
```

The scoring command verified the ledger and frozen forecast mathematics, appended one in-protocol outcome and anchored the outcome ledger. A separate arithmetic check reproduced both errors and verified every original forecast-ledger anchor. Five existing paper-forecast tests pass. The forecast ledger SHA256 remains `92f1faf207154a5b752aa440b0ba326ec9143acac3e5d124481535f70e0f7919`.

Continue the fixed cohort and retain unfavorable outcomes. The previously specified evidence milestone is at least 20 issuer-verifiable prospective reports across at least four calendar quarters. One result cannot satisfy that milestone, and no stock-return trade or profit was inferred from this EPS comparison.
