#!/usr/bin/env python3
"""Determine held positions at issuer-identity cutoffs without stock prices."""
import argparse,csv,json
from pathlib import Path


def audit(prepared,dates):
    starts={d:i for i,d in enumerate(dates)};results=[]
    for ticker,cutoff in sorted(prepared['identity_ends'].items()):
        events=sorted([e for e in prepared['events'] if e['ticker']==ticker and e['entry_date'] in starts],key=lambda e:e['entry_date'])
        for mode in ('signal','exposure'):
            active=False;expiry=None;last=None
            for e in events:
                if e['entry_date']>=cutoff:break
                i=starts[e['entry_date']]
                if expiry is not None and i>=expiry:active=False;expiry=None
                weight=(1 if e['buy'] else 0) if mode=='signal' else prepared['threshold']['historical_positive_signal_fraction']
                active=bool(weight);expiry=i+60 if active else None
                last={'entry_date':e['entry_date'],'period_end':e['period_end'],'buy':e['buy'],'expiry_date':dates[expiry] if expiry is not None and expiry<len(dates) else None} if active else None
            boundary_index=next((i for i,d in enumerate(dates) if d>=cutoff),None)
            if active and boundary_index is not None and expiry is not None and expiry<boundary_index:active=False
            # A cutoff at the same session as the scheduled close requires verified
            # settlement because the engine cannot price the old ticker that day.
            results.append({'ticker':ticker,'identity_cutoff':cutoff,'mode':mode,'held_at_cutoff':active,'last_position':last if active else None})
    return {'records':results,'held_count':sum(x['held_at_cutoff'] for x in results),
      'note':'Price-free exposure audit only; identity cutoff is not a payoff. Same-day cutoff/expiry is treated as requiring verified proceeds.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepared',type=Path,required=True);p.add_argument('--calendar',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    with a.calendar.open(newline='',encoding='utf-8-sig') as f:dates=[r['date'] for r in csv.DictReader(f)]
    r=audit(json.loads(a.prepared.read_text()),dates);a.output.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))

if __name__=='__main__':main()
