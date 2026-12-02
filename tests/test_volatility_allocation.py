import unittest
from src.volatility_allocation import fit, predict, build_orders


class VolatilityForecastGuards(unittest.TestCase):
    def test_training_rejects_unavailable_future_label(self):
        with self.assertRaisesRegex(ValueError, 'Training label'):
            fit([{'label_end': '2017-01-03'}], 'iv')

    def test_log_variance_retransformation(self):
        events = [{'label_end': '2016-01-01', 'provider_iv': x, 'hv21': x,
                   'future_variance': 2*x*x} for x in [.1, .2, .3, .4]]
        model = fit(events, 'iv')
        self.assertAlmostEqual(predict(model, {'provider_iv': .25, 'hv21': .25}), .125)

    def test_order_keeps_two_session_feature_lag_and_no_leverage(self):
        calendar = ['a', 'b', 'c', 'd', 'e']
        event = {'selection': 'b', 'entry': 'd'}
        orders = build_orders([event], {'b': {'augmented': .0001}}, 'augmented', 1, calendar, calendar[1:])
        self.assertEqual(orders['d']['signal_date'], 'c')
        self.assertEqual(orders['d']['feature_date'], 'b')
        self.assertEqual(orders['d']['weights']['SPY'], 1)
        with self.assertRaisesRegex(ValueError, 'two sessions'):
            build_orders([{'selection': 'b', 'entry': 'c'}], {'b': {'augmented': .01}}, 'augmented', 1, calendar, calendar[1:])
