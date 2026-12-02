# Paper EPS forecast procedure

This is a usable **paper earnings-forecasting rule**, not a demonstrated investment strategy. In a retrospective cross-company test, the rule improved normalized EPS forecast error for the captured archived consensus feed. It has not yet been demonstrated prospectively or across multiple point-in-time consensus providers. The [research results](deeper-strategy-results.md) explain the small sample, four-quarter uncertainty and source-definition limitations.

The later [broad archive-internal diagnostic](broad-archive-calibration-results.md) fails: company correction error is 33.49% versus consensus 33.38% and a common adjustment 32.07% on 591 reports across 84 companies. That provisional test has a different earlier horizon and unverified provider EPS target, so it does not overwrite the original staples figures. It weakens the case for scaling the correction generally. Keep this procedure scoped to its fixed paper cohort and verify independent consensus/provider definitions before making a broad analyst-beating claim.

The [full original-cohort source audit](staples-independent-consensus-results.md) retains a positive retrospective external-display comparison, with unverified pre-release versions. It also identifies and corrects Colgate's Q1 2026 release date from April 30 to May 1. For new runs use the corrected history copy documented below; preserve original issued forecasts and their input hashes. Re-running the original study with that correction leaves its forecast values and scores unchanged.

Use the fixed 12-company cohort in [the frozen protocol](protocol-bias-confirmation.md). For each issuer and upcoming fiscal quarter, obtain a public analyst consensus snapshot and an official future-release schedule. The snapshot must be committed before issuance and be no more than 14 calendar days old on the scheduled release date. From the company's past comparable, issuer-verified reports already public **before that snapshot commit**, calculate each report's `(actual EPS − then-available consensus) / abs(consensus)`. With at least four past reports, take the median of the latest eight and forecast `current consensus + abs(current consensus) × median`. Near-zero consensus, unverified history, missing sources and stale snapshots are excluded. This is a forecast of issuer-reported adjusted/core EPS, not a stock-return forecast.

## Frozen prospective forecast

On **November 19, 2026 at 22:03:38 UTC**, the local ledger froze a forecast of **$2.623 adjusted EPS** for J. M. Smucker (SJM), fiscal quarter ending October 2026. The captured **November 15 archived provider snapshot was $2.50**, and the trailing-eight correction was +4.919%. The issuer scheduled the release for November 24. This was recorded after Walmart's November 19 release and is not a prediction issued before it.

The $2.50 figure is the specific captured weekly snapshot, not necessarily the latest or universal Wall Street consensus. Other current provider displays were approximately $2.56–$2.57 when checked. The most recent historical SJM actual included an unusual disclosed tariff refund; the fixed median was not modified in response. On November 24, the issuer reported adjusted diluted EPS of $3.20, including a $0.22 tariff-refund benefit. The unchanged forecast's absolute error was $0.577 versus $0.700 for its archived benchmark: a 17.57% reduction on one prospective report. The actual basis and original forecast anchors were verified before scoring. [First prospective outcome](first-prospective-eps-result.md). KR and COST were on the watchlist but their captured snapshots would be older than 14 days at the scheduled releases; refresh the public archive instead of using those stale values.

## Operate locally

From the project root, freeze eligible candidates using newly acquired public snapshot and official schedule files with the same column schemas as the [current forecast snapshot](../data/ecosystems/staples/bias_confirmation/prospective_20261119/current_forecasts.csv) and [schedule](../data/ecosystems/staples/bias_confirmation/prospective_20261119/upcoming_schedule.csv). Historical inputs use the verified [date-corrected pre-release history](../data/ecosystems/staples/bias_confirmation/independent_consensus_audit_20261119/fresh_history_date_corrected.csv):

```sh
python3 src/paper_eps_forecasts.py freeze \
  --forecasts data/ecosystems/staples/bias_confirmation/prospective_20261119/current_forecasts.csv \
  --schedule data/ecosystems/staples/bias_confirmation/prospective_20261119/upcoming_schedule.csv \
  --history data/ecosystems/staples/bias_confirmation/independent_consensus_audit_20261119/fresh_history_date_corrected.csv \
  --ledger output/paper_eps_forecasts/forecast_ledger.jsonl
```

The CLI uses the actual current time, checks the frozen model hash, refuses backdated/future inputs and records source hashes, vintage, issuance time and prior periods. It appends at most one primary forecast per ticker and fiscal period; rerunning the same input is idempotent, and a different snapshot cannot silently replace that forecast. The first record was issued before the local ledger attestation was added: its hash was recorded at 22:05:35 UTC, after its 22:03:38 issuance. Attestations detect changes to the anchored local ledger, but a local hash is not a trusted third-party timestamp. Preserve the ledger and attestations independently if stronger provenance is needed.

After a report is public, prepare an issuer-verified actuals CSV with `ticker,period_end,reported_date,actual_eps,release_date_verified,eps_basis_verified,source_url`, plus an offset-aware `release_at` if scoring on release day. If the time is unavailable, the tool waits until a later calendar day to establish ordering. Then run:

```sh
python3 src/paper_eps_forecasts.py score \
  --ledger output/paper_eps_forecasts/forecast_ledger.jsonl \
  --actuals /path/issuer_verified_actuals.csv \
  --scores output/paper_eps_forecasts/score_ledger.jsonl
python3 src/paper_eps_forecasts.py report \
  --ledger output/paper_eps_forecasts/forecast_ledger.jsonl \
  --scores output/paper_eps_forecasts/score_ledger.jsonl
```

Scoring is append-only and idempotent. A changed release date is recorded; if the snapshot is then older than 14 days, the result remains visible but is tagged out of protocol and excluded from the summary. A single future result cannot validate the rule. Do not treat an alternative data provider's estimate or an unverified adjusted EPS number as the matched frozen baseline.

## Trading status

The frozen 2026 price experiments did **not** establish a working trading strategy. At 10 bps per side, the primary price-reaction portfolio earned +0.014% of initial capital versus +2.319% for the identical-event long-stock/short-SPY benchmark. The separately prespecified post-earnings drift portfolio lost 0.471%; it outperformed two losing comparators on that small sample, but its paired intervals include zero. Positions, costs and correction chronology are in [the trading report](earnings-trading-results.md) and [daily/trade outputs](../output/earnings_strategy_2026_final/). No broker, live order, monitoring automation or prospective return track has been created.
