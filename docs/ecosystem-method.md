# Four-ecosystem exploratory screen

This screen uses public-data proxies, not the original Compustat RDQ dataset or verified timestamps. The event input is the SEC filing date of the first Item 2.02 8-K that falls after a fiscal period end and no later than the associated 10-Q/10-K filing. Period matching is retrospective and classifies the candidate event; it does not supply a model feature. A matching 8-K need not be the quarterly earnings release, the release may precede the filing, and filing-time/after-close timing is not known. Foreign issuers reporting on 6-K and delisted or renamed tickers can be missing. Selected individual dates were spot-checked; the candidate population was not validated. Do not treat these dates as verified RDQs or a point-in-time earnings calendar.

Daily prices are Yahoo Finance historical adjusted closes filtered to January 2017 through January 2026. Returns and SPY-relative outcomes use cumulative simple returns. Acquisition scripts write a local `status.json` for each download batch. Reliance on surviving tickers and sparse disclosures introduces survivorship and coverage bias.

The own-earnings analysis uses a date-aligned day 0–1 issuer outcome. Information at the preceding close comprises up to four completed past issuer reactions, pre-event 20-day issuer and market momentum, completed prior peers' reaction surprises within 30 trading sessions, and dated incoming/outgoing disclosed supply-chain links. Models use identical eligible rows and expanding annual splits purged so training targets end by the first test decision. The market/industry control model and incremental graph model are compared by MAE and paired calendar-quarter bootstrap intervals, including a subset with an observed linked source. Foreign and acquired firms can lack source announcements. [Coverage by ticker](ecosystem-coverage.json)

The peer-window analysis uses the announcer's date-aligned day 0–1 SPY-relative reaction, then peers' day 2–6 or 2–21 returns. The baseline includes market momentum, peer momentum and a trailing equal-weight cohort control excluding the announcing and target firms. The incremental models add announcer reaction and graph information on the same rows. Date-only alignment can include pre-release movement or shift the information cutoff for after-close releases, invalidating a trading interpretation. Pairs with missing required trading sessions or histories are excluded and counted. Results are exploratory and should not be interpreted as a clean forecast without release timestamps, contemporaneous graph coverage, multiple-testing controls and a prospective evaluation.

The public evidence ledgers include competitor, partnership and joint-operation context, but only directional supply/manufacturing claims enter the numerical graph. Sparse graph endpoints, open-ended relationship assumptions and 20 random relabelings (coarse plus-one resolution) limit inference. Calendar-quarter blocks do not eliminate all overlap dependence. Comparison across ecosystems is descriptive: changing composition, availability and event timestamps can dominate any apparent difference.

## Run the screen

From the repository root, put locally acquired `prices.csv` and `events.csv` in the batch directories below. The fetch scripts can populate these directories from the included universes. Replace the sample SEC user agent with your own contact information.

```sh
fetch_batch() {
  suffix=$1
  shift
  python3 src/fetch_yahoo_prices.py --universes "$@" --output "data/acquired/yahoo_$suffix"
  python3 src/fetch_sec_events.py --universes "$@" \
    --user-agent "Researcher contact@example.com" --output "data/acquired/sec_$suffix"
}

fetch_batch staples_waste data/ecosystems/staples/universe.csv data/ecosystems/waste/universe.csv
fetch_batch health_util data/ecosystems/healthcare/universe.csv data/ecosystems/utilities/universe.csv

python3 src/prepare_ecosystems.py --output data/ecosystem_inputs
python3 compare_ecosystems.py --data-root data/ecosystem_inputs \
  --output output/ecosystems --placebo-repeats 20
```

Use new or empty directories and review the download status files before running the comparison. The sources can revise their historical data, so coverage and estimates may differ across retrievals. Graph images and sourced relationship claims are in `data/ecosystems/<ecosystem>/graph/`.
