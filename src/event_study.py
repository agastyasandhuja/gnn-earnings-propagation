"""Announcement-weighted spillover regressions and graph-placebo inference."""

import math
import random
from collections import defaultdict
from statistics import fmean


def _ols(points):
    """Fit a line with an intercept and return the conventional OLS t-statistic."""
    count = len(points)
    if count < 2:
        return {"n_events": count, "slope": None, "iid_t": None}
    x_mean = fmean(x for x, _ in points)
    y_mean = fmean(y for _, y in points)
    sxx = sum((x - x_mean) ** 2 for x, _ in points)
    if sxx == 0:
        return {"n_events": count, "slope": None, "iid_t": None}
    slope = sum((x - x_mean) * (y - y_mean) for x, y in points) / sxx
    squared_error = sum((y - y_mean - slope * (x - x_mean)) ** 2 for x, y in points)
    standard_error = math.sqrt(squared_error / ((count - 2) * sxx)) if count > 2 else 0.0
    return {
        "n_events": count,
        "slope": slope,
        "iid_t": slope / standard_error if standard_error else None,
    }


def _event_profiles(groups, snapshots, inverse_labels):
    result = {}
    for event_id, event_rows in groups.items():
        active = snapshots[event_id]
        source = event_rows[0]["announcer"]
        source_label = inverse_labels[source]
        linked, unlinked, downstream, upstream = [], [], [], []
        for row in event_rows:
            peer = inverse_labels[row["peer"]]
            outcome = row["y"]
            forward = (source_label, peer) in active
            backward = (peer, source_label) in active
            if forward:
                downstream.append(outcome)
            if backward:
                upstream.append(outcome)
            (linked if forward or backward else unlinked).append(outcome)
        if linked and unlinked:
            result[event_id] = {
                "announcer": source,
                "date": event_rows[0]["decision"],
                "reaction": event_rows[0]["reaction"],
                "linked": fmean(linked),
                "unlinked": fmean(unlinked),
                "linked_minus_unlinked": fmean(linked) - fmean(unlinked),
                "downstream_minus_unlinked": fmean(downstream) - fmean(unlinked) if downstream else None,
                "upstream_minus_unlinked": fmean(upstream) - fmean(unlinked) if upstream else None,
            }
    return result


def _points(events, outcome):
    return [(event["reaction"], event[outcome]) for event in events if event[outcome] is not None]


def _quantile(values, probability):
    position = probability * (len(values) - 1)
    low = int(position)
    return values[low] + (position - low) * (values[math.ceil(position)] - values[low])


def _block_bootstrap(events, block_months, repeats, seed):
    # Include months without events so the sampled blocks are contiguous in calendar time.
    by_month = defaultdict(list)
    for event in events:
        year, month, _ = map(int, event["date"].split("-"))
        by_month[year * 12 + month].append(event)
    if not by_month:
        return None
    timeline = [by_month[i] for i in range(min(by_month), max(by_month) + 1)]
    if len(timeline) < 2 * block_months:
        return None
    starts = range(len(timeline) - block_months + 1)
    rng = random.Random(seed)
    slopes = []
    for _ in range(repeats):
        sampled = []
        while len(sampled) < len(timeline):
            start = rng.choice(starts)
            sampled.extend(timeline[start:start + block_months])
        event_sample = [event for month in sampled[:len(timeline)] for event in month]
        slope = _ols(_points(event_sample, "linked_minus_unlinked"))["slope"]
        if slope is not None:
            slopes.append(slope)
    slopes.sort()
    return {
        "block_months": block_months,
        "calendar_months": len(timeline),
        "valid_draws": len(slopes),
        "ci95": [_quantile(slopes, 0.025), _quantile(slopes, 0.975)] if slopes else None,
    }


def summarize(rows, active_edges_by_event, tickers, *, seed=17, placebo_repeats=500,
              bootstrap_repeats=2000):
    """Estimate event-level slopes and compare a single graph permutation per draw."""
    if placebo_repeats < 0 or bootstrap_repeats < 0:
        raise ValueError("resampling counts must be nonnegative")
    names = sorted(set(tickers))
    identity = {name: name for name in names}
    snapshots = {event_id: set(edges) for event_id, edges in active_edges_by_event.items()}
    groups = defaultdict(list)
    for row in rows:
        groups[row["event_id"]].append(row)
    observed_profiles = _event_profiles(groups, snapshots, identity)
    events = list(observed_profiles.values())
    outcomes = (
        "linked", "unlinked", "linked_minus_unlinked",
        "downstream_minus_unlinked", "upstream_minus_unlinked",
    )
    estimates = {outcome: _ols(_points(events, outcome)) for outcome in outcomes}
    observed = estimates["linked_minus_unlinked"]["slope"]
    rng = random.Random(seed)
    null_slopes, null_event_counts, fixed_sample_slopes = [], [], []
    if observed is not None:
        for _ in range(placebo_repeats):
            shuffled = rng.sample(names, len(names))
            # Keep prices and the event panel fixed. Only the node identities of
            # the entire dated graph are permuted, consistently across all events.
            profile = _event_profiles(groups, snapshots, dict(zip(names, shuffled)))
            fit = _ols(_points(profile.values(), "linked_minus_unlinked"))
            if fit["slope"] is not None:
                null_slopes.append(fit["slope"])
                null_event_counts.append(fit["n_events"])
            if observed_profiles.keys() <= profile.keys():
                fixed_events = [profile[event_id] for event_id in observed_profiles]
                fixed = _ols(_points(fixed_events, "linked_minus_unlinked"))
                if fixed["slope"] is not None:
                    fixed_sample_slopes.append(fixed["slope"])
    return {
        "candidate_events": len(groups),
        "estimates": estimates,
        "leave_one_announcer_out": {
            announcer: _ols(_points(
                [event for event in events if event["announcer"] != announcer],
                "linked_minus_unlinked",
            ))
            for announcer in sorted({event["announcer"] for event in events})
        },
        "moving_calendar_block_bootstrap": {
            str(months): _block_bootstrap(events, months, bootstrap_repeats, seed)
            for months in (2, 3)
        },
        "fixed_event_graph_relabel_placebo": {
            "seed": seed,
            "requested_draws": placebo_repeats,
            "valid_draws": len(fixed_sample_slopes),
            "n_events": len(events),
            "null_slopes": fixed_sample_slopes,
            "one_sided_randomization_p": (
                (1 + sum(slope >= observed for slope in fixed_sample_slopes))
                / (1 + len(fixed_sample_slopes)) if fixed_sample_slopes else None
            ),
            "note": "Retains only draws with both peer groups on every observed eligible event and uses those same events.",
        },
        "graph_relabel_placebo": {
            "seed": seed,
            "requested_draws": placebo_repeats,
            "valid_draws": len(null_slopes),
            "null_slopes": null_slopes,
            "note": "Each relabeling recomputes event eligibility on the same source-peer return panel.",
            "null_event_count_range": [min(null_event_counts), max(null_event_counts)] if null_event_counts else None,
            "percentile_strictly_below_observed": (
                sum(slope < observed for slope in null_slopes) / len(null_slopes)
                if null_slopes else None
            ),
            "one_sided_randomization_p": (
                (1 + sum(slope >= observed for slope in null_slopes)) / (1 + len(null_slopes))
                if null_slopes else None
            ),
        },
    }
