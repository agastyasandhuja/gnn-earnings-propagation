from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from assemble_supplier_revenue_sources import choose_targets, original_revenue


def report(end, date, **extra):
    return dict(ticker='PG', period_end=end, reported_date=date,
                release_date_verified='true', issuer_period_end='', source_url='https://www.sec.gov/', **extra)


def test_first_report_retained_even_when_eps_basis_fails():
    early = report('2025-03', '2025-04-24', eps_basis_verified='false')
    later = report('2025-06', '2025-07-29', eps_basis_verified='true')
    _, chosen = choose_targets(['2025-04-01'], [early, later])
    assert len(chosen) == 1
    assert chosen[0]['period_end'] == '2025-03'


def test_repeated_target_uses_latest_customer_decision():
    planned, chosen = choose_targets(['2025-02-01', '2025-03-01'], [report('2025-03', '2025-04-24')])
    assert len(chosen) == 1 and chosen[0]['decision_date'] == '2025-03-01'
    assert any(r['state'] == 'superseded_by_later_customer_decision' for r in planned)


def test_missing_first_original_fact_cannot_use_later_filing():
    filings = [dict(form='10-Q', report_date='2025-03-31', filed='2025-04-24', accession='original'),
               dict(form='10-Q', report_date='2025-03-31', filed='2026-04-24', accession='later')]
    facts = [dict(form='10-Q', start='2025-01-01', end='2025-03-31', filed='2026-04-24', accn='later', val=123)]
    assert original_revenue(report('2025-03', '2025-04-24'), filings, facts)['state'] == 'no_standalone_fact_in_first_original_filing'


def test_original_amount_ignores_later_comparative_revision():
    filings = [dict(form='10-Q', report_date='2025-03-31', filed='2025-04-25', accession='original')]
    facts = [dict(form='10-Q', start='2025-01-01', end='2025-03-31', filed='2025-04-25', accn='original', val=123),
             dict(form='10-Q', start='2025-01-01', end='2025-03-31', filed='2026-04-25', accn='later', val=999)]
    result = original_revenue(report('2025-03', '2025-04-24'), filings, facts)
    assert result['original_revenue_usd'] == '123'
    assert result['label_known_by_date'] == '2025-04-25'
    assert result['analyst_accounting_scope_verified'] is False


def test_restored_report_prevents_quarter_skipping():
    late = dict(report('2021-10', '2021-12-08'), ticker='CPB')
    restored = dict(report('2021-07', '2021-09-01'), ticker='CPB')
    _, chosen = choose_targets(['2021-08-17', '2021-11-16'], [late, restored])
    assert [(r['decision_date'], r['period_end']) for r in chosen] == [
        ('2021-08-17', '2021-07'), ('2021-11-16', '2021-10')]


def test_explicit_fiscal_bridge_matches_original_issuer_end():
    target = dict(report('2021-04', '2021-06-09'), ticker='CPB', issuer_period_end='2021-05-02')
    filings = [dict(form='10-Q', report_date='2021-05-02', filed='2021-06-09', accession='original')]
    facts = [dict(form='10-Q', start='2021-02-01', end='2021-05-02', filed='2021-06-09', accn='original', val=123)]
    result = original_revenue(target, filings, facts)
    assert result['state'] == 'original_quarter_XBRL_matched'
    assert result['issuer_period_end'] == '2021-05-02'
