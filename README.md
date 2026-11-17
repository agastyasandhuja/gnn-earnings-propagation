# Earnings Propagation with Graph Neural Networks

This research prototype tests whether an issuer's earnings reaction helps forecast subsequent returns for its suppliers and customers. It compares a directed-edge regression and a one-hop graph neural network with baselines that omit graph information.

- The semiconductor study covers 15 issuers and includes a public-disclosure graph, a research report, and adapters for licensed inputs. Reproducing the original pilot requires its historical inputs and full graph. [Semiconductor research report](docs/research-report.md) · [2025 semiconductor graph](data/public_graph/graph_2025.svg)
- The four-ecosystem screen covers consumer staples, utilities, healthcare and pharma, and waste and environmental services. It uses SEC filing-date proxies and reports exploratory forecast errors and peer return estimates. [Ecosystem results](docs/ecosystem-results.md) · [Method and reproduction](docs/ecosystem-method.md)

## Quick start

Use Python 3.9 or newer. For Yahoo Finance acquisition, `zoneinfo` also needs an IANA time zone database. Run the tests and rebuild the semiconductor disclosure graph from the included evidence ledger from the repository root.

```sh
python3 -m unittest discover -s tests -v
python3 src/build_public_graph.py
```

The repository includes the analysis code, tests, source-linked evidence ledgers, graph snapshots, and research summaries. Keep vendor exports, downloaded market data, intermediate inputs, and generated analysis files in local ignored directories. The tests and graph build use the files in the repository.

## Run with WRDS exports

Place the CRSP daily returns, Compustat earnings dates, ticker identifier map, and NVIDIA Revere exports at `data/raw/crsp.csv`, `data/raw/fundq.csv`, `data/raw/id_map.csv`, and `data/raw/nvda_revere.csv` respectively. See the [data handoff](docs/data-handoff.md) and [data audit](docs/data-audit.md) for the required schemas.

```sh
python3 run.py --edges data/public_graph/supply_edges.csv
```

The runner normalizes the inputs and evaluates both horizons in `output/run`. The public evidence graph covers all 15 firms with incomplete historical pair coverage. This workflow uses reported earnings dates and is exploratory. Use `--edges /path/full_graph.csv` for the original normalized historical graph, or `--use-partial-nvda-graph` for the recovered NVIDIA-only graph. `--crsp`, `--fundq`, and `--output` select other paths. Choose a new or empty output directory. The runner reports missing files before creating outputs. Use the [timestamp-based workflow](#run) when verified release times and historical graph data are available.

## Input contracts

Supply UTF-8 CSVs from documented, licensed sources. Do not commit restricted data. Tickers must be historically mapped consistently across all inputs. The program rejects duplicate ticker/date price and event records.

* `prices.csv`: `date,ticker,adj_close`. ISO dates, positive split- and dividend-adjusted close. Include SPY as well as all firms, enough pre-event history, and trading sessions through 21 sessions after the final event. SPY dates define the trading calendar. A price missing on any session in a required window excludes that observation.
* `events.csv`: `ticker,date,time`. ISO announcement date and `BMO` or `AMC`, established from a reliable timestamp in US market local time. Unknown times are excluded in the default mode; an RDQ date alone does not establish timing. For a date-only RDQ export, set `time` to `RDQ` and use `--exploratory-dates`; this uses the first session on or after RDQ for all events and does not establish release timing. In the default verified-timing mode, nontrading-day announcements are excluded to avoid inventing timing. Check timestamps and duplicate/multiple releases independently.
* `edges.csv`: `supplier,customer,start_date,end_date,available_date`. Supplier → customer. ISO dates; empty `end_date` means open-ended. `available_date` is the first date the relationship was publicly observable, not merely a relationship effective date. Both start and availability must precede an event for an edge to be used. Missing or unverifiable disclosure dates cannot support this primary analysis. Edge observations must be a historically complete point-in-time dataset; absence is treated as no edge, not as missing coverage. Verify corporate identity and source survivorship. An edge's end date must likewise be known point in time; if that is unavailable, reconstruct historical snapshots without hindsight.
* `data/universe.csv`: the 15 study tickers. Verify historical ticker coverage, especially IPOs.

## Run

Given adjusted prices, events, and graph edges under the input contracts above, run the analysis directly.

```sh
python3 src/analysis.py --prices /path/prices.csv --events /path/events.csv --edges /path/edges.csv --universe data/universe.csv --output output
```

Outputs include counts and evaluation JSON, the usable pair panel and out-of-sample predictions for each horizon. Keep inputs and output snapshots, data source descriptions, retrieval dates, licensing, and checksums together when running. The absence of output rows or sufficient chronological training data is not a result.

## Design and limitations

Trading day 0 is the first session incorporating the announcement: same date for BMO and next session for AMC. Forecasts are made after the close of day 1. The announcer shock is log stock return minus log SPY return on days 0–1; target is peer log stock return minus log SPY return on days 2–6 or 2–21. Use `--return-convention simple` for cumulative stock return minus cumulative SPY return. The default explicit log convention is provisional; the recovered notes do not specify the exact return formula, and results cannot be claimed to reproduce the original until matched. Windows are close-to-close and require a price on every session.

All models use the same panel: peer pre-event 20-session excess return and prior 20-session SPY return (baseline); plus announcer shock; plus directed link indicators and their shock interactions. The regressions use a fixed ridge penalty without standardization. The GNN passes the announcer reaction to its neighbors through separate incoming and outgoing directional means, then uses a four-unit tanh readout; a matched MLP removes the graph messages. Its fixed seed, 80 epochs, and scaling are applied within each training fold. Supply and manufacturing share direction channels; competitor relations are not modeled. This is a small benchmark, not a tuned architecture. Expanding annual folds purge training labels ending on or after the first test decision. Test observations can overlap and are not independent. Output includes a descriptive paired calendar-quarter block bootstrap of MAE improvement, retaining same-quarter peer/event clustering; overlap across quarter boundaries and common shocks can remain, so intervals are not definitive. The graph relabel placebo applies one seeded node permutation consistently across the dated graph per run, for the directed ridge model; it is not a GNN placebo. Paired calendar-quarter intervals compare the GNN with the no-message MLP and directed ridge. Leave-one-announcer-out retrains the announcer and directed ridge models in each chronological fold excluding that announcer and evaluates its events; the neural models are not refit for that diagnostic. Randomization and bootstrap are diagnostic, not proof of causal spillovers. A separately sourced sector/factor control, stronger overlapping-window inference, point-in-time coverage validation, and original-result reconciliation are outstanding. Do not present the prototype as the requested completed study.

## Recovered raw data and normalization

The recovered Revere export is NVDA-centered, so the normalized edges are a partial graph, not a complete 15-company network. Run:

```sh
python3 src/normalize_raw.py --revere data/raw/nvda_revere.csv --id-map data/raw/id_map.csv --universe data/universe.csv
```

The normalizer preserves raw entity names and vendor tickers; it maps vendor `2330` to `TSM` only with the exact TSMC name, supported by the [company's SEC-filed announcement](https://www.sec.gov/Archives/edgar/vprr/0204/02047320.pdf). It also maps a blank ticker with exact historical name `Marvell Technology Group Ltd.` to MRVL within the recovered name interval. Other aliases need verification. Opposite-direction claims remain separate. Revere start/end dates do not establish public disclosure, so normalized availability dates are blank and cannot be used by default. The program will only accept those dates under `--exploratory-dates`; label every resulting analysis as exploratory and incomplete.

An optional `--crsp /path/crsp.csv` on the normalizer accepts `date,permno,ret` with decimal CRSP total returns, yielding `prices_from_crsp.csv` as a cumulative total-return index for the event code. It uses the recovered stable PERMNO-to-ticker map rather than treating the map's stale name-period end dates as delisting dates. Verify identities and historical coverage. Missing returns are omitted and cause exclusion when SPY's calendar has the session. Firm observations without a matching SPY return are rejected; sessions absent for every ticker can still be hidden, so validate the SPY sessions against an independent exchange calendar before analysis. Negative 100% terminal returns are rejected and require separate handling. This conversion does not apply CRSP delisting returns automatically.

The exploratory `--exploratory-dates` mode aligns day zero to the first session on or after RDQ, including AMC dates, and substitutes relationship start for unavailable disclosure date. It can include hindsight and misalign earnings; it is not a point-in-time test. The `--return-convention simple` option is a sensitivity, not confirmed exact reproduction of the original formula. Yearly folds use decision years.

An optional `--fundq /path/fundq.csv` accepts `gvkey,rdq`, maps reviewed GVKEYs to ticker, and emits `events_from_fundq.csv` with `time=RDQ`. Duplicate ticker-date events are counted and collapsed; verify whether duplicate source rows represent the same announcement. An RDQ-only export runs only in explicitly exploratory mode until actual release timestamps are supplied.

The event-study output reports a separate event/pair eligibility count: it does not require the lagged peer history used for the predictive comparison. It contrasts connected and unconnected peer average outcomes within each eligible event and examines the shock slope, with graph relabeling and block resampling as described in the output. This is an exploratory reconstruction, not confirmation of the historical 570-event result; the network is currently partial and data are missing.

For example, once the missing CRSP and Compustat exports are available, the explicitly exploratory path is:

```sh
python3 src/normalize_raw.py --revere data/raw/nvda_revere.csv --id-map data/raw/id_map.csv --universe data/universe.csv --crsp /path/crsp.csv --fundq /path/fundq.csv
python3 src/analysis.py --prices data/normalized/prices_from_crsp.csv --events data/normalized/events_from_fundq.csv --edges data/normalized/revere_edges.csv --universe data/universe.csv --exploratory-dates --return-convention simple --output output/exploratory
```

The normalizer requires CRSP `date,permno,ret` and Compustat `gvkey,rdq`; ISO dates and decimal daily returns are expected. The analysis writes a directed `graph_snapshots_2_*.csv` for each eligible event date and a companion count file including zero-edge dates. Snapshots reflect the partial NVDA-centered graph, and the cutoff is conservatively the announcement date. In the primary path with verified timestamps, provide event times and dated, publicly available graph records instead of using `--exploratory-dates`. Missing input paths raise file-not-found errors; no generated fallback data are used.

## Public evidence graph

`python3 src/build_public_graph.py` builds a separate, source-backed graph from `data/curated/relationship_evidence.csv`. It writes all 15 nodes, sourced claims, annual year-end snapshots, a supply/manufacturing edge file compatible with `--edges`, and an SVG with disclosure details on hover. Arrows represent the economic supplier or fabricator to customer direction; a propagation hypothesis in the reverse direction must be stated and modeled separately. Competitor claims remain a distinct relation type and do not become supply edges. Evidence is sparse, not an exhaustive historical coverage dataset; isolates mean no sourced claim in this collection, not proof of no relationship. Blank end dates represent an open-ended modeling assumption, not verified persistence. An observed disclosure establishes the relationship no later than that disclosure; prior or continuous existence is not inferred by the data alone.

The evidence file requires `source,target,relationship,start_date,end_date,publication_date,available_date,source_url,evidence,confidence,history_coverage`. `available_date` is the conservative earliest date on which evidence could be used. Only edges already started and publicly available at a snapshot enter it. The event analysis recomputes snapshots at each announcement date. Graph estimates based on incomplete coverage must be interpreted as exploratory.
