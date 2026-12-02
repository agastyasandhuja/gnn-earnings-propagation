import datetime as dt
import sys
import unittest
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from network_next_report_data import next_target, report_key, choose_snapshots
from network_next_report_forecast import fit, predict, phase_split, issuer_weights, draws


class NextReportForecastTests(unittest.TestCase):
    def setUp(self):
        self.current = dict(cik='1', period_end='2020-03-31', filed='2020-05-01', accessions=['a'])
        self.future = dict(cik='1', period_end='2020-06-30', filed='2020-08-01', accessions=['b'],
                           current_start='2020-04-01', available_date='2020-08-05', growth=.2)

    def test_next_bad_report_is_not_skipped_for_later_good_label(self):
        later = dict(self.future, period_end='2020-09-30', filed='2020-11-01', accessions=['c'])
        state, chosen = next_target(self.current, [later, self.future], [], {report_key(later)}, '2020-05-31')
        self.assertEqual(state, 'next_intended_report_unsupported')
        self.assertIs(chosen, self.future)

    def test_forecast_precedes_quarter_end_and_label_availability(self):
        accepted = {report_key(self.future)}
        self.assertEqual(next_target(self.current, [self.future], [], accepted, '2020-05-31')[0], 'usable')
        self.assertEqual(next_target(self.current, [self.future], [], accepted, '2020-06-30')[0], 'target_quarter_already_ended')
        self.assertEqual(next_target(self.current, [self.future], [], accepted, '2020-08-05')[0], 'target_already_available_or_unknown_date')
        unknown = dict(self.future, period_end=None, filed='2020-07-15')
        self.assertEqual(next_target(self.current, [self.future], [unknown], accepted, '2020-05-31')[0], 'unknown_intervening_report_period')

    def test_missing_q4_not_replaced_by_next_year_q1(self):
        current = dict(self.current, period_end='2020-09-30')
        future = dict(self.future, period_end='2021-03-31', current_start='2021-01-01')
        self.assertEqual(next_target(current, [future], [], {report_key(future)}, '2020-11-30')[0], 'no_adjacent_10q_target')

    def test_earliest_snapshot_deduplicates_issuer_and_breaks_stock_tie(self):
        evidence = dict(cik='1', report_period_end='2020-03-31', filed='2020-05-01', accessions=['a'], growth=.1)
        signals = [dict(signal_date=dt.date(2020, 6, 30), permno=2, holding_period=2, own_earnings_signal=.1),
                   dict(signal_date=dt.date(2020, 5, 31), permno=10, holding_period=1, own_earnings_signal=.1),
                   dict(signal_date=dt.date(2020, 5, 31), permno=5, holding_period=1, own_earnings_signal=.1)]
        features = {(r['permno'], r['holding_period']): evidence for r in signals}
        result = choose_snapshots(signals, features, {report_key(self.current)})
        self.assertEqual(len(result), 1)
        self.assertEqual(next(iter(result.values()))[0]['permno'], 5)

    def test_labels_and_decisions_respect_fit_cutoff(self):
        rows = [dict(target_available_date='2018-12-31', signal_date='2018-11-30'),
                dict(target_available_date='2019-01-03', signal_date='2018-12-30'),
                dict(target_available_date='2019-02-01', signal_date='2018-12-31')]
        train, sample, excluded = phase_split(rows, '2018-12-31', '2025-12-31')
        self.assertEqual(train, rows[:1]); self.assertEqual(sample, rows[2:]); self.assertEqual(excluded, 1)

    def test_transformations_and_categories_are_trained_only_and_predictions_bounded(self):
        train = [dict(own_growth=x, industry_growth=x/2, own_price=.02, customer_price=.01,
                      customer_growth=x, target_growth=x, sector=10, cik='a') for x in [-.5, 0., .5]]
        model = fit(train)
        heldout = [dict(train[0], own_growth=10000, sector=99)]
        saved_mean = list(model['mean'])
        self.assertTrue(abs(predict(model, heldout)[0]) <= 1)
        self.assertEqual(model['mean'], saved_mean)
        self.assertAlmostEqual(model['mean'][0], 0.)
        self.assertNotIn(99, model['sectors'])

    def test_issuer_weights_and_common_block_draws(self):
        weights = issuer_weights([dict(cik='a'), dict(cik='a'), dict(cik='b')])
        np.testing.assert_allclose(weights, [.25, .25, .5])
        matrix = draws(28)
        self.assertEqual(matrix.shape, (5000, 28)); self.assertGreaterEqual(matrix.min(), 0); self.assertLess(matrix.max(), 28)
        np.testing.assert_array_equal(matrix, draws(28))
        self.assertTrue(np.all(np.diff(matrix.reshape(5000, 7, 4), axis=2) == 1))


if __name__ == '__main__':
    unittest.main()
