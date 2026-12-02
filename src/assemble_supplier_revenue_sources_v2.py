"""Restore seven issuer-backed missing reports; preserve version 1 sources."""
import datetime as dt
import json

from assemble_supplier_revenue_sources import (
    ROOT, CONTROL, choose_targets, digest, original_revenue, read_csv, read_json,
)


def main():
    freeze = read_json(CONTROL / 'corrected_queue_freeze.json')
    for name, want in freeze['hashes'].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or digest(path) != want:
            raise ValueError('Corrected queue input changed')
    base = ROOT / 'data/ecosystems/staples/fundamentals'
    metadata = read_csv(base / 'supplier_actual_verification.csv') + read_csv(base / 'supplier_actual_verification_2026.csv')
    metadata += read_json(CONTROL / 'issuer_report_metadata_supplement.json')['rows']
    decisions = [r['decision_date'] for r in read_csv(base / 'walmart_operating_features.csv')]
    planned, retained = choose_targets(decisions, metadata)
    old = read_json(ROOT / 'output/supplier_revenue_sources_v1/source_matches.json')
    for name, want in old['source_hashes'].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or digest(path) != want:
            raise ValueError('Original matched source changed')
    prior = {(r['ticker'], r['period_end'][:7]): r for r in old['labels']}
    catalog = {r['ticker']: r for r in read_json(CONTROL / 'acquisition_results.json')['records']}
    labels = []
    for target in retained:
        key = target['ticker'], target['period_end'][:7]
        if key in prior:
            old_label = prior[key]
            if old_label['reported_date'] != target['reported_date']:
                raise ValueError('Unexpected change to reviewed report date')
            labels.append(dict(old_label, decision_date=target['decision_date']))
            continue
        source = catalog[target['ticker']]; cik = source['cik']
        document = read_json(ROOT / source['path'])
        history = read_json(ROOT / f'data/acquired/sec_graph_submissions_resolved_20261126/CIK{cik}_filings.json')['filings']
        block = read_json(ROOT / f'data/acquired/sec_graph_submissions_20261126/raw/CIK{cik}.json')['filings']['recent']
        rows = history + [dict(accession=a, filed=f, report_date=d, form=form)
                          for a, f, d, form in zip(block['accessionNumber'], block['filingDate'],
                                                 block['reportDate'], block['form'])]
        labels.append(original_revenue(target, rows, document['units']['USD']))
    calendar = read_json(CONTROL / 'calendar_completeness_source.json')['rows']
    earlier = []
    for target in planned:
        dates = sorted(r['date'] for r in calendar if r['act_symbol'] == target['ticker']
                       and 0 < (dt.date.fromisoformat(r['date']) - dt.date.fromisoformat(target['decision_date'])).days <= 120)
        if dates and (not target.get('reported_date') or dates[0] < target['reported_date']):
            earlier.append(dict(target, earlier_calendar_date=dates[0]))
    from collections import Counter
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                  customer_decisions=len(decisions), planned_supplier_decisions=len(planned),
                  retained_reports=len(retained), earlier_unresolved_calendar_candidates=earlier,
                  label_states=dict(Counter(r['state'] for r in labels)), labels=labels,
                  original_source_hashes=old['source_hashes'], no_model_fitted=True,
                  no_forecast_loss_scored=True, analyst_comparisons_approved=0,
                  qualification='Restored report dates cross-check the captured vendor calendar; not an exhaustive issuer-history or analyst-accounting certificate.')
    out = ROOT / 'output/supplier_revenue_sources_v2'
    out.mkdir(exist_ok=False)
    (out / 'target_queue.json').write_text(json.dumps(dict(planned=planned, retained=retained), indent=2) + '\n')
    (out / 'source_matches.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('labels', 'original_source_hashes')}, indent=2))


if __name__ == '__main__':
    main()
