import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from filing_reaction_accounts import COST, simulate_equity
from filing_reaction_reconstruction import simulate


def fixture(n=13):
    dates = {i: f'2020-01-{i+2:02d}' for i in range(n)}
    prices = {}
    for p, level in [(12345, 100.), (54321, 20.)]:
        for i, day in dates.items():
            prices[p, i] = dict(variants=1, date=day, price=level, priceflag='TR',
                trading_status='A', conditional_type='RW', previous_price=level,
                previous_priceflag='TR', previous_date=dates.get(i-1, '2020-01-01'),
                ret=0., missing_flag='NA', duration_flag='D1', delisting_flag='N')
    return dates, prices


def event(index=3, cash=110., successor=None, shares=0., rights=0., case_index=0):
    return dict(index=index, cash=cash, successor=successor, shares=shares,
                rights=rights, case_index=case_index)


def run(dates, prices, events=None, targets=None, **kw):
    return simulate(list(dates), dates, {i:1. for i in dates},
                    targets or {1:{12345:1.}}, prices, events or {}, 'customer', **kw)


def test_no_corporate_actions_exactly_reproduces_strict_account():
    dates, prices = fixture()
    target = {1:{12345:1.}, 6:{12345:.7, 54321:.3}}
    a = run(dates, prices, targets=target)
    b = simulate_equity(list(dates), dates, {i:1. for i in dates}, target, prices, 'customer')
    assert a['final_nav'] == b['final_nav']
    assert a['fees'] == b['fees']


def test_cash_conversion_does_not_consume_terminal_return_or_charge_sale_fee():
    dates, prices = fixture()
    prices[12345,3].update(price=0., priceflag='DA', ret=10., delisting_flag='Y')
    book = run(dates, prices, {12345:event()})
    assert book['complete_account']
    assert book['final_nav'] == pytest.approx(80000.+20000./(1+COST)*1.1)
    assert book['conversions'] == 1 and book['orders_with_positive_notional'] == 1
    assert book['daily'][3]['receivables'] > 0
    assert book['daily'][7]['receivables'] > 0
    assert book['daily'][8]['receivables'] == 0


def test_unpaid_cash_cannot_fund_the_next_sleeve_rebalance():
    dates, prices = fixture()
    target = {1:{12345:1.}, 6:{54321:1.}}
    delayed = run(dates, prices, {12345:event()}, target, lag=10)
    immediate = run(dates, prices, {12345:event()}, target, lag=0)
    assert delayed['daily'][6]['equity'] < 1e-8
    assert immediate['daily'][6]['equity'] > 20000.
    assert delayed['final_nav'] > immediate['final_nav']  # fewer actual order fees


def test_successor_moves_after_conversion_and_is_sold_at_original_maturity():
    dates, prices = fixture()
    for i in range(4,13):
        prices[54321,i].update(price=22., previous_price=20. if i == 4 else 22., ret=.1 if i == 4 else 0.)
    book = run(dates, prices, {12345:event(cash=10., successor=54321, shares=5.)})
    old_units = 20000./(1+COST)/100.
    assert book['final_nav'] == pytest.approx(80000.+old_units*10.+old_units*5.*22.*(1-COST))
    assert book['daily'][6]['equity'] == 0.


def test_existing_successor_does_not_reearn_conversion_day_return():
    dates, prices = fixture()
    for i in range(3,13):
        prices[54321,i].update(price=22., previous_price=20. if i == 3 else 22., ret=.1 if i == 3 else 0.)
    book = run(dates, prices, {12345:event(cash=0., successor=54321, shares=5.)},
               {1:{12345:.5, 54321:.5}})
    assert book['final_nav'] == pytest.approx(80000.+20000./(1+COST)*1.1*(1-COST))


def test_intermediate_unknown_mark_recovers_only_with_explicit_spanning_return():
    dates, prices = fixture()
    prices[12345,3].update(price=0., priceflag='MP', ret=None)
    prices[12345,4].update(previous_date=dates[2], duration_flag='P1', ret=.1, price=110.)
    for i in range(5,13):
        prices[12345,i].update(price=110., previous_price=110.)
    book = run(dates, prices)
    assert book['complete_account'] and book['daily'][3]['nav'] is None
    assert book['daily'][4]['daily_return'] is None
    assert len(book['spanning_returns']) == 1
    assert book['final_nav'] == pytest.approx(80000.+20000./(1+COST)*1.1*(1-COST))
    prices[12345,4]['duration_flag'] = 'D1'
    assert not run(dates, prices)['complete_account']


def test_unknown_scheduled_exit_stops_instead_of_extending_holding():
    dates, prices = fixture()
    prices[12345,6]['priceflag'] = 'BA'
    book = run(dates, prices)
    assert not book['complete_account'] and book['final_nav'] is None
    assert book['unresolved'][0]['session_index'] == 6


def test_unpriced_right_is_preserved_and_is_neither_cash_nor_a_zero_valued_asset():
    dates, prices = fixture()
    book = run(dates, prices, {12345:event(rights=1.)})
    right = book['residual_unpriced_rights'][0]
    assert right['value'] is None and not right['liquidated']
    assert right['quantity'] == pytest.approx(20000./(1+COST)/100.)


def test_entry_on_legal_day_is_unfilled_even_with_old_tape_print():
    dates, prices = fixture()
    book = run(dates, prices, {12345:event(index=1)})
    assert book['final_nav'] == pytest.approx(100000.)
    assert book['unfilled'][0]['reason'] == 'old_security_legal_conversion_at_or_before_entry'


def test_dell_special_distribution_is_credited_once_and_sensitivity_is_explicit():
    dates, prices = fixture()
    e = {12345:event(cash=13.75, case_index=2)}
    base = run(dates, prices, e)
    alternate = run(dates, prices, e, dell_dividend=False)
    assert base['final_nav']-alternate['final_nav'] == pytest.approx(20000./(1+COST)/100.*.13)


def test_incoming_stock_requires_an_actual_closing_trade():
    dates, prices = fixture()
    prices[54321,3]['priceflag'] = 'BA'
    book = run(dates, prices, {12345:event(cash=0., successor=54321, shares=5.)})
    assert not book['complete_account']
    assert book['unresolved'][0]['reason'] == 'successor_conversion_actual_closing_trade_unavailable'
