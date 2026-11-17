import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from forecast_metrics import summarize_forecasts


class ForecastMetricsTests(unittest.TestCase):
    def test_pair_errors_and_directions(self):
        rows = [
            {"event_id": "A", "y": 1, "model": 0},
            {"event_id": "A", "y": 0, "model": 0},
            {"event_id": "A", "y": -2, "model": -1},
        ]
        result = summarize_forecasts(rows, ["model"])
        metrics = result["models"]["model"]
        self.assertEqual(result["n_predictions"], 3)
        self.assertEqual(result["n_events"], 1)
        self.assertAlmostEqual(metrics["mae"], 2 / 3)
        self.assertAlmostEqual(metrics["rmse"], math.sqrt(2 / 3))
        self.assertAlmostEqual(metrics["directional_accuracy"], 2 / 3)
        self.assertAlmostEqual(metrics["mean_event_spearman"], math.sqrt(3) / 2)
        self.assertEqual(metrics["spearman_events"], 1)

    def test_event_rank_ic_weights_events_equally_and_skips_invalid_events(self):
        panels = {
            "A": ([-1, -1, 2], [0, 0, 1]),
            "B": ([1, 2, 3, 4], [4, 3, 2, 1]),
            "C": ([1, 2, 3], [1, 1, 1]),
            "D": ([1, 1, 1], [1, 2, 3]),
            "E": ([1, 2], [1, 2]),
        }
        rows = [
            {"event_id": event, "y": y, "model": model}
            for event, (outcomes, forecasts) in panels.items()
            for y, model in zip(outcomes, forecasts)
        ]
        result = summarize_forecasts(rows, ["model"])
        self.assertEqual(result["n_events"], 5)
        metrics = result["models"]["model"]
        self.assertAlmostEqual(metrics["mean_event_spearman"], 0)
        self.assertEqual(metrics["spearman_events"], 2)

    def test_empty_panel_records_missing_metrics(self):
        result = summarize_forecasts([], ["model"])
        self.assertEqual(result["n_predictions"], 0)
        metrics = result["models"]["model"]
        self.assertEqual(metrics["spearman_events"], 0)
        for metric in ("mae", "rmse", "directional_accuracy", "mean_event_spearman"):
            self.assertIsNone(metrics[metric])
