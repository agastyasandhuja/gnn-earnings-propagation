import pytest
from test_filing_reaction_reconstruction import fixture, run
from audit_filing_reaction_reconstruction import solve, D
from run_filing_reaction_reconstruction import summarize


def test_month_end_returns_remain_known_despite_a_recovered_internal_gap():
    dates, prices = fixture()
    for i in range(5,13):
        dates[i] = f'2020-02-{i:02d}'
    for (p,i),row in prices.items():
        row['date'] = dates[i]
        row['previous_date'] = dates.get(i-1,'2020-01-01')
    prices[12345,3].update(priceflag='MP', ret=None)
    prices[12345,4].update(previous_date=dates[2], duration_flag='P1')
    book = run(dates, prices)
    result = summarize(book)
    assert result['complete_account'] and result['known_complete_months'] == 2
    assert result['max_daily_drawdown'] is None
    assert result['average_gross_equity_exposure'] is None


@pytest.mark.parametrize('assets,cash,weights', [
    ({},D(20000),{1:D('.5')}),
    ({1:D(5000)},D(15000),{1:D('.25')}),
    ({1:D(5000)},D(15000),{}),
    ({1:D(10000)},D(10000),{2:D('.75')}),
    ({},D(0),{}),
])
def test_independent_signed_fee_solver_conserves_money(assets,cash,weights):
    positions, remaining, fee, traded = solve(assets,cash,weights)
    assert abs(sum(assets.values())+cash-sum(positions.values())-remaining-fee) < D('1e-20')
    assert fee == D('.0025')*traded
