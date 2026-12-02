#!/usr/bin/env python3
"""Fit 2021–25 price model, then freeze keys without opening 2026 prices."""
import argparse,csv,datetime as dt,hashlib,json,math
from collections import Counter
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo
from fresh_consensus_bias import analyze,known_before_release,normalized
from earnings_backtest_core import close_at,event_windows,fit_model,timestamp


def read(path):
    with path.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def preentry_signals(base, entries, universe):
    # Historical label definition stays the frozen fresh pre-release consensus;
    # only its availability cutoff changes when the current event needs an older snapshot.
    history=[]
    for row in base:
        if row['ticker'] not in universe or row.get('cutoff_days')!='1' or row.get('status')!='matched':continue
        if row.get('release_date_verified','').lower()!='true' or row.get('eps_basis_verified','').lower()!='true':continue
        if not known_before_release(row,14):continue
        value=normalized(row['actual_eps'],row['consensus'])
        if value is not None:history.append({**row,'value':value})
    history.sort(key=lambda r:(r['reported_date'],r['ticker']))
    signals=[]
    for row in entries:
        if row['ticker'] not in universe or row.get('status')!='matched' or row.get('release_date_verified','').lower()!='true' or row.get('eps_basis_verified','').lower()!='true':continue
        if not known_before_release(row,14):continue
        cutoff=timestamp(row['commit_at'],assume_utc=True).astimezone(ZoneInfo('America/New_York')).date().isoformat()
        prior=[r['value'] for r in history if r['ticker']==row['ticker'] and r['reported_date']<cutoff]
        if len(prior)<4:continue
        signals.append({**row,'trailing8_median':median(prior[-8:]),'n_prior_own':len(prior)})
    return signals


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('forecasts','entry-forecasts','universe','evidence','calendar','training-prices','protocol','protocol-freeze','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():p.error('output directory must not exist')
    expected=json.loads(a.protocol_freeze.read_text())['protocol_sha256']
    if hashlib.sha256(a.protocol.read_bytes()).hexdigest()!=expected:raise ValueError('protocol differs from pre-return freeze')
    universe={r['ticker'] for r in read(a.universe)}
    if len(universe)!=12:raise ValueError('frozen strategy requires exactly 12 issuers')
    calendar=read(a.calendar);dates=[r['date'] for r in calendar]
    if dates!=sorted(set(dates)):raise ValueError('calendar sessions must be unique and sorted')
    for r in calendar:
        if dt.datetime.fromisoformat(r['close_at'])!=close_at(r['date']):raise ValueError(f'NYSE close calendar discrepancy: {r["date"]}')
    prices={}
    for r in read(a.training_prices):
        if r['date']>'2025-12-31':raise ValueError('training price file contains 2026 rows; do not open full price file during freeze')
        key=(r['date'],r['ticker']);value=float(r['adj_close'])
        if key in prices or not math.isfinite(value) or value<=0:raise ValueError(f'invalid training price {key}')
        prices[key]=value
    base=read(a.forecasts)
    preentry=preentry_signals(base,read(a.entry_forecasts),universe)
    prerelease,exclusions=analyze(base,universe,'2021-01-01','2026-11-19',14)
    evidence={}
    for r in read(a.evidence):
        key=(r['ticker'],r['period_end'][:7])
        if key in evidence:raise ValueError(f'duplicate event evidence {key}')
        evidence[key]=r
    stats=Counter(exclusions)
    def gate(signals):
        admitted=[]
        for s in signals:
            meta=evidence.get((s['ticker'],s['period_end'][:7]))
            if not meta or meta['reported_date']!=s['reported_date']:
                stats['missing_matching_event_evidence']+=1;continue
            event={**s,**meta,'archive_commit_at':s['commit_at']}
            window,reason=event_windows(event,dates)
            if reason:stats[reason]+=1;continue
            event.update(window);admitted.append(event)
        return admitted
    primary_all=gate(preentry);secondary_all=gate(prerelease)
    train=[e for e in primary_all if e['reported_date'][:4]<='2025' and e['schedule_known'] and e['archive_before_entry'] and e['exit_date']<='2025-12-31']
    train=[e for e in train if all((d,t) in prices for d in dates[dates.index(e['entry_date']):dates.index(e['exit_date'])+1] for t in (e['ticker'],'SPY'))]
    try:model={'available':True,**fit_model(train,prices)}
    except ValueError as e:model={'available':False,'reason':str(e),'n_train_events':0}
    future=[e for e in primary_all if e['reported_date'].startswith('2026')]
    primary=[e for e in future if e['archive_before_entry'] and e['schedule_known']]
    secondary=[e for e in secondary_all if e['reported_date'].startswith('2026') and e['drift_exit'] is not None]
    out={'model':model,'admission_counts':dict(stats),'n_base_pre_release_signals':len(prerelease),'n_pre_entry_signals':len(preentry),
         'n_2026_primary_schedule_eligible':len(primary),'n_2026_secondary_calendar_complete':len(secondary),
         'primary_events':primary,'secondary_events':secondary,
         'warning':'2026 actual EPS already inspected; source rows are retrospective, including ex-post basis/timing validation. No 2026 stock reaction prices are read in this stage.'}
    a.output.mkdir(parents=True);(a.output/'prepared.json').write_text(json.dumps(out,indent=2)+'\n')
    files=[a.forecasts,a.entry_forecasts,a.universe,a.evidence,a.calendar,a.training_prices,a.protocol,a.protocol_freeze,Path('src/prepare_earnings_backtest.py'),Path('src/earnings_backtest_core.py'),Path('src/fresh_consensus_bias.py')]
    (a.output/'freeze.json').write_text(json.dumps({'created_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'sha256':{str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in files},'note':'Coefficients and event keys frozen before opening 2026 price outcomes.'},indent=2)+'\n')
    print(f"Training {model['n_train_events']} events; 2026 primary {len(primary)}, secondary {len(secondary)}.")

if __name__=='__main__':main()
