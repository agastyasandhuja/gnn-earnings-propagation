"""Test whether earlier peer earnings surprises predict an issuer's own reaction."""
import argparse
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import fmean

import analysis
from forecast_metrics import summarize_forecasts

OWN = ('own_expectation', 'own_momentum', 'market_momentum')
INDUSTRY = OWN + ('industry_surprise', 'industry_count')
GRAPH = INDUSTRY + ('supplier_surprise', 'supplier_count', 'customer_surprise', 'customer_count')
MODELS = {'own': OWN, 'industry': INDUSTRY, 'graph': GRAPH}


def mean_or_zero(values):
    return fmean(values) if values else 0.0


def build_panel(prices, dates, events, edges, universe, lookback=30):
    reactions = []
    for event in events:
        ticker = event['ticker']
        release = analysis.day(event['date'])
        if ticker not in universe:
            continue
        session = analysis.event_session(release, 'BMO', dates)
        if session is None:
            continue
        reaction = analysis.excess(prices, dates, ticker, session, session + 1)
        if reaction is not None:
            reactions.append((session, ticker, release, reaction))

    intervals = analysis.validated_edge_intervals(edges, exploratory_dates=False)
    prior = []
    panel = []
    for session, ticker, release, reaction in sorted(reactions):
        # Require the previous announcement's full window to end before the
        # target session. Even same-day source closes are unavailable.
        known = [event for event in prior if event['session'] + 1 < session]
        own = [event['y'] for event in known if event['ticker'] == ticker][-4:]
        expectation = mean_or_zero(own)
        event = dict(session=session, ticker=ticker, y=reaction,
                     surprise=reaction - expectation)
        prior.append(event)
        if not 2018 <= release.year <= 2025 or not own or session < 21:
            continue
        momentum = analysis.excess(prices, dates, ticker, session - 20, session - 1)
        if momentum is None:
            continue
        market = prices[(dates[session - 1], 'SPY')] / prices[(dates[session - 21], 'SPY')] - 1
        # Include at most one source event per firm and use the same source
        # window for all models. Date-only disclosures are already lagged.
        recent = {e['ticker']: e for e in known
                  if e['ticker'] != ticker and session - (e['session'] + 1) <= lookback}
        cutoff = dates[session - 1]
        active = {(supplier, customer) for supplier, customer, start, end in intervals
                  if start <= cutoff <= end}
        suppliers = [e['surprise'] for firm, e in recent.items() if (firm, ticker) in active]
        customers = [e['surprise'] for firm, e in recent.items() if (ticker, firm) in active]
        panel.append(dict(
            event_id=f'{ticker}:{release}', ticker=ticker, release=release.isoformat(),
            decision=cutoff.isoformat(), outcome_end=dates[session + 1].isoformat(),
            y=reaction, own_expectation=expectation, own_momentum=momentum,
            market_momentum=market, industry_surprise=mean_or_zero([e['surprise'] for e in recent.values()]),
            industry_count=len(recent), supplier_surprise=mean_or_zero(suppliers),
            supplier_count=len(suppliers), customer_surprise=mean_or_zero(customers),
            customer_count=len(customers),
        ))
    return panel


def predict(train, test, fields):
    def features(row):
        return [1.0, *(row[field] for field in fields)]

    design = [features(row) for row in train]
    labels = [row['y'] for row in train]
    width = len(fields) + 1
    gram = [[sum(x[i] * x[j] for x in design) + (1e-4 if i == j and i else 0)
             for j in range(width)] for i in range(width)]
    rhs = [sum(x[i] * y for x, y in zip(design, labels)) for i in range(width)]
    coefficients = analysis.solve(gram, rhs)
    return [sum(w * x for w, x in zip(coefficients, features(row))) for row in test]


def improvement_interval(rows):
    blocks = defaultdict(list)
    for row in rows:
        date = analysis.day(row['decision'])
        blocks[(date.year, (date.month - 1) // 3)].append(
            abs(row['industry'] - row['y']) - abs(row['graph'] - row['y']))
    stats = [(sum(values), len(values)) for values in blocks.values()]
    rng = random.Random(17)
    draws = []
    for _ in range(2000):
        sample = rng.choices(stats, k=len(stats))
        draws.append(sum(total for total, count in sample) / sum(count for total, count in sample))
    draws.sort()
    return {'mae_improvement': sum(total for total, count in stats) / len(rows),
            'ci95': [draws[49], draws[1949]], 'quarters': len(stats)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prices', required=True)
    parser.add_argument('--events', required=True)
    parser.add_argument('--edges', required=True)
    parser.add_argument('--universe', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    analysis.RETURN_CONVENTION = 'simple'
    universe = {row['ticker'] for row in analysis.read_csv(args.universe, ['ticker'])}
    prices, dates, events, edges = analysis.load(args.prices, args.events, args.edges)
    panel = build_panel(prices, dates, events, edges, universe)
    predictions = []
    for year in range(2019, 2026):
        test = [row for row in panel if row['release'][:4] == str(year)]
        if not test:
            continue
        cutoff = min(row['decision'] for row in test)
        train = [row for row in panel if row['outcome_end'] <= cutoff and row['release'][:4] < str(year)]
        if len(train) < 20:
            continue
        fitted = {model: predict(train, test, fields) for model, fields in MODELS.items()}
        predictions.extend(
            dict(row, fold=year, train_events=len(train),
                 **{name: values[i] for name, values in fitted.items()})
            for i, row in enumerate(test)
        )
    if not predictions:
        parser.error('No eligible chronological evaluation folds')
    exposed = [row for row in predictions if row['supplier_count'] or row['customer_count']]
    summary = {
        'target': 'Stock minus SPY, compounded over supplied-date-aligned day 0 and day 1; release timing not verified',
        'event_date_basis': 'SEC Item 2.02 filing-date proxy, not verified release date' if any(r.get('matching_status') for r in events) else 'supplied event date; consult input provenance',
        'input_event_rows':len(events), 'input_event_tickers':sorted({r['ticker'] for r in events}), 'universe_size':len(universe), 'universe_without_events':sorted(universe - {r['ticker'] for r in events}),
        'source_expectation': 'Mean of up to four previously completed reactions for that issuer; zero if none',
        'source_lookback_sessions': 30,
        'panel_events': len(panel),
        'models': list(MODELS),
        'overall': summarize_forecasts(predictions, MODELS),
        'graph_vs_industry': improvement_interval(predictions),
        'with_linked_source': summarize_forecasts(exposed, MODELS),
        'graph_vs_industry_with_linked_source': improvement_interval(exposed) if exposed else None,
        'by_year': {year: summarize_forecasts([r for r in predictions if r['fold'] == year], MODELS)
                    for year in sorted({r['fold'] for r in predictions})},
    }
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / 'results.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    analysis.write_rows(args.output / 'predictions.csv', predictions)


if __name__ == '__main__':
    main()
