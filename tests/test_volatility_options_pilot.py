import unittest
from src.volatility_options_pilot import quantity, simulate


class OptionsAccountTests(unittest.TestCase):
    def test_whole_straddles_and_quote_capacity(self):
        self.assertEqual(quantity(100_000, [20, 10], [100, 100]), 0)
        self.assertEqual(quantity(100_000, [1, 1], [3, 100]), 3)

    def test_no_signal_account_matches_cash(self):
        prepared = {'dates': ['a', 'b'], 'events': []}
        values = simulate(prepared, {'a': {}, 'b': {}}, {'a': 100, 'b': 101}, 'signal')
        self.assertAlmostEqual(values['final_nav'], 100_000*1.01/1.001)
        self.assertEqual(values['completed_trades'], [])

    def test_missing_exit_is_not_zero_or_silently_dropped(self):
        e = {'selection': 's', 'symbol': 'KO', 'entry': 'a', 'exit': 'b', 'contracts': ['c', 'p'], 'status': 'selected', 'signal': True}
        prepared = {'dates': ['a', 'b'], 'events': [e]}
        quote = {'bid': '1', 'ask': '1.1', 'ask_size': '100', 'bid_size': '100'}
        with self.assertRaisesRegex(ValueError, 'Unresolved held-contract exit'):
            simulate(prepared, {'a': {'c': quote, 'p': quote}, 'b': {}}, {'a': 100, 'b': 100}, 'signal')
