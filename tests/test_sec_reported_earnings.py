import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from sec_reported_earnings import TAGS, availability, bounded_growth, build_reports, latest_asof

CIK = '0000000123'
A = '0000000123-23-000001'
B = '0000000123-23-000002'
CALENDAR = ['2023-05-01', '2023-05-02', '2023-05-03', '2023-05-04', '2023-08-01', '2023-08-02', '2023-08-03', '2023-08-04']


def fact(value, start='2023-01-01', end='2023-03-31', accession=A, filed='2023-05-01'):
    return dict(val=value, start=start, end=end, accn=accession, filed=filed, form='10-Q')


def doc(rows, tag=TAGS[0]):
    return dict(cik=123, taxonomy='us-gaap', tag=tag, units={'USD/shares': rows})


def pair(current=2, prior=1):
    return [fact(current), fact(prior, '2022-01-01', '2022-03-31')]


def filing(accession=A, filed='2023-05-01', period='2023-03-31'):
    return dict(accession=accession, filed=filed, report_date=period, form='10-Q')


class ReportedEarningsTests(unittest.TestCase):
    def test_other_issuer_reports_cannot_fill_a_missing_history(self):
        reports = build_reports(CIK, {TAGS[0]: doc(pair()), TAGS[1]: None}, [filing()], CALENDAR)
        with self.assertRaises(ValueError):
            latest_asof(reports + [dict(reports[0], cik='0000000456')], '2023-05-03')

    def test_split_scaling_both_values_does_not_change_growth(self):
        self.assertEqual(bounded_growth('2', '1'), bounded_growth('.50', '.25'))
        self.assertIsNone(bounded_growth(0, 0))

    def test_cannot_pair_current_eps_with_comparative_from_later_filing(self):
        rows = [fact(2), fact(1, '2022-01-01', '2022-03-31', B, '2023-08-01')]
        reports = build_reports(CIK, {TAGS[0]: doc(rows), TAGS[1]: None}, [filing()], CALENDAR)
        self.assertNotEqual(reports[0]['status'], 'usable')

    def test_date_only_report_waits_two_strictly_later_sessions(self):
        self.assertEqual(availability('2023-05-01', CALENDAR), '2023-05-03')
        reports = build_reports(CIK, {TAGS[0]: doc(pair()), TAGS[1]: None}, [filing()], CALENDAR)
        self.assertEqual(latest_asof(reports, '2023-05-02')[1], 'no_available_report')
        self.assertEqual(latest_asof(reports, '2023-05-03')[1], 'usable')

    def test_missing_new_quarter_masks_old_valid_feature(self):
        reports = build_reports(CIK, {TAGS[0]: doc(pair()), TAGS[1]: None},
                                [filing(), filing(B, '2023-08-01', '2023-06-30')], CALENDAR)
        selected, status = latest_asof(reports, '2023-08-03')
        self.assertEqual(selected['period_end'], '2023-06-30')
        self.assertNotEqual(status, 'usable')

    def test_preferred_conflict_cannot_be_rescued_by_other_tag(self):
        preferred = pair() + [fact(3)]
        reports = build_reports(CIK, {TAGS[0]: doc(preferred), TAGS[1]: doc(pair(), TAGS[1])}, [filing()], CALENDAR)
        self.assertEqual(reports[0]['status'], 'ambiguous_current_period_or_value')

    def test_concept_publication_date_must_agree_with_filing_history(self):
        misdated = [dict(r, filed='2023-05-02') for r in pair()]
        reports = build_reports(CIK, {TAGS[0]: doc(misdated), TAGS[1]: doc(pair(), TAGS[1])}, [filing()], CALENDAR)
        self.assertEqual(reports[0]['status'], 'publication_date_conflict')

    def test_conflicting_originals_on_the_same_date_are_not_cherry_picked(self):
        rows = pair() + [dict(r, accn=B) for r in pair(4, 1)]
        reports = build_reports(CIK, {TAGS[0]: doc(rows), TAGS[1]: None},
                                [filing(), filing(B)], CALENDAR)
        self.assertEqual(reports[0]['status'], 'conflicting_earliest_original_accessions')

    def test_fallback_is_allowed_for_absent_preferred_concept(self):
        reports = build_reports(CIK, {TAGS[0]: None, TAGS[1]: doc(pair(), TAGS[1])}, [filing()], CALENDAR)
        self.assertEqual(reports[0]['status'], 'usable')
        self.assertEqual(reports[0]['concept'], TAGS[1])

    def test_later_valid_filing_does_not_repair_original_report(self):
        later = [fact(2, accession=B, filed='2023-08-01'),
                 fact(1, '2022-01-01', '2022-03-31', B, '2023-08-01')]
        reports = build_reports(CIK, {TAGS[0]: doc(later), TAGS[1]: None},
                                [filing(), filing(B, '2023-08-01')], CALENDAR)
        self.assertEqual(reports[0]['accessions'], [A])
        self.assertNotEqual(reports[0]['status'], 'usable')

    def test_unknown_new_report_date_blocks_carry_forward(self):
        reports = build_reports(CIK, {TAGS[0]: doc(pair()), TAGS[1]: None},
                                [filing(), filing(B, '2023-08-01', '')], CALENDAR)
        self.assertEqual(latest_asof(reports, '2023-08-03')[1], 'newer_unverified_report_period')

    def test_pending_second_concept_is_not_treated_as_absent(self):
        with self.assertRaises(ValueError):
            build_reports(CIK, {TAGS[0]: doc(pair())}, [filing()], CALENDAR)

    def test_zero_preferred_pair_does_not_select_different_fallback(self):
        reports = build_reports(CIK, {TAGS[0]: doc(pair(0, 0)), TAGS[1]: doc(pair(), TAGS[1])}, [filing()], CALENDAR)
        self.assertEqual(reports[0]['status'], 'zero_pair_undefined_growth')
