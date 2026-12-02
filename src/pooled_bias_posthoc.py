#!/usr/bin/env python3
"""Post-hoc pooled-median comparison; not part of the frozen primary test."""
import csv,datetime as dt,json
from pathlib import Path
from statistics import median,fmean
from zoneinfo import ZoneInfo
from collections import defaultdict
from fresh_consensus_bias import known_before_release,normalized,paired_quarter_bootstrap


def main():
    primary=json.loads(Path('output/fresh_bias_external12_confirmation/results.json').read_text())['primary']['predictions']
    with open('data/ecosystems/staples/bias_confirmation/fresh_own_release/forecasts.csv',newline='',encoding='utf-8-sig') as f:raw=list(csv.DictReader(f))
    firms={r['ticker'] for r in primary};history=[]
    for r in raw:
        if r['ticker'] not in firms or r.get('cutoff_days')!='1' or r.get('status')!='matched' or r.get('release_date_verified','').lower()!='true' or r.get('eps_basis_verified','').lower()!='true':continue
        if not known_before_release(r,14):continue
        value=normalized(r['actual_eps'],r['consensus'])
        if value is not None:history.append((r['reported_date'],value))
    rows=[]
    for r in primary:
        timestamp=dt.datetime.fromisoformat(r['commit_at'].replace('Z','+00:00'))
        if timestamp.tzinfo is None:timestamp=timestamp.replace(tzinfo=dt.timezone.utc)
        date=timestamp.astimezone(ZoneInfo('America/New_York')).date().isoformat()
        values=[value for reported,value in history if reported<date]
        if len(values)<4:continue
        rows.append({**r,'pooled_median':median(values),'n_pooled_history':len(values)})
    grouped=defaultdict(list)
    for r in rows:grouped[r['ticker']].append(r)
    scores={name:fmean(fmean(abs(x[name]-x['target']) for x in group) for group in grouped.values()) for name in ('consensus','pooled_median','trailing8_median')}
    result={'status':'POST_HOC_NOT_PRESPECIFIED','n_reports':len(rows),'n_companies':len(grouped),'equal_firm_mae':scores,
      'pooled_minus_issuer_median':paired_quarter_bootstrap(rows,'pooled_median','trailing8_median'),
      'note':'Pooled median uses all verified prior firm outcomes strictly before each forecast commit; exploratory only and not a replacement for the frozen primary.'}
    Path('output/fresh_bias_external12_confirmation/posthoc_pooled.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
