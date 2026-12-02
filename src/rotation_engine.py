"""Deterministic close-execution portfolio engine for frozen ETF hypotheses.

Signals must be supplied with explicit next-session execution dates. Prices are
adjusted total-return proxies and each position is a dollar notional. No
network, strategy search, leverage, or borrowed positions are implemented here.
"""
import math
from collections import defaultdict
from statistics import fmean


def next_session_map(dates):
    return {a:b for a,b in zip(dates,dates[1:])}


def month_end_signals(dates):
    return [d for i,d in enumerate(dates[:-1]) if d[:7]!=dates[i+1][:7]]


def rebalance(values, target, nav, cost_rate):
    """Compute feasible self-financing target weights after proportional costs.

    Sum of abs security-notional changes is the traded notional. Idle cash is
    not itself a traded security; moving between an ETF and cash counts once.
    """
    if any(w < -1e-12 for w in target.values()) or sum(target.values())>1+1e-10:
        raise ValueError('weights must be nonnegative and total at most one')
    invested={k:v for k,v in values.items() if k!='CASH'}
    keys=set(invested)|set(target)
    after=nav
    for _ in range(200):
        turnover=sum(abs(target.get(k,0)*after-invested.get(k,0)) for k in keys)
        updated=nav-cost_rate*turnover
        if abs(updated-after)<1e-14:break
        after=updated
    else:raise ValueError('transaction-cost equation did not converge')
    if after<=0:raise ValueError('portfolio exhausted by costs')
    turnover=sum(abs(target.get(k,0)*after-invested.get(k,0)) for k in keys)
    cost=cost_rate*turnover
    if abs(nav-cost-after)>1e-10:raise ValueError('self-financing residual')
    new={k:w*after for k,w in target.items() if w>0}
    new['CASH']=after-sum(new.values())
    return new,turnover,cost


def simulate(dates,prices,orders,*,cost_bps=5):
    """Marks positions to close and executes supplied targets at close.

    `orders` maps execution date -> {signal_date,weights}; the signal date must
    be the immediately preceding observed session, so only known information
    informs an order. Non-held cash earns zero; a yield proxy is an ETF holding.
    """
    if dates!=sorted(set(dates)):raise ValueError('sessions must be unique and sorted')
    previous={dates[i]:dates[i-1] for i in range(1,len(dates))}
    for execution,order in orders.items():
        if execution not in previous or order['signal_date']!=previous[execution]:
            raise ValueError(f'order is not next-session executed: {execution}')
    values={'CASH':1.0};out=[]
    for i,date in enumerate(dates):
        before=sum(values.values())
        if i:
            yesterday=dates[i-1]
            for ticker in list(values):
                if ticker=='CASH':continue
                try:p0=prices[(yesterday,ticker)];p1=prices[(date,ticker)]
                except KeyError:raise ValueError(f'missing held ETF price: {ticker} {yesterday}/{date}')
                if min(p0,p1)<=0 or not math.isfinite(p0) or not math.isfinite(p1):raise ValueError('invalid adjusted close')
                values[ticker]*=p1/p0
        marked=sum(values.values());turnover=cost=0.0
        if date in orders:
            values,turnover,cost=rebalance(values,orders[date]['weights'],marked,cost_bps/10000)
        nav=sum(values.values())
        out.append({'date':date,'nav':nav,'daily_return':nav/before-1,'turnover':turnover/before if before else 0,
                    'cost':cost,'invested':1-values.get('CASH',0)/nav,'risky_exposure':1-(values.get('CASH',0)+values.get('BIL',0))/nav,'cash_proxy_weight':values.get('BIL',0)/nav,'holdings':dict(values)})
    return out


def performance(rows):
    if len(rows)<2:return None
    nav0=rows[0]['nav']/(1+rows[0]['daily_return']);nav1=rows[-1]['nav']
    years=(__import__('datetime').date.fromisoformat(rows[-1]['date'])-__import__('datetime').date.fromisoformat(rows[0]['date'])).days/365.25
    returns=[r['daily_return'] for r in rows];mean=fmean(returns)
    stdev=math.sqrt(sum((x-mean)**2 for x in returns)/(len(returns)-1)) if len(returns)>1 else 0
    peak=nav0;drawdown=0.0
    for r in rows:
        peak=max(peak,r['nav']);drawdown=min(drawdown,r['nav']/peak-1)
    return {'sessions':len(rows),'start':rows[0]['date'],'end':rows[-1]['date'],'total_return':nav1/nav0-1,
      'cagr':(nav1/nav0)**(1/years)-1 if years>0 else None,
      'annualized_volatility':stdev*math.sqrt(252),'sharpe_zero_cash':mean/stdev*math.sqrt(252) if stdev else None,
      'max_drawdown':drawdown,'annualized_gross_traded_notional_over_nav':sum(r['turnover'] for r in rows)/years if years else None,
      'note':'Adjusted-close proxy; Sharpe uses zero risk-free return, not an excess-of-cash Sharpe.'}


def sma_slot_weights(signal_date, month_ends, prices, assets, cash_ticker='BIL'):
    """Published 10-month SMA: each of five 20% slots in asset or BIL."""
    index=month_ends.index(signal_date)
    if index<9:return None
    weights=defaultdict(float)
    for ticker in assets:
        try:history=[prices[(date,ticker)] for date in month_ends[index-9:index+1]]
        except KeyError as e:raise ValueError(f'missing SMA input: {e}') from e
        selected=ticker if history[-1]>fmean(history) else cash_ticker
        weights[selected]+=1/len(assets)
    return dict(weights)


def industry_12_1_weights(signal_date, month_ends, prices, assets, count=3):
    """Rank total return t−12 to t−1, skipping most recent calendar month."""
    index=month_ends.index(signal_date)
    if index<12:return None
    ranks=[]
    for ticker in assets:
        try:p1=prices[(month_ends[index-1],ticker)];p0=prices[(month_ends[index-12],ticker)]
        except KeyError as e:raise ValueError(f'missing momentum input: {e}') from e
        ranks.append((p1/p0-1,ticker))
    ranks.sort(key=lambda x:(-x[0],x[1]))
    return {ticker:1/count for _,ticker in ranks[:count]}


def make_orders(dates, prices, selector):
    """Monthly signal at close, execute at next session's close."""
    ends=month_end_signals(dates);next_session=next_session_map(dates);orders={}
    for signal in ends:
        weights=selector(signal,ends,prices)
        if weights is not None:orders[next_session[signal]]={'signal_date':signal,'weights':weights}
    return orders
