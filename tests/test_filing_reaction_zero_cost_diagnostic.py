import pytest

from test_filing_reaction_reconstruction import fixture, event
import filing_reaction_reconstruction as engine
from filing_reaction_zero_cost_diagnostic import simulate_zero_cost
from audit_filing_reaction_zero_cost_diagnostic import solve, D


def test_zero_cost_holding_earns_only_post_entry_returns_and_no_fees():
    dates, prices = fixture()
    prices[12345,1]['ret'] = 100.
    prices[12345,2].update(price=110.,ret=.1)
    for i in range(3,13):
        prices[12345,i].update(price=110.,previous_price=110.)
    book = simulate_zero_cost(list(dates),dates,{i:1. for i in dates},
                              {1:{12345:1.}},prices,{},'customer')
    assert book['final_nav'] == pytest.approx(102000.)
    assert book['fees'] == 0.
    assert engine.COST == .0025


def test_zero_cost_cash_conversion_retains_its_release_lag():
    dates, prices = fixture()
    book = simulate_zero_cost(list(dates),dates,{i:1. for i in dates},
        {1:{12345:1.},6:{54321:1.}},prices,{12345:event()},'customer',lag=10)
    assert book['final_nav'] == pytest.approx(102000.)
    assert book['daily'][6]['equity'] == 0.
    assert book['daily'][12]['receivables'] == pytest.approx(22000.)


def test_cost_policy_is_restored_when_a_diagnostic_fails():
    with pytest.raises(ValueError):
        simulate_zero_cost([],{}, {}, {}, {}, {},'customer',lag=7)
    assert engine.COST == .0025


def test_independent_zero_fee_trade_equation():
    positions,cash,fee,traded = solve({1:D(5000)},D(15000),{2:D('.75')})
    assert positions == {2:D(15000)} and cash == D(5000)
    assert fee == D(0) and traded == D(20000)
