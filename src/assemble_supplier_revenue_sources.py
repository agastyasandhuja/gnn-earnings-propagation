"""Fixed report selection and original-quarter revenue matching; no fitting."""
import csv
import datetime as dt
from decimal import Decimal
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / 'data/acquired/supplier_revenue_assembly_20261128'
OUT = ROOT / 'output/supplier_revenue_sources_v1'
SUPPLIERS = ('CAG', 'CPB', 'GIS', 'KHC', 'KMB', 'PG')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    if path.stat().st_size > 8_000_000:
        raise ValueError('Oversized source JSON')
    return json.loads(path.read_text())


def read_csv(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def choose_targets(decisions, metadata):
    reports = {}
    for r in metadata:
        if r['ticker'] not in SUPPLIERS:
            continue
        key = r['ticker'], r['period_end'][:7]
        day = dt.date.fromisoformat(r['reported_date'])
        if key in reports and reports[key]['reported_date'] != day.isoformat():
            raise ValueError('Conflicting issuer report dates')
        if key in reports:
            raise ValueError('Duplicate consolidated report identity')
        reports[key] = {k: r.get(k, '') for k in ['ticker', 'period_end', 'reported_date',
                       'issuer_period_end', 'release_date_verified', 'source_url']}
    planned = []
    for decision in sorted(decisions):
        cutoff = dt.date.fromisoformat(decision)
        for ticker in SUPPLIERS:
            candidates = [r for r in reports.values() if r['ticker'] == ticker
                          and 0 < (dt.date.fromisoformat(r['reported_date']) - cutoff).days <= 120]
            if not candidates:
                planned.append(dict(decision_date=decision, ticker=ticker, state='no_metadata_report_within_120_days'))
                continue
            first = min(candidates, key=lambda r: (r['reported_date'], r['period_end']))
            if sum(r['reported_date'] == first['reported_date'] for r in candidates) != 1:
                raise ValueError('Multiple fiscal identities on first report date')
            planned.append(dict(first, decision_date=decision, state='selected_before_source_quality'))
    latest = {}
    for r in planned:
        if 'period_end' in r:
            key = r['ticker'], r['period_end'][:7]
            latest[key] = max(latest.get(key, ''), r['decision_date'])
    retained = []
    for r in planned:
        if 'period_end' in r:
            if r['decision_date'] == latest[(r['ticker'], r['period_end'][:7])]:
                retained.append(r)
            else:
                r['state'] = 'superseded_by_later_customer_decision'
    return planned, retained


def original_revenue(target, filings, facts):
    result = dict(target, revenue_unit='USD', analyst_accounting_scope_verified=False)
    if target['release_date_verified'].lower() != 'true':
        return dict(result, state='unverified_report_date')
    bridge = target.get('issuer_period_end', '')
    ends = {r['report_date'] for r in filings if r['form'] == '10-Q'
            and (r['report_date'] == bridge if bridge else r['report_date'][:7] == target['period_end'][:7])}
    if len(ends) != 1:
        return dict(result, state='missing_or_ambiguous_original_quarter_metadata', candidate_issuer_period_ends=sorted(ends))
    end = ends.pop()
    first = min((r for r in filings if r['form'] == '10-Q' and r['report_date'] == end),
                key=lambda r: (r['filed'], r['accession']))
    result.update(issuer_period_end=end, original_accession=first['accession'], original_filing_date=first['filed'])
    candidates = [f for f in facts if f.get('form') == '10-Q' and f.get('accn') == first['accession']
                  and f.get('end') == end and f.get('filed') == first['filed'] and f.get('start')
                  and 60 <= (dt.date.fromisoformat(f['end']) - dt.date.fromisoformat(f['start'])).days <= 110]
    if not candidates:
        return dict(result, state='no_standalone_fact_in_first_original_filing')
    identities = {(f['start'], str(f['val'])) for f in candidates}
    if len(identities) != 1:
        return dict(result, state='conflicting_original_quarter_facts')
    start, value = identities.pop()
    amount = Decimal(value)
    if not amount.is_finite() or amount <= 0 or amount > Decimal('1e15'):
        raise ValueError('Invalid revenue source amount')
    result.update(state='original_quarter_XBRL_matched', quarter_start=start, original_revenue_usd=str(amount),
                  label_known_by_date=max(target['reported_date'], first['filed']),
                  matching_source_fact_count=len(candidates))
    return result


def main():
    plan = read_json(CONTROL / 'source_plan.json')
    for name, expected in plan['hashes'].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or digest(path) != expected:
            raise ValueError('Frozen source plan changed')
    base = ROOT / 'data/ecosystems/staples/fundamentals'
    # Consolidated verification files supersede their archived component copies.
    metadata = read_csv(base / 'supplier_actual_verification.csv') + read_csv(base / 'supplier_actual_verification_2026.csv')
    dates = [r['decision_date'] for r in read_csv(base / 'walmart_operating_features.csv')]
    if len(dates) != len(set(dates)):
        raise ValueError('Duplicate customer decisions')
    planned, retained = choose_targets(dates, metadata)
    OUT.mkdir(exist_ok=False)
    (OUT / 'target_queue.json').write_text(json.dumps(dict(planned=planned, retained=retained), indent=2) + '\n')
    acquisition = read_json(CONTROL / 'acquisition_results.json')
    catalog = {r['ticker']: r for r in acquisition['records']}
    filings = {}; facts = {}; provenance = {}
    for issuer in plan['issuers']:
        ticker = issuer['ticker']; cik = issuer['cik']
        state = catalog[ticker]
        if state['state'] != 'acquired':
            raise ValueError('Incomplete revenue concept acquisition')
        source = (ROOT / state['path']).resolve()
        if not source.is_relative_to(ROOT) or digest(source) != state['sha256']:
            raise ValueError('Revenue source hash mismatch')
        document = read_json(source)
        if int(document['cik']) != int(cik) or document['tag'] != issuer['tag']:
            raise ValueError('Revenue issuer/concept mismatch')
        facts[ticker] = document['units']['USD']
        historical = ROOT / f'data/acquired/sec_graph_submissions_resolved_20261126/CIK{cik}_filings.json'
        recent = ROOT / f'data/acquired/sec_graph_submissions_20261126/raw/CIK{cik}.json'
        old = read_json(historical); raw = read_json(recent)
        if int(old['cik']) != int(cik) or int(raw['cik']) != int(cik):
            raise ValueError('Filing metadata issuer mismatch')
        all_rows = list(old['filings']); block = raw['filings']['recent']
        keys = ['accessionNumber', 'filingDate', 'reportDate', 'form']
        if len({len(block[k]) for k in keys}) != 1:
            raise ValueError('Conflicting filing metadata array lengths')
        all_rows += [dict(accession=a, filed=f, report_date=r, form=form)
                     for a, f, r, form in zip(*(block[k] for k in keys)) if form in ('10-Q', '10-Q/A')]
        merged = {}
        for r in all_rows:
            if r['accession'] in merged and merged[r['accession']] != r:
                raise ValueError('Conflicting metadata for original accession')
            merged[r['accession']] = r
        filings[ticker] = list(merged.values())
        for f in (source, historical, recent):
            provenance[str(f.relative_to(ROOT))] = digest(f)
    labels = [original_revenue(r, filings[r['ticker']], facts[r['ticker']]) for r in retained]
    from collections import Counter
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), customer_decisions=len(dates),
                  planned_supplier_decisions=len(planned), deduplicated_intended_reports=len(retained),
                  label_states=dict(Counter(r['state'] for r in labels)),
                  original_matched_by_supplier=dict(Counter(r['ticker'] for r in labels if r['state'] == 'original_quarter_XBRL_matched')),
                  labels=labels, source_hashes=provenance, new_model_fitted=False,
                  revenue_loss_scored=False, analyst_comparisons_approved=0,
                  limitation='Original XBRL identity is not analyst-scope certification; unsupported quarterly releases and fiscal mappings remain explicit.')
    (OUT / 'source_matches.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('labels', 'source_hashes')}, indent=2))


if __name__ == '__main__':
    main()
