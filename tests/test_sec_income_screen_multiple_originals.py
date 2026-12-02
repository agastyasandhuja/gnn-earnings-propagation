"""Equal earliest original filings must all satisfy the fixed source screen."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from diagnose_sec_eps_income_signs_v2 import check_report, income_index
from build_sec_income_screened_features_v2 import alternate_index, alternate_concordant
from audit_sec_income_screened_features_v2 import independently_accept


class MultipleOriginalScreenTests(unittest.TestCase):
    def setUp(self):
        self.report = dict(status='usable', accessions=['original-a', 'original-b', 'original-c'],
                           filed='2021-08-04', current_start='2021-04-01', current_end='2021-06-30',
                           prior_start='2020-04-01', prior_end='2020-06-30', current_eps='.77', prior_eps='.57')
        self.income = {'units': {'USD': []}}
        self.alternate = {'units': {'USD/shares': []}}
        for accession in self.report['accessions']:
            for side, value in [('current', .77), ('prior', .57)]:
                fields = dict(accn=accession, form='10-Q', filed=self.report['filed'],
                              start=self.report[side + '_start'], end=self.report[side + '_end'])
                self.income['units']['USD'].append(dict(fields, val=100))
                self.alternate['units']['USD/shares'].append(dict(fields, val=value))

    def test_all_three_originals_supported_and_order_irrelevant(self):
        for accessions in [self.report['accessions'], list(reversed(self.report['accessions']))]:
            report = dict(self.report, accessions=accessions)
            self.assertEqual(check_report(report, income_index(self.income))['status'], 'income_sign_concordant')
            self.assertTrue(alternate_concordant(report, alternate_index(self.alternate)))
            self.assertTrue(independently_accept(report, self.income, self.alternate))

    def test_missing_one_original_period_is_unknown_not_replaced(self):
        self.income['units']['USD'].pop(3)
        self.assertEqual(check_report(self.report, income_index(self.income))['status'], 'income_sign_not_established')
        self.assertFalse(independently_accept(self.report, self.income, self.alternate))

    def test_opposite_or_conflicting_income_in_nonfirst_original_is_not_hidden(self):
        self.income['units']['USD'][4]['val'] = -100
        self.assertEqual(check_report(self.report, income_index(self.income))['status'], 'income_sign_discordant')
        self.assertFalse(independently_accept(self.report, self.income, self.alternate))
        self.income['units']['USD'][4]['val'] = 100
        self.income['units']['USD'].append(dict(self.income['units']['USD'][2], val=200))
        self.assertEqual(check_report(self.report, income_index(self.income))['status'], 'income_sign_not_established')
        self.assertFalse(independently_accept(self.report, self.income, self.alternate))

    def test_alternate_eps_conflict_in_nonfirst_original_is_not_hidden(self):
        self.alternate['units']['USD/shares'][3]['val'] = 5
        self.assertFalse(alternate_concordant(self.report, alternate_index(self.alternate)))
        self.assertFalse(independently_accept(self.report, self.income, self.alternate))

    def test_empty_or_duplicate_original_list_is_rejected(self):
        for accessions in [[], ['original-a', 'original-a']]:
            report = dict(self.report, accessions=accessions)
            with self.assertRaises(ValueError): check_report(report, income_index(self.income))
            with self.assertRaises(ValueError): independently_accept(report, self.income, self.alternate)


if __name__ == '__main__':
    unittest.main()
