import sys
import unittest
from pathlib import Path
from decimal import Decimal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from build_sec_income_screened_features import alternate_concordant, alternate_index, mask_feature
from audit_sec_income_screened_features import independently_accept


class ScreenChecks(unittest.TestCase):
    def setUp(self):
        self.report = dict(accessions=['original'], filed='2013-05-03',
                           current_start='2013-01-01', current_end='2013-03-31', current_eps='215634000',
                           prior_start='2012-01-01', prior_end='2012-03-31', prior_eps='131107000')

    def test_cheniere_like_competing_concept_is_quarantined_not_switched(self):
        fact = dict(accn='original', filed='2013-05-03', start='2013-01-01', end='2013-03-31', form='10-Q', val=-.54)
        self.assertFalse(alternate_concordant(self.report, alternate_index({'units': {'USD/shares': [fact]}})))
        self.assertEqual(self.report['current_eps'], '215634000')
        fact['accn'] = 'later-amendment'
        self.assertTrue(alternate_concordant(self.report, alternate_index({'units': {'USD/shares': [fact]}})))

    def test_missing_alternate_is_allowed_conflict_or_invalid_is_not(self):
        self.assertTrue(alternate_concordant(self.report, {}))
        key = ('original', '2013-05-03', '2013-01-01', '2013-03-31')
        self.assertTrue(alternate_concordant(self.report, {key: {Decimal('215634000')}}))
        self.assertFalse(alternate_concordant(self.report, {key: {Decimal('215634000'), Decimal('1')}}))
        self.assertFalse(alternate_concordant(self.report, {key: {None}}))

    def test_masks_only_original_usable_feature_without_stale_replacement(self):
        original = dict(permno=1, signal_period=24120, filed='2013-05-03', status='usable', growth=.2, decimal_growth='.2')
        actual = mask_feature(original, False)
        self.assertEqual(actual, dict(permno=1, signal_period=24120, filed='2013-05-03', status='unsupported_income_or_alternate_eps_screen'))
        self.assertEqual(mask_feature(original, True), original)
        self.assertEqual(original['growth'], .2)
        missing = dict(permno=1, status='missing_valid_same_accession_pair')
        self.assertEqual(mask_feature(missing, False), missing)
        self.assertEqual(mask_feature(missing, True), missing)

    def test_independent_raw_check_matches_conservative_policy(self):
        report = dict(self.report, status='usable', current_eps='-.54', prior_eps='-.43')
        facts = [dict(form='10-Q', accn='original', filed=report['filed'],
                      start=report[side + '_start'], end=report[side + '_end'], val=-100)
                 for side in ('current', 'prior')]
        income = {'units': {'USD': facts}}
        empty = {'units': {}}
        self.assertTrue(independently_accept(report, income, empty))
        self.assertFalse(independently_accept(dict(report, current_eps='0'), income, empty))
        self.assertFalse(independently_accept(report, None, empty))
        facts[0]['val'] = 100
        self.assertFalse(independently_accept(report, income, empty))
        facts[0]['val'] = -100
        facts[1]['accn'] = 'another-filing'
        self.assertFalse(independently_accept(report, income, empty))

    def test_independent_check_rejects_wrong_concept_value_and_invalid_facts(self):
        report = dict(self.report, status='usable', current_eps='-.54', prior_eps='-.43')
        facts = [dict(form='10-Q', accn='original', filed=report['filed'],
                      start=report[side + '_start'], end=report[side + '_end'], val=-100)
                 for side in ('current', 'prior')]
        income = {'units': {'USD': facts}}
        alternate = {'units': {'USD/shares': [dict(facts[0], val=215634000)]}}
        self.assertFalse(independently_accept(report, income, alternate))
        alternate['units']['USD/shares'][0]['val'] = -.54
        self.assertTrue(independently_accept(report, income, alternate))
        facts.append(dict(facts[0], val=False))
        self.assertFalse(independently_accept(report, income, alternate))


if __name__ == '__main__':
    unittest.main()
