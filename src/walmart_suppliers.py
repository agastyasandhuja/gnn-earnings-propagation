#!/usr/bin/env python3
"""Exploratory WMT-to-supplier event and executable close-to-close test."""
import argparse
import csv
import datetime as dt
import json
import math
import random
from pathlib import Path
from statistics import fmean
import analysis

SUPPLIERS=('KHC','CAG','PG','CPB','KMB','GIS')
COST_BPS=(0,10,25)


def share_asof(rows, ticker, decision, max_age=550):
    candidates=[r for r in rows if r['supplier']==ticker and r['customer']=='WMT'
                and r['available_date'] <= decision and r['period_end'] <= decision
                and 0 <= (dt.date.fromisoformat(decision)-dt.date.fromisoformat(r['period_end'])).days <= max_age]
    if not candidates: return None
    best=max(candidates,key=lambda r:(r['period_end'],r['available_date']))
    return float(best['revenue_share'])


def bootstrap(values, seed=17, repeats=5000):
    if not values: return None
    rng=random.Random(seed); estimates=[]
    for _ in range(repeats): estimates.append(fmean(rng.choices(values,k=len(values))))
    estimates.sort(); return {'n_events':len(values),'mean':fmean(values),'ci95':[estimates[int(.025*repeats)],estimates[int(.975*repeats)-1]],'method':'IID WMT-announcement resampling; preserves within-event clustering but not serial dependence; exploratory'}


def bootstrap_year(events, field, seed=17, repeats=5000):
    blocks={}
    for row in events:
        if row[field] is not None: blocks.setdefault(row['date'][:4],[]).append(row[field])
    if not blocks: return None
    rng=random.Random(seed); years=sorted(blocks); draws=[]
    for _ in range(repeats):
        sample=[value for year in rng.choices(years,k=len(years)) for value in blocks[year]]
        draws.append(fmean(sample))
    draws.sort()
    return {'n_events':sum(map(len,blocks.values())),'n_years':len(years),
            'ci95':[draws[int(.025*repeats)],draws[int(.975*repeats)-1]],
            'note':'Resampled years; few blocks make intervals unstable.'}


def corr(xs,ys):
    if len(xs)<3: return None
    xm=fmean(xs); ym=fmean(ys); dx=[x-xm for x in xs]; dy=[y-ym for y in ys]
    denom=math.sqrt(sum(v*v for v in dx)*sum(v*v for v in dy))
    return sum(a*b for a,b in zip(dx,dy))/denom if denom else None


def compute(prices,dates,events,exposures,universe):
    analysis.RETURN_CONVENTION='simple'
    suppliers=set(SUPPLIERS); controls=universe-suppliers-{'WMT'}
    source=sorted([r for r in events if r['ticker']=='WMT' and '2018'<=r['date'][:4]<='2025'],key=lambda r:r['date'])
    prior=[]; result=[]; excluded=[]
    for e in source:
        date=analysis.day(e['date']); timing=e['time'].strip().upper()
        if timing not in ('BMO','AMC'):
            excluded.append({'date':e['date'],'reason':'unverified_release_time'}); continue
        i=analysis.event_session(date,timing,dates)
        if i is None or date not in dates or i+6>=len(dates):
            excluded.append({'date':e['date'],'reason':'missing_event_or_window_session'}); continue
        shock=analysis.excess(prices,dates,'WMT',i,i+1)
        if shock is None:
            excluded.append({'date':e['date'],'reason':'missing_source_reaction'}); continue
        history=[x for end,x in prior if end < i]
        prior.append((i+1,shock))
        if not history:
            excluded.append({'date':e['date'],'reason':'no_previous_completed_source_reaction'}); continue
        expected=fmean(history[-4:]); unexpected=shock-expected
        # Close day 2 to close day 6: trading starts after the day 2 close.
        control={t:analysis.excess(prices,dates,t,i+3,i+6) for t in controls}
        control={t:v for t,v in control.items() if v is not None}
        if not control:
            excluded.append({'date':e['date'],'reason':'no_control_returns'}); continue
        hedge=fmean(control.values()); decision=dates[i+1].isoformat()
        control_classic=[v for t in controls if (v:=analysis.excess(prices,dates,t,i+2,i+6)) is not None]
        hedge_classic=fmean(control_classic) if control_classic else None
        outcomes=[]
        for ticker in sorted(suppliers):
            y=analysis.excess(prices,dates,ticker,i+3,i+6)
            classic=analysis.excess(prices,dates,ticker,i+2,i+6)
            if y is None or classic is None: continue
            overlap=[x['date'] for x in events if x['ticker']==ticker and dates[i].isoformat()<=x['date']<=dates[i+6].isoformat()]
            exposure=share_asof(exposures,ticker,decision)
            outcomes.append({'ticker':ticker,'return_3_6':y,'return_2_6':classic,'overlapping_supplier_filing_dates':overlap,'revenue_share':exposure})
        if not outcomes:
            excluded.append({'date':e['date'],'reason':'no_supplier_returns'}); continue
        result.append({'date':e['date'],'session_0':dates[i].isoformat(),'signal_close':decision,
          'entry_close':dates[i+2].isoformat(),'exit_close':dates[i+6].isoformat(),
          'source_reaction':shock,'source_expected':expected,'source_unexpected':unexpected,
          'controls':sorted(control),'hedge_return_3_6':hedge,'hedge_return_2_6':hedge_classic,'suppliers':outcomes})
    return result,excluded


def dose_interaction(clusters, seed=17, repeats=5000):
    def coefficient(sample):
        denominator=sum(d for n,d in sample)
        return sum(n for n,d in sample)/denominator if denominator else None
    if not clusters: return None
    rng=random.Random(seed); draws=[]
    for _ in range(repeats):
        value=coefficient(rng.choices(clusters,k=len(clusters)))
        if value is not None: draws.append(value)
    draws.sort()
    return {'n_events':len(clusters),'slope':coefficient(clusters),
            'ci95':[draws[int(.025*len(draws))],draws[int(.975*len(draws))-1]] if draws else None,
            'note':'Within each announcement, regress demeaned supplier outcomes on demeaned revenue exposure times WMT unexpected reaction; bootstrap whole announcements.'}


def summarize(events, exclude_overlap, exclude_ticker=None, require_exposure=False):
    event_metrics=[]; dose_clusters=[]
    for e in events:
        peers=[x for x in e['suppliers'] if x['ticker'] != exclude_ticker and not (exclude_overlap and x['overlapping_supplier_filing_dates']) and (not require_exposure or x['revenue_share'] is not None)]
        if not peers: continue
        matched=[x for x in peers if x['revenue_share'] is not None]
        hedge=e['hedge_return_3_6']; direction=(e['source_unexpected']>0)-(e['source_unexpected']<0)
        equal=fmean(x['return_3_6'] for x in peers)
        classic=fmean(x['return_2_6'] for x in peers)
        matched_equal=fmean(x['return_3_6'] for x in matched) if matched else None
        total=sum(x['revenue_share'] for x in matched)
        weighted=sum(x['return_3_6']*x['revenue_share'] for x in matched)/total if total else None
        correlation=corr([x['revenue_share'] for x in matched],[x['return_3_6'] for x in matched])
        if len(matched)>=3:
            mx=fmean(x['revenue_share'] for x in matched); my=fmean(x['return_3_6'] for x in matched)
            pairs=[((x['revenue_share']-mx)*e['source_unexpected'],x['return_3_6']-my) for x in matched]
            numerator=sum(x*y for x,y in pairs); denominator=sum(x*x for x,y in pairs)
            if denominator: dose_clusters.append((numerator,denominator))
        event_metrics.append({'date':e['date'],'signal_close':e['signal_close'],'exit_close':e['exit_close'],'source_reaction':e['source_reaction'],'source_unexpected':e['source_unexpected'],
          'n_suppliers':len(peers),'n_exposure_observed':len(matched),'control_count':len(e['controls']),
          'supplier_return_3_6':equal,'supplier_return_2_6':classic,
          'control_return_3_6':hedge,'excess_3_6':equal-hedge,'classic_excess_2_6':classic-e['hedge_return_2_6'] if e['hedge_return_2_6'] is not None else None,
          'strategy_gross':direction*(equal-hedge) if direction else None,
          'matched_equal_3_6':matched_equal,'weighted_3_6':weighted,'exposure_return_correlation':correlation})
    strategy=[x['strategy_gross'] for x in event_metrics if x['strategy_gross'] is not None]
    costs={str(c):bootstrap([x-4*c/10000 for x in strategy]) for c in COST_BPS}
    return {'events':event_metrics,'event_count':len(event_metrics),'strategy_events':len(strategy),
       'supplier_minus_control_3_6':bootstrap([x['excess_3_6'] for x in event_metrics]),
       'strategy_year_block_sensitivity':bootstrap_year(event_metrics,'strategy_gross'),
       'descriptive_classic_2_6':bootstrap([x['classic_excess_2_6'] for x in event_metrics if x['classic_excess_2_6'] is not None]),
       'strategy_gross_and_costs':costs,
       'positive_shock_excess':bootstrap([x['excess_3_6'] for x in event_metrics if x['source_unexpected']>0]),
       'negative_shock_excess':bootstrap([x['excess_3_6'] for x in event_metrics if x['source_unexpected']<0]),
       'exposure_weighted_minus_matched_equal_sign_adjusted':bootstrap([((x['source_unexpected']>0)-(x['source_unexpected']<0))*(x['weighted_3_6']-x['matched_equal_3_6']) for x in event_metrics if x['weighted_3_6'] is not None and x['source_unexpected'] != 0]),
       'within_event_exposure_shock_interaction':dose_interaction(dose_clusters),
       'exposure_correlation':bootstrap([x['exposure_return_correlation'] for x in event_metrics if x['exposure_return_correlation'] is not None])}


def predictive_metrics(events):
    # Expanding origin: each prediction uses only completed earlier WMT events.
    # Source shock is known at day-1 close; outcome remains supplier-minus-control.
    predictions=[]
    for index, row in enumerate(events):
        train=[previous for previous in events[:index] if previous['exit_close'] < row['signal_close']]
        if len(train)<8: continue
        mean_y=fmean(r['excess_3_6'] for r in train)
        outputs={'zero':0.0,'historical_mean':mean_y}
        for field in ('source_reaction','source_unexpected'):
            mean_x=fmean(r[field] for r in train)
            denominator=sum((r[field]-mean_x)**2 for r in train)
            slope=sum((r[field]-mean_x)*(r['excess_3_6']-mean_y) for r in train)/(denominator+1e-6)
            outputs[field]=mean_y+slope*(row[field]-mean_x)
        predictions.append({'date':row['date'],'actual':row['excess_3_6'],**outputs})
    models={}
    for name in ('zero','historical_mean','source_reaction','source_unexpected'):
        if predictions:
            errors=[r[name]-r['actual'] for r in predictions]
            models[name]={'mae':fmean(abs(x) for x in errors),'rmse':math.sqrt(fmean(x*x for x in errors))}
    return {'n_events':len(predictions),'minimum_prior_events':8,'models':models,'predictions':predictions,
            'note':'Expanding origin, not independent holdout: selection followed earlier analysis.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prices',type=Path,required=True);p.add_argument('--events',type=Path,required=True);p.add_argument('--wmt-events',type=Path,required=True,help='Verified Walmart release events with ticker,date,time (BMO or AMC)');p.add_argument('--universe',type=Path,required=True);p.add_argument('--exposures',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    universe={r['ticker'] for r in analysis.read_csv(a.universe,['ticker'])}
    exposures=analysis.read_csv(a.exposures,['supplier','customer','period_end','publication_date','available_date','revenue_share','source_url','evidence'])
    for r in exposures:
        share=float(r['revenue_share'])
        if not 0 < share <= 1 or r['available_date'] < r['publication_date'] or r['period_end'] > r['available_date']:
            raise ValueError(f'invalid exposure row: {r}')
    prices={}
    for r in analysis.read_csv(a.prices,['date','ticker','adj_close']):
        key=(analysis.day(r['date']),r['ticker']); price=float(r['adj_close'])
        if key in prices or not math.isfinite(price) or price<=0: raise ValueError(f'invalid or duplicate price {key}')
        prices[key]=price
    dates=sorted(d for d,t in prices if t=='SPY')
    events=[r for r in analysis.read_csv(a.events,['ticker','date','time']) if r['ticker']!='WMT']
    verified=analysis.read_csv(a.wmt_events,['ticker','date','time'])
    if any(r['ticker']!='WMT' for r in verified): raise ValueError('Walmart event ledger contains a non-WMT ticker')
    if len({r['date'] for r in verified})!=len(verified): raise ValueError('duplicate Walmart event date')
    events.extend(verified); result,excluded=compute(prices,dates,events,exposures,universe)
    primary=summarize(result,True); inclusive=summarize(result,False)
    report={'method':'Verified WMT earnings release date and timing; source day 0–1 shock minus mean of up to four earlier fully observed WMT reactions. Signal after close day 1, enter close day 2, exit close day 6.',
      'timing_caveat':'Walmart timing depends on source ledger verification; supplier overlap screen uses unverified filing dates. Event bootstrap does not model serial dependence.',
      'portfolio_rule':'Primary equal-weight basket uses all six eligible suppliers, including those without fresh exposure; weighted comparison uses the same disclosure-known subset on both sides.',
      'exposure_rule':'Last supplier-disclosed share available by day 1 close and period end no older than 550 calendar days; no backward fill.',
      'cost_rule':'Equal-dollar long/short, gross exposure 2 per dollar long, full opening and closing turnover: subtract four times per-side bps; no financing or borrow costs.',
      'exclusions':excluded,'source_events':len(result),'out_of_sample_forecasts':predictive_metrics(primary['events']),'known_exposure_only':summarize(result,True,require_exposure=True),'exclude_2020':summarize([r for r in result if not r['date'].startswith('2020')],True),'leave_one_supplier_out':{t:summarize(result,True,exclude_ticker=t) for t in SUPPLIERS},'primary_exclude_supplier_overlap':primary,'sensitivity_include_supplier_overlap':inclusive,
      'raw_events':result,'warning':'Exploratory, not independent holdout: universe and hypothesis selected after earlier analyses. No future-return leakage, no claim of executable real-world performance.'}
    a.output.mkdir(parents=True,exist_ok=False); (a.output/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    analysis.write_rows(a.output/'event_metrics.csv',primary['events']);analysis.write_rows(a.output/'event_metrics_include_overlap.csv',inclusive['events'])

if __name__=='__main__': main()
