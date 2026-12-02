"""One hundred independently reinvested long-only BIL/stock slots."""
import math
from collections import defaultdict


class PriceCoverageError(ValueError):
    """Missing held/execution price invalidates the executable account."""


def rebalance_slot(stock,bil,stock_weight,cost_rate):
    """Target stock/BIL weights net of turnover costs, with no borrowing."""
    if not 0<=stock_weight<=1:raise ValueError('invalid target stock weight')
    nav=stock+bil; after=nav
    for _ in range(200):
        turnover=abs(stock_weight*after-stock)+abs((1-stock_weight)*after-bil)
        updated=nav-cost_rate*turnover
        if abs(updated-after)<1e-15:break
        after=updated
    else:raise ValueError('slot cost equation did not converge')
    turnover=abs(stock_weight*after-stock)+abs((1-stock_weight)*after-bil)
    cost=turnover*cost_rate
    if after<=0 or abs(nav-cost-after)>1e-11:raise ValueError('slot is not self financing')
    return stock_weight*after,(1-stock_weight)*after,turnover,cost


def simulate(dates,prices,universe,events,*,mode,exposure,cost_bps,identity_ends=None):
    """Mark slots every session and execute at close; never truncate open trades.

    First session buys BIL for each initially equal slot. Events sharing an
    issuer/entry close are rejected; expiry happens after 60 subsequent returns.
    """
    identity_ends=identity_ends or {}
    if dates!=sorted(set(dates)) or not dates:raise ValueError('calendar must be unique, sorted and nonempty')
    if mode not in ('signal','exposure','bil','spy'):raise ValueError('invalid account mode')
    if len(universe)!=100:raise ValueError('exactly 100 frozen slots required')
    if not 0<=exposure<=1:raise ValueError('exposure fraction outside [0,1]')
    date_index={d:i for i,d in enumerate(dates)};queue=defaultdict(dict)
    for e in events:
        day=e['entry_date'];ticker=e['ticker']
        if not day or day not in date_index:continue
        if ticker not in universe:raise ValueError('event ticker outside universe')
        if ticker in queue[day]:raise ValueError(f'ambiguous same-session events {ticker} {day}')
        queue[day][ticker]=e
    slots={ticker:{'stock':0.0,'bil':0.0,'cash':.01,'expiry':None,'active':False,'last_event':None} for ticker in sorted(universe)}
    daily=[];trades=[];fee=cost_bps/10000
    def price(day,ticker):
        try:x=prices[(day,ticker)]
        except KeyError:raise PriceCoverageError(f'missing held or execution price: {ticker} {day}') from None
        if x<=0 or not math.isfinite(x):raise PriceCoverageError(f'invalid held or execution price: {ticker} {day}')
        return x
    for i,day in enumerate(dates):
        before=sum(x['stock']+x['bil']+x['cash'] for x in slots.values());turnover=cost=0.0
        if i:
            previous=dates[i-1];bil_ratio=price(day,'BIL')/price(previous,'BIL')
            for ticker,state in slots.items():
                state['bil']*=bil_ratio
                if state['stock']:
                    if mode!='spy' and ticker in identity_ends and day>=identity_ends[ticker]:
                        raise PriceCoverageError(f'held position crosses identity cutoff; verified proceeds required: {ticker} {day}')
                    asset='SPY' if mode=='spy' else ticker
                    state['stock']*=price(day,asset)/price(previous,asset)
        else:
            # Establish BIL and any same-close first events directly from cash;
            # avoid charging a fictitious BIL round trip at the initial close.
            price(day,'SPY' if mode=='spy' else 'BIL')
            for ticker,state in slots.items():
                event=queue[day].get(ticker) if mode in ('signal','exposure') else None
                target=((1.0 if event['buy'] else 0.0) if mode=='signal' else exposure) if event else (1.0 if mode=='spy' else 0.0)
                if target:price(day,'SPY' if mode=='spy' else ticker)
                invested=state['cash']/(1+fee);spent=state['cash']-invested
                state['cash']=0;state['stock']=target*invested;state['bil']=(1-target)*invested
                state['active']=bool(event and target)
                state['expiry']=i+60 if state['active'] else None
                state['last_event']=event['period_end'] if state['active'] else None
                turnover+=invested;cost+=spent
                if event:trades.append({'date':day,'ticker':ticker,'reason':'initial_event',
                  'target_stock_weight':target,'turnover':invested,'cost':spent,'period_end':event['period_end']})
        if mode in ('signal','exposure'):
            for ticker,state in slots.items():
                event=queue[day].get(ticker) if i else None; expired=state['expiry'] is not None and i>=state['expiry']
                if not event and not expired:continue
                target=(1.0 if event['buy'] else 0.0) if (event and mode=='signal') else (exposure if event else 0.0)
                if target:price(day,ticker)
                old=state['stock'];stock,bil,traded,fee_paid=rebalance_slot(old,state['bil'],target,fee)
                state['stock']=stock;state['bil']=bil;state['active']=bool(target)
                state['expiry']=i+60 if event and target else None
                state['last_event']=event['period_end'] if event and target else None
                turnover+=traded;cost+=fee_paid
                trades.append({'date':day,'ticker':ticker,'reason':'event' if event else 'expiry',
                  'target_stock_weight':target,'turnover':traded,'cost':fee_paid,
                  'period_end':event['period_end'] if event else ''})
        nav=sum(x['stock']+x['bil']+x['cash'] for x in slots.values())
        invested=sum(x['stock'] for x in slots.values())
        daily.append({'date':day,'nav':nav,'daily_return':nav/before-1,'cost':cost,'turnover':turnover,
                      'stock_exposure':invested/nav,'active_slots':sum(x['active'] for x in slots.values())})
    return daily,trades,[{'ticker':t,'stock_value':s['stock'],'bil_value':s['bil'],'expiry_index':s['expiry'],'last_event':s['last_event']} for t,s in sorted(slots.items()) if s['active']]
