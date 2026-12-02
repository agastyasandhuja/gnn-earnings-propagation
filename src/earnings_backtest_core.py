"""Frozen fixed-slot earnings backtest. Date gating and dollar-notional accounting."""
import bisect
import datetime as dt
import math
from collections import defaultdict
from statistics import fmean
from zoneinfo import ZoneInfo

NY=ZoneInfo('America/New_York')
# NYSE published holiday calendars, 2021–26; through the study cutoff.
EARLY_CLOSE={'2021-11-26','2022-11-25','2023-07-03','2023-11-24',
             '2024-07-03','2024-11-29','2024-12-24','2025-07-03',
             '2025-11-28','2025-12-24','2026-11-27','2026-12-24'}


def close_at(date):
    d=dt.date.fromisoformat(date)
    if not 2021<=d.year<=2026:raise ValueError('exchange close calendar only verified for 2021–26')
    return dt.datetime.combine(d,dt.time(13 if date in EARLY_CLOSE else 16),NY)


def timestamp(value, *, assume_utc=False):
    result=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
    if result.tzinfo is None:
        if not assume_utc:raise ValueError('timestamp must have explicit timezone')
        result=result.replace(tzinfo=dt.timezone.utc)
    return result


def event_windows(event,dates):
    """Return timing windows and admission reason. Calendar contains sessions only."""
    date=event['reported_date'];i=bisect.bisect_left(dates,date)
    if i>=len(dates) or dates[i]!=date:return None,'release_date_not_trading_session'
    if event.get('actual_time_verified','').lower()!='true':return None,'actual_release_time_unverified'
    timing=event.get('actual_time','').upper()
    if timing not in ('BMO','AMC'):return None,'ambiguous_or_intraday_release'
    first=i if timing=='BMO' else i+1
    if first<1 or first+1>=len(dates):return None,'incomplete_primary_calendar'
    entry=dates[first-1];exit=dates[first+1]
    archive_before_entry=timestamp(event['archive_commit_at'],assume_utc=True)<close_at(entry)
    # PEAD doesn't require forecast calendar evidence or an entry before the release.

    planned=(event.get('scheduled_time','').upper()==timing and event.get('scheduled_date')==date)
    schedule_ok=(event.get('calendar_verified','').lower()=='true' and planned and bool(event.get('calendar_commit_at')) and
                 timestamp(event['calendar_commit_at'],assume_utc=True)<close_at(entry))
    return {'reaction_day0':dates[first],'entry_date':entry,'exit_date':exit,
            'drift_entry':dates[first+1], 'drift_exit':dates[first+21] if first+21<len(dates) else None,
            'schedule_known':schedule_ok,'archive_before_entry':archive_before_entry}, None


def sign(v):return int(v>0)-int(v<0)


def fit_model(events,prices):
    """Fit slope only on complete training outcomes ending no later than 2025."""
    rows=[]
    for e in events:
        if not e['schedule_known'] or not e['archive_before_entry'] or e['exit_date']>'2025-12-31':continue
        try:
            x=float(e['trailing8_median']); s0=prices[(e['entry_date'],e['ticker'])];s1=prices[(e['exit_date'],e['ticker'])]
            m0=prices[(e['entry_date'],'SPY')];m1=prices[(e['exit_date'],'SPY')]
        except KeyError:continue
        rows.append((x,s1/s0-m1/m0,e))
    if len(rows)<4:raise ValueError(f'insufficient eligible training events: {len(rows)}')
    xm=fmean(x for x,y,e in rows);ym=fmean(y for x,y,e in rows)
    denom=sum((x-xm)**2 for x,y,e in rows)
    if denom<=1e-15:raise ValueError('training signal is constant')
    slope=sum((x-xm)*(y-ym) for x,y,e in rows)/denom
    return {'intercept':ym-slope*xm,'slope':slope,'n_train_events':len(rows),
            'training_keys':[{'ticker':e['ticker'],'period_end':e['period_end'],'release_date':e['reported_date'],'entry':e['entry_date'],'exit':e['exit_date']} for x,y,e in rows]}


def event_return(event,prices,window='primary'):
    entry=event['entry_date'] if window=='primary' else event['drift_entry']
    exit=event['exit_date'] if window=='primary' else event['drift_exit']
    if not exit:return None
    try:
        s0=prices[(entry,event['ticker'])];s1=prices[(exit,event['ticker'])]
        m0=prices[(entry,'SPY')];m1=prices[(exit,'SPY')]
    except KeyError:return None
    if min(s0,s1,m0,m1)<=0:return None
    return {'entry':entry,'exit':exit,'stock_ratio':s1/s0,'spy_ratio':m1/m0,
            'unhedged_excess':s1/s0-m1/m0}


def fixed_slot_daily(events,dates,prices,signal,cost_bps,window='primary',slots=12,actual_exit_notional=False):
    """Fixed-slot approximation: mark to market; charge declared fixed-notional entry/exit costs."""
    daily={d:{'gross_pnl':0.0,'cost':0.0,'active_slots':0,'turnover':0.0} for d in dates}
    trades=[]; occupied={}
    for e in sorted(events,key=lambda x:(x['entry_date'] if window=='primary' else x['drift_entry'],x['ticker'])):
        outcome=event_return(e,prices,window)
        if outcome is None:continue
        start=outcome['entry'];end=outcome['exit']
        begin=bisect.bisect_left(dates,start);last=bisect.bisect_left(dates,end)
        if any((d,e['ticker']) not in prices or (d,'SPY') not in prices for d in dates[begin:last+1]):continue
        direction=sign(signal(e))
        if not direction:continue
        if e['ticker'] in occupied and start<occupied[e['ticker']]:
            raise ValueError('overlapping positions for same issuer violate fixed-slot rule')
        occupied[e['ticker']]=end
        begin=bisect.bisect_left(dates,start);last=bisect.bisect_left(dates,end)
        s0=prices[(start,e['ticker'])];m0=prices[(start,'SPY')];slot=1/slots
        entry_turnover=slot;exit_turnover=slot*.5*(outcome['stock_ratio']+outcome['spy_ratio']) if actual_exit_notional else slot
        daily[start]['turnover']+=entry_turnover;daily[start]['cost']+=entry_turnover*cost_bps/10000
        daily[end]['turnover']+=exit_turnover;daily[end]['cost']+=exit_turnover*cost_bps/10000
        for i in range(begin+1,last+1):
            d,prev=dates[i],dates[i-1]
            daily[d]['active_slots']+=1
            daily[d]['gross_pnl']+=slot*.5*direction*((prices[(d,e['ticker'])]-prices[(prev,e['ticker'])])/s0-(prices[(d,'SPY')]-prices[(prev,'SPY')])/m0)
        trades.append({'ticker':e['ticker'],'reported_date':e['reported_date'],'entry':start,'exit':end,'sign':direction,
            'slot_gross_pnl':slot*.5*direction*outcome['unhedged_excess'],
            'entry_turnover':entry_turnover,'exit_turnover':exit_turnover})
    for d in dates:daily[d]['net_pnl']=daily[d]['gross_pnl']-daily[d]['cost']
    return daily,trades
