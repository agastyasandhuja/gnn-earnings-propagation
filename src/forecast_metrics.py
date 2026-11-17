"""Same-panel forecast metrics for event-based return models."""

import math
from collections import defaultdict
from statistics import fmean


def _average_ranks(values):
    ordered = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    start = 0
    while start < len(ordered):
        end = start + 1
        while end < len(ordered) and values[ordered[end]] == values[ordered[start]]:
            end += 1
        rank = (start + 1 + end) / 2
        for index in ordered[start:end]:
            ranks[index] = rank
        start = end
    return ranks


def _spearman(actual_ranks, predictions):
    predicted_ranks = _average_ranks(predictions)
    center = (len(actual_ranks) + 1) / 2
    actual = [value - center for value in actual_ranks]
    predicted = [value - center for value in predicted_ranks]
    denominator = math.sqrt(sum(x * x for x in actual) * sum(x * x for x in predicted))
    if denominator == 0:
        return None
    return sum(a * p for a, p in zip(actual, predicted)) / denominator


def _direction(value):
    return (value > 0) - (value < 0)


def summarize_forecasts(predictions, model_names):
    """Score a shared prediction panel and average rank IC equally across events.

    Directional accuracy compares signs including zero as its own direction.
    Rank IC is Spearman across peers within an event. An event is eligible for
    a model with at least three peers and variation in outcomes and forecasts.
    """
    predictions = list(predictions)
    groups = defaultdict(list)
    for row in predictions:
        groups[row["event_id"]].append(row)
    candidate_ranks = [
        (rows, _average_ranks([row["y"] for row in rows]))
        for rows in groups.values() if len(rows) >= 3
    ]
    results = {}
    for model_name in model_names:
        errors = [row[model_name] - row["y"] for row in predictions]
        correlations = []
        for rows, ranks in candidate_ranks:
            value = _spearman(ranks, [row[model_name] for row in rows])
            if value is not None:
                correlations.append(value)
        results[model_name] = {
            "mae": fmean(abs(value) for value in errors) if errors else None,
            "rmse": math.sqrt(fmean(value * value for value in errors)) if errors else None,
            "directional_accuracy": (
                fmean(_direction(row[model_name]) == _direction(row["y"]) for row in predictions)
                if predictions else None
            ),
            "mean_event_spearman": fmean(correlations) if correlations else None,
            "spearman_events": len(correlations),
        }
    return {"n_predictions": len(predictions), "n_events": len(groups), "models": results}
