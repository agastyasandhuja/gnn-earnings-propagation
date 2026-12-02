#!/usr/bin/env python3
"""Reconcile the consumed 2026 event-weighted supplier-bias comparison."""
import json
from collections import defaultdict
from pathlib import Path
from statistics import fmean


def audit(rows):
    groups=defaultdict(list)
    for r in rows:groups[r['decision_date']].append(r)
    def event_mae(name,subset):
        by=defaultdict(list)
        for r in subset:by[r['decision_date']].append(abs(r[name]-r['target']))
        return fmean(fmean(v) for v in by.values()) if by else None
    def improvement(subset):return event_mae('zero',subset)-event_mae('supplier_bias',subset)
    dates={d:improvement(g) for d,g in sorted(groups.items())}
    firms={t:improvement([r for r in rows if r['ticker']!=t]) for t in sorted({r['ticker'] for r in rows})}
    allpos=fmean(r['target']>0 for r in rows)
    return {'n_predictions':len(rows),'n_decisions':len(groups),'n_positive_bias_predictions':sum(r['supplier_bias']>0 for r in rows),
      'n_positive_actuals':sum(r['target']>0 for r in rows),'always_positive_accuracy':allpos,
      'event_weighted_consensus_mae':event_mae('zero',rows),'event_weighted_supplier_bias_mae':event_mae('supplier_bias',rows),
      'improvement':improvement(rows),'improvement_by_decision':dates,'leave_one_supplier_out_improvement':firms,
      'warning':'Previously inspected holdout; event dependencies, stale pre-Walmart consensus, six selected firms and 4 events limit generalization. Positive direction classification can be matched by an always-positive prediction.'}


def main():
    source=Path('output/supplier_forecast_holdout_2026_purged/results.json');r=json.loads(source.read_text());result=audit(r['predictions']);out=Path('output/supplier_forecast_holdout_2026_purged/bias_audit.json');out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
