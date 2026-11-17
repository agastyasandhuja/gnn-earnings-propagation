import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from event_study import summarize


class EventStudyTests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.snapshots = {}
        self.tickers = {"A", "B", "C", "D"}
        for month, reaction in enumerate((-0.10, 0.04, 0.08, -0.06, 0.14, 0.02), 1):
            announcer, supplier = ("A", "B") if month % 2 else ("B", "A")
            event_id = f"{announcer}:2023-{month:02d}-05"
            self.snapshots[event_id] = {(supplier, announcer)}
            for peer, sensitivity in ((supplier, 1.0), ("C", -0.3), ("D", -0.7)):
                self.rows.append({
                    "event_id": event_id,
                    "decision": f"2023-{month:02d}-05",
                    "announcer": announcer,
                    "peer": peer,
                    "reaction": reaction,
                    "y": sensitivity * reaction,
                })

    def test_estimates_one_contrast_per_event(self):
        result = summarize(self.rows, self.snapshots, self.tickers,
                           placebo_repeats=0, bootstrap_repeats=40)
        estimates = result["estimates"]
        self.assertEqual(result["candidate_events"], 6)
        self.assertEqual(estimates["linked_minus_unlinked"]["n_events"], 6)
        self.assertAlmostEqual(estimates["linked"]["slope"], 1.0)
        self.assertAlmostEqual(estimates["unlinked"]["slope"], -0.5)
        self.assertAlmostEqual(estimates["linked_minus_unlinked"]["slope"], 1.5)
        self.assertAlmostEqual(estimates["upstream_minus_unlinked"]["slope"], 1.5)
        self.assertIsNone(estimates["downstream_minus_unlinked"]["slope"])
        for estimate in result["leave_one_announcer_out"].values():
            self.assertEqual(estimate["n_events"], 3)
            self.assertAlmostEqual(estimate["slope"], 1.5)
        for block in result["moving_calendar_block_bootstrap"].values():
            self.assertEqual(block["calendar_months"], 6)
            self.assertGreater(block["valid_draws"], 0)
            for endpoint in block["ci95"]:
                self.assertAlmostEqual(endpoint, 1.5)

    def test_relabel_is_reproducible_and_uses_plus_one_tail(self):
        def run():
            return summarize(self.rows, self.snapshots, self.tickers, seed=11,
                             placebo_repeats=50, bootstrap_repeats=0)
        first = run()
        self.assertEqual(run(), first)
        placebo = first["graph_relabel_placebo"]
        observed = first["estimates"]["linked_minus_unlinked"]["slope"]
        slopes = placebo["null_slopes"]
        self.assertTrue(any(slope < observed for slope in slopes))
        fixed = first["fixed_event_graph_relabel_placebo"]
        self.assertEqual(fixed["n_events"], 6)
        self.assertGreater(fixed["valid_draws"], 0)
        self.assertLess(fixed["valid_draws"], placebo["valid_draws"])
        self.assertEqual(len(fixed["null_slopes"]), fixed["valid_draws"])
        self.assertAlmostEqual(
            placebo["one_sided_randomization_p"],
            (1 + sum(slope >= observed for slope in slopes)) / (len(slopes) + 1),
        )

    def test_events_without_both_peer_groups_cannot_identify_contrast(self):
        snapshots = {event_id: set() for event_id in self.snapshots}
        result = summarize(self.rows, snapshots, self.tickers,
                           placebo_repeats=5, bootstrap_repeats=5)
        self.assertEqual(result["candidate_events"], 6)
        self.assertEqual(result["estimates"]["linked_minus_unlinked"]["n_events"], 0)
        self.assertIsNone(result["estimates"]["linked_minus_unlinked"]["slope"])
        self.assertEqual(result["graph_relabel_placebo"]["valid_draws"], 0)


if __name__ == "__main__":
    unittest.main()
