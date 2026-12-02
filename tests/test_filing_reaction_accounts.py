import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from filing_reaction_accounts import simulate_equity,COST


def fixture(n=8,constant=False):
    days=['2020-01-02','2020-01-03','2020-01-06','2020-01-07','2020-01-08','2020-01-09',
          '2020-01-10','2020-01-13','2020-01-14','2020-01-15','2020-01-16','2020-01-17','2020-01-21'][:n]
    dates=dict(enumerate(days));prices={}
    levels=[100.]*n if constant else [10.,100.]+[110.]*(n-2)
    for i,day in dates.items():
        previous=levels[max(i-1,0)]
        prices[12345,i]=dict(variants=1,date=day,price=levels[i],priceflag='TR',trading_status='A',conditional_type='RW',
            previous_price=previous,previous_priceflag='TR',previous_date=dates.get(i-1,'2019-12-31'),
            ret=levels[i]/previous-1,missing_flag='NA',duration_flag='D1',delisting_flag='N')
    return dates,prices


def run(dates,prices,targets):
    return simulate_equity(list(dates),dates,{i:1. for i in dates},targets,prices,'customer')


def test_entry_day_return_is_not_earned_and_actual_notional_fees_balance():
    dates,prices=fixture();book=run(dates,prices,{1:{12345:1.}})
    expected=80000+20000/(1+COST)*1.1*(1-COST)
    assert book['complete_account'] and book['final_nav']==pytest.approx(expected,abs=1e-7)
    prices[12345,1]['ret']=None;prices[12345,1]['missing_flag']='MP'
    again=run(dates,prices,{1:{12345:1.}})
    assert again['final_nav']==pytest.approx(expected,abs=1e-7)


def test_future_missing_held_outcome_stops_instead_of_zero_fill():
    dates,prices=fixture();del prices[12345,3]
    book=run(dates,prices,{1:{12345:1.}})
    assert not book['complete_account'] and book['final_nav'] is None
    assert book['daily'][2]['nav'] is not None and all(r['nav'] is None for r in book['daily'][3:])
    assert book['unresolved'][0]['reason']=='missing_daily_observation'


def test_unfilled_entry_does_not_depend_on_future_record_availability():
    dates,prices=fixture();prices[12345,1]['priceflag']='BA';del prices[12345,3]
    book=run(dates,prices,{1:{12345:1.}})
    assert book['complete_account'] and book['final_nav']==pytest.approx(100000.)
    assert len(book['unfilled'])==1 and not book['filled_stocks']


def test_available_terminal_return_is_not_unverified_cash_receipt():
    dates,prices=fixture();prices[12345,3].update(delisting_flag='Y',priceflag='DA',price=0.,ret=.05)
    book=run(dates,prices,{1:{12345:1.}})
    assert not book['complete_account']
    assert book['unresolved'][0]['reason']=='terminal_or_unknown_delisting_requires_payment_or_successor_evidence'


def test_same_stock_reallocation_nets_only_actual_orders():
    dates,prices=fixture(13,constant=True)
    book=run(dates,prices,{1:{12345:1.},6:{12345:1.}})
    expected=80000+20000/(1+COST)*(1-COST)
    assert book['complete_account'] and book['final_nav']==pytest.approx(expected,abs=1e-7)
    assert book['daily'][6]['fees']<1e-8
