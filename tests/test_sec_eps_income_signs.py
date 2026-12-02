import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from diagnose_sec_eps_income_signs import check_report, income_index, number
from acquire_sec_income_sign_controls import validate
import json


class IncomeSignChecks(unittest.TestCase):
    def setUp(self):
        self.report = dict(status='usable', accessions=['original'], filed='2014-11-10',
                           current_start='2014-07-01', current_end='2014-09-30', current_eps='0.10',
                           prior_start='2013-07-01', prior_end='2013-09-30', prior_eps='0.10')

    def fact(self, value, side='current', **extra):
        return dict(form='10-Q', accn='original', filed='2014-11-10',
                    start=self.report[side + '_start'], end=self.report[side + '_end'], val=value, **extra)

    def test_arql_like_conflict_is_diagnostic_not_sign_repair(self):
        index = income_index({'units': {'USD': [self.fact(-6399000), self.fact(-6083000, 'prior')]}})
        result = check_report(self.report, index)
        self.assertEqual(result['status'], 'income_sign_discordant')
        self.assertEqual(self.report['current_eps'], '0.10')
        self.assertNotIn('growth', result)

    def test_other_filing_date_duration_and_restatements_do_not_fill(self):
        facts = [self.fact(-100)]
        for field, value in [('accn', 'amended'), ('filed', '2014-11-11'), ('start', '2013-01-01')]:
            fact = self.fact(-100, 'prior'); fact[field] = value; facts.append(fact)
        result = check_report(dict(self.report, current_eps='-0.10'), income_index({'units': {'USD': facts}}))
        self.assertEqual(result['status'], 'income_sign_not_established')
        self.assertEqual(result['comparisons']['prior']['status'], 'missing_same_filing_period_income')

    def test_ambiguous_income_not_resolved_by_majority_or_sign(self):
        facts = [self.fact(1), self.fact(1), self.fact(2), self.fact(1, 'prior')]
        result = check_report(self.report, income_index({'units': {'USD': facts}}))
        self.assertEqual(result['status'], 'income_sign_not_established')
        self.assertEqual(result['comparisons']['current']['status'], 'ambiguous_or_invalid_income')

    def test_rounded_zero_and_invalid_income_are_unknown(self):
        for invalid in [True, float('nan'), float('inf'), None, 'bad']:
            with self.assertRaises(ValueError): number(invalid)
        facts = [self.fact(float('nan')), self.fact(-100, 'prior')]
        self.assertEqual(check_report(dict(self.report, prior_eps='-0.1'), income_index({'units': {'USD': facts}}))['status'], 'income_sign_not_established')
        facts = [self.fact(-100), self.fact(-100, 'prior')]
        result = check_report(dict(self.report, current_eps='0', prior_eps='-0.1'), income_index({'units': {'USD': facts}}))
        self.assertEqual(result['comparisons']['current']['status'], 'rounded_zero_eps')
        self.assertEqual(result['status'], 'income_sign_not_established')

    def test_source_identity_and_schema_checks(self):
        doc = dict(cik=1019695, taxonomy='us-gaap', tag='NetIncomeLoss', units={'USD': []})
        self.assertEqual(validate(json.dumps(doc).encode(), '0001019695'), {'USD': 0})
        for change in [dict(cik=1), dict(tag='EarningsPerShareDiluted'), dict(units={'USD': {}})]:
            with self.assertRaises(ValueError): validate(json.dumps(dict(doc, **change)).encode(), '0001019695')


if __name__ == '__main__':
    unittest.main()
