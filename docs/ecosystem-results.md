# Earnings spillovers across four lower-volatility ecosystems

The own-earnings model had higher held-out error with supplier and customer links in all four ecosystems. Linked peers averaged a larger one-week response in each ecosystem, with all intervals crossing zero. The one-month differences were near zero or negative. The peer-window GNN changes in forecast error were small and within estimated sampling uncertainty.

## Predicting the target company’s own earnings reaction

The table reports mean absolute error in percentage points for 2019–2025 held-out events, with the number having a recent linked source in parentheses. Industry adds the average unexpected peer reaction to the own-history and market baseline. Graph adds the recent supplier and customer surprises. Volatility is the median firm’s annualized standard deviation of daily log returns over 2018–2025 for firms with at least 252 price observations. The semiconductor comparison was 44%.

| Ecosystem | Firms with earnings data / listed | Volatility | Held-out events (linked) | Own history | Industry | Graph |
|---|---:|---:|---:|---:|---:|---:|
| Consumer staples | 18/18 | 23% | 502 (235) | 4.117 | 4.140 | 4.298 |
| Utilities | 17/17 | 24% | 456 (72) | 2.673 | 2.714 | 2.761 |
| Healthcare and pharma | 16/20 | 26% | 437 (168) | 4.185 | 4.215 | 4.537 |
| Waste and environmental services | 10/18 | 33% | 264 (57) | 4.580 | 4.777 | 4.821 |

## Peer returns after a company reports

Spread is the estimated linked-minus-unlinked peer return, in percentage points, for a +10 percentage-point source reaction. Brackets show 95% moving calendar-block intervals. GNN gain is the reduction in held-out mean absolute error relative to the matched neural model without graph messages, in percentage points. Positive values indicate improvement.

| Ecosystem | One-week spread | One-week GNN gain | One-month spread | One-month GNN gain |
|---|---:|---:|---:|---:|
| Consumer staples | +0.29 [-0.15, +0.78] | -0.0010 | +0.00 [-0.75, +0.75] | -0.0029 |
| Utilities | +0.63 [-0.96, +1.91] | -0.0003 | -0.15 [-2.45, +1.85] | +0.0015 |
| Healthcare and pharma | +0.49 [-0.03, +0.99] | -0.0001 | -0.47 [-1.39, +0.33] | +0.0002 |
| Waste and environmental services | +0.51 [-0.22, +1.25] | +0.0009 | -0.06 [-1.33, +1.08] | +0.0017 |

SEC Item 2.02 filing dates are proxies for release dates. They can differ from the time the news reached the market. The graph includes only public relationships we could document and carries forward some links without a verified end date. The tests use directed supply and manufacturing links. Partnerships, competition and joint operations appear as context. Missing earnings dates disproportionately reduce coverage for waste and foreign healthcare names. The comparisons are exploratory. [Method and reproduction](ecosystem-method.md) · [Coverage by ticker](ecosystem-coverage.json)

## Companies and graphs

### Consumer staples

BALL (Ball Corporation), CAG (Conagra Brands), CCK (Crown Holdings), CL (Colgate-Palmolive), CPB (The Campbell's Company), COST (Costco Wholesale), GIS (General Mills), HSY (The Hershey Company), KDP (Keurig Dr Pepper), KHC (The Kraft Heinz Company), KMB (Kimberly-Clark), KO (The Coca-Cola Company), KR (The Kroger Co.), MDLZ (Mondelez International), PEP (PepsiCo), PG (Procter & Gamble), TGT (Target Corporation), WMT (Walmart).

27 distinct dated relationships across the study history, including 22 directed supply or manufacturing relationships.
[Company list](../data/ecosystems/staples/universe.csv) · [Graph](../data/ecosystems/staples/graph/graph_2025.svg) · [Source ledger](../data/ecosystems/staples/relationship_evidence.csv)

### Utilities

AEP (American Electric Power), AES (AES Corporation), CEG (Constellation Energy), CMS (CMS Energy), D (Dominion Energy), DTE (DTE Energy), DUK (Duke Energy), ED (Consolidated Edison), EIX (Edison International), ETR (Entergy), EXC (Exelon), FE (FirstEnergy), NEE (NextEra Energy), PEG (Public Service Enterprise Group), PPL (PPL Corporation), SO (Southern Company), XEL (Xcel Energy).

18 distinct dated relationships across the study history, including 5 directed supply or manufacturing relationships.
[Company list](../data/ecosystems/utilities/universe.csv) · [Graph](../data/ecosystems/utilities/graph/graph_2025.svg) · [Source ledger](../data/ecosystems/utilities/relationship_evidence.csv)

### Healthcare and pharma

ABBV (AbbVie), AMGN (Amgen), AZN (AstraZeneca), BMY (Bristol Myers Squibb), CAH (Cardinal Health), COR (Cencora), CVS (CVS Health), GILD (Gilead Sciences), GSK (GSK), INCY (Incyte), JNJ (Johnson & Johnson), LLY (Eli Lilly), MCK (McKesson), MRK (Merck & Co.), NVS (Novartis), PFE (Pfizer), REGN (Regeneron Pharmaceuticals), SNY (Sanofi), VRTX (Vertex Pharmaceuticals), VTRS (Viatris).

44 distinct dated relationships across the study history, including 30 directed supply or manufacturing relationships.
[Company list](../data/ecosystems/healthcare/universe.csv) · [Graph](../data/ecosystems/healthcare/graph/graph_2025.svg) · [Source ledger](../data/ecosystems/healthcare/relationship_evidence.csv)

### Waste and environmental services

BP (BP), CLH (Clean Harbors), CLNE (Clean Energy Fuels), CWST (Casella Waste Systems), CVX (Chevron), DAR (Darling Ingredients), ECOL (US Ecology), GFL (GFL Environmental), MEG (Montrose Environmental Group), NVRI (Enviri Corporation), OPAL (OPAL Fuels), RSG (Republic Services), SHEL (Shell), SRCL (Stericycle), TTE (TotalEnergies), VLO (Valero Energy), WCN (Waste Connections), WM (Waste Management).

27 distinct dated relationships across the study history, including 7 directed supply or manufacturing relationships.
[Company list](../data/ecosystems/waste/universe.csv) · [Graph](../data/ecosystems/waste/graph/graph_2025.svg) · [Source ledger](../data/ecosystems/waste/relationship_evidence.csv)
