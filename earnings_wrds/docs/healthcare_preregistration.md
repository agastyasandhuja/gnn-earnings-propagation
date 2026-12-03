# Healthcare replication: pre-registration (written 2026-11-16, before any healthcare data was pulled)

## Question
Does the earnings-propagation effect tested on semiconductors show up in healthcare, where the universe
includes smaller, less-followed suppliers and different link types (CROs, CDMOs, distributors, insurers)?

## Universe (44 firms, 4 groups), fixed before pulling
- pharma (12): PFE, MRK, JNJ, LLY, ABBV, BMY, AMGN, GILD, REGN, VRTX, BIIB, MRNA
- devices (9): MDT, ABT, SYK, BSX, BDX, ISRG, EW, ZBH, BAX
- services (11): UNH, CVS, CI, ELV, HUM, MCK, CAH, ABC (Cencora), HCA, LH, DGX
- suppliers (12): TMO, DHR, A, IQV, CRL, WST, MEDP, ICLR, CTLT, STE, OMI, HSIC

Firms may be dropped only for data problems (no PERMNO/GVKEY, no returns), flagged by the pipeline's checks,
and every drop is reported. Revere name matches are reviewed and wrong ones excluded before any test is run.

## Same methods as semis (no new tuning)
Surprise = reporter's 2-day abnormal return vs SPY (days 0-1). Supply links from FactSet Revere, point in time.
2018 onward. Event-level (each announcement counted once). 500-graph placebos.

## Primary test (decides the answer)
`step7_same_group.py`, row "all links": linked minus same-group-unlinked abnormal return, days 2-21,
regressed on the reporter's EAR, with the within-group placebo.
**Success = t > 2 and the real graph beats at least 95% of random graphs.**

## Secondary (reported whatever they show, not used to claim success)
- `step4_event_level.py` and `step5_robustness.py`: plain linked minus unlinked, subperiods, direction, plain placebo
- `step7_same_group.py`: firm is supplier / customer of the reporter
- `step10_baseline.py`: walk-forward model with/without link terms; follow-the-reaction backtest
- `step19_short_lag.py`: day-1 and day-2 lagged propagation

No other windows, groups, filters or subsamples will be tried on healthcare.

## Results (run 2026-11-16, after the pre-registration above)
Data: 44 of 44 firms mapped; MRNA/MEDP start late (IPOs), CTLT stops Dec 2024 (acquired), OMI has no links
inside the universe. Revere names excluded after review: BioGend Therapeutics (wrong company), Pfizer India,
Abbott Pakistan, McKesson Europe (separately listed subsidiaries). 1,741 announcements; 200 supply links.

**Primary: NOT MET.** All links, linked minus same-group unlinked, days 2-21: slope 0.020, t 0.60,
beats 75.0% of random graphs (bar: t > 2 and >= 95%).

Secondary:
- Plain linked minus unlinked, days 2-21: 0.013 (t 0.43), beats 69.0%; before 2022 -0.018 (t -0.34),
  2022+ 0.032 (t 0.85); firm is supplier 0.011 (t 0.22), customer 0.015 (t 0.43).
- No sector reversal in healthcare (unlinked days 2-6 slope -0.000, t -0.02).
- Walk-forward model: out-of-sample R2 -0.44% with links, -0.39% without. Backtest following the reaction:
  linked Sharpe -0.32, unlinked -0.77.
- Short lag, linked minus unlinked: day 1 0.018 (t 1.83), day 2 0.016 (t 1.81). Positive but below t = 2,
  and a secondary test, so not a finding.
Full output: data_healthcare/prereg_results.txt
