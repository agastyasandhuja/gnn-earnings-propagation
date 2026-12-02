#!/usr/bin/env python3
"""Point-in-time earnings-consensus matching for the Walmart supplier study.

Inputs must already be source-verified and on the same per-share basis. A
retrospectively retrieved final estimate is not a historical forecast vintage.
"""
import datetime as dt
import math
from collections import defaultdict
from statistics import fmean

SUPPLIERS=('KHC','CAG','PG','CPB','KMB','GIS')


def surprise(actual, estimate, *, epsilon=1e-6):
    try:
        actual,estimate=float(actual),float(estimate)
    except (ValueError,TypeError):
        return None
    if not math.isfinite(actual) or not math.isfinite(estimate) or abs(estimate)<epsilon:
        return None
    return (actual-estimate)/abs(estimate)


def latest_before(rows, ticker, period_end, cutoff):
    """A known estimate must be dated strictly before the WMT release date.

    Date-only timestamps do not establish intra-day order, so same-date vintages
    are excluded. Caller must verify the vendor's snapshot dates and split basis.
    """
    eligible=[r for r in rows if r['ticker']==ticker and r['period_end']==period_end
              and r.get('estimate_asof_date') and r['estimate_asof_date']<cutoff
              and (dt.date.fromisoformat(cutoff)-dt.date.fromisoformat(r.get('forecast_date') or r['estimate_asof_date'])).days<=21
              and (r.get('forecast_date') or r['estimate_asof_date']) <= r['estimate_asof_date']
              and r.get('estimate_vintage_status')=='verified_point_in_time']
    if not eligible: return None
    latest=max(r['estimate_asof_date'] for r in eligible)
    matches=[r for r in eligible if r['estimate_asof_date']==latest]
    estimates={r['estimated_eps'] for r in matches}
    if len(estimates)>1: raise ValueError(f'conflicting same-date estimates for {ticker} {period_end}')
    return matches[0]


def match_events(wmt_events, estimates, actuals, max_days=120):
    """Match WMT source and next supplier report; exclude missing vintage.

    actuals keys: ticker,period_end,reported_date,actual_eps,source_url,share_basis.
    estimates keys: ticker,period_end,estimate_asof_date,estimated_eps,
    estimate_vintage_status,source_url,share_basis.
    For each supplier, only the first verified later release is eligible; a
    missing consensus on that release is not replaced by a later quarter.
    """
    by_ticker=defaultdict(list)
    for r in actuals: by_ticker[r['ticker']].append(r)
    out=[]; audit=[]
    for event in sorted(wmt_events,key=lambda r:r['date']):
        date=event['date']; d=dt.date.fromisoformat(date)
        source=[r for r in by_ticker['WMT'] if r['reported_date']==date]
        if len(source)!=1:
            audit.append({'date':date,'reason':'missing_or_ambiguous_wmt_actual'});continue
        a=source[0]; estimate=latest_before(estimates,'WMT',a['period_end'],date)
        if estimate is None or not estimate.get('share_basis') or not a.get('share_basis') or estimate['share_basis']!=a['share_basis']:
            audit.append({'date':date,'reason':'missing_source_pit_consensus_or_share_basis'});continue
        source_signal=surprise(a['actual_eps'],estimate['estimated_eps'])
        if source_signal is None:
            audit.append({'date':date,'reason':'invalid_or_near_zero_source_consensus'});continue
        suppliers=[]
        for ticker in SUPPLIERS:
            future=[r for r in by_ticker[ticker] if 0<(dt.date.fromisoformat(r['reported_date'])-d).days<=max_days]
            if not future: continue
            target=min(future,key=lambda r:r['reported_date'])
            if sum(r['reported_date']==target['reported_date'] for r in future)!=1:
                raise ValueError(f'ambiguous supplier report date {ticker} {target["reported_date"]}')
            expectation=latest_before(estimates,ticker,target['period_end'],date)
            if expectation is None or not expectation.get('share_basis') or not target.get('share_basis') or expectation['share_basis']!=target['share_basis']: continue
            target_surprise=surprise(target['actual_eps'],expectation['estimated_eps'])
            if target_surprise is None: continue
            suppliers.append({'ticker':ticker,'reported_date':target['reported_date'],'period_end':target['period_end'],
                'consensus_asof':expectation['estimate_asof_date'],'consensus_eps':float(expectation['estimated_eps']),
                'actual_eps':float(target['actual_eps']),'surprise':target_surprise,
                'consensus_source':expectation['source_url'],'forecast_commit':expectation.get('forecast_commit',''),'forecast_date':expectation.get('forecast_date',''), 'actual_source':target['source_url'], 'vendor_actual_source':target.get('vendor_actual_source','')})
        if not suppliers:
            audit.append({'date':date,'reason':'no_eligible_next_supplier_reports'});continue
        out.append({'date':date,'source_period_end':a['period_end'],'source_signal':source_signal,
                    'source_consensus_asof':estimate['estimate_asof_date'],
                    'source_consensus_eps':float(estimate['estimated_eps']),'source_actual_eps':float(a['actual_eps']),
                    'source_consensus_url':estimate['source_url'],'source_actual_url':a['source_url'],'source_actual_basis':a.get('original_share_basis',a['share_basis']), 'source_forecast_commit':estimate.get('forecast_commit',''), 'source_forecast_date':estimate.get('forecast_date',''),
                    'suppliers':suppliers,'equal_weight_target':fmean(r['surprise'] for r in suppliers)})
    return out,audit


def evaluate_expanding(records, min_history=8):
    """Predict each event's mean target using only previously reported outcomes."""
    predictions=[]
    for record in sorted(records,key=lambda r:r['date']):
        train=[r for r in records if r['date']<record['date'] and all(s['reported_date']<record['date'] for s in r['suppliers'])]
        if len(train)<min_history: continue
        xbar=fmean(r['source_signal'] for r in train)
        ybar=fmean(r['equal_weight_target'] for r in train)
        denominator=sum((r['source_signal']-xbar)**2 for r in train)
        slope=sum((r['source_signal']-xbar)*(r['equal_weight_target']-ybar) for r in train)/(denominator+1e-6)
        predictions.append({'date':record['date'],'actual':record['equal_weight_target'],
                            'zero':0.0,'history':ybar,'wmt_consensus_surprise':ybar+slope*(record['source_signal']-xbar),
                            'n_train_events':len(train),'n_supplier_reports':len(record['suppliers'])})
    metrics={}
    for name in ('zero','history','wmt_consensus_surprise'):
        errors=[p[name]-p['actual'] for p in predictions]
        if errors:
            metrics[name]={'n_events':len(errors),'mae':fmean(abs(x) for x in errors),
                           'rmse':math.sqrt(fmean(x*x for x in errors))}
    return {'predictions':predictions,'metrics':metrics,'min_history':min_history,
            'note':'Exploratory expanding-origin evaluation. Previously studied years are not an independent holdout.'}


def evaluate_supplier_forecasts(records, min_history=8):
    """Equal-weight suppliers within each event; compare identical target rows."""
    predictions=[]
    for record in sorted(records,key=lambda r:r['date']):
        train=[r for r in records if r['date']<record['date'] and all(s['reported_date']<record['date'] for s in r['suppliers'])]
        if len(train)<min_history:continue
        xbar=fmean(r['source_signal'] for r in train)
        ybar=fmean(r['equal_weight_target'] for r in train)
        denominator=sum((r['source_signal']-xbar)**2 for r in train)
        slope=sum((r['source_signal']-xbar)*(r['equal_weight_target']-ybar) for r in train)/(denominator+1e-6)
        for target in record['suppliers']:
            prior=[s['surprise'] for r in train for s in r['suppliers'] if s['ticker']==target['ticker']]
            if not prior:continue
            baseline=fmean(prior)
            predictions.append({'date':record['date'],'ticker':target['ticker'],'period_end':target['period_end'],
                'actual_surprise':target['surprise'],'zero':0.0,'supplier_bias':baseline,
                'supplier_bias_plus_wmt':baseline+slope*(record['source_signal']-xbar),
                'actual_eps':target['actual_eps'],'consensus_eps':target['consensus_eps'],'n_prior_reports':len(prior)})
    event_errors=defaultdict(dict)
    for row in predictions:
        for model in ('zero','supplier_bias','supplier_bias_plus_wmt'):
            event_errors[row['date']].setdefault(model,[]).append(abs(row[model]-row['actual_surprise']))
    metrics={}
    if event_errors:
        for model in ('zero','supplier_bias','supplier_bias_plus_wmt'):
            metrics[model]={'event_weighted_mae':fmean(fmean(group[model]) for group in event_errors.values()),
                            'n_events':len(event_errors),'n_supplier_forecasts':len(predictions)}
    by_ticker={}
    for ticker in sorted({r['ticker'] for r in predictions}):
        rows=[r for r in predictions if r['ticker']==ticker]
        by_ticker[ticker]={'n':len(rows),**{name+'_mae':fmean(abs(r[name]-r['actual_surprise']) for r in rows) for name in ('zero','supplier_bias','supplier_bias_plus_wmt')}}
    return {'metrics':metrics,'by_ticker':by_ticker,'predictions':predictions,
      'note':'Every metric uses identical pairs, with equal supplier weight within each Walmart event and equal event weight. Supplier-bias model uses only that supplier’s past reported outcomes; source model adds a shared pre-event WMT-surprise slope.'}
