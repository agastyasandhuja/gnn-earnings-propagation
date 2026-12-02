"""Extract reported quarterly net sales from original consolidated statements."""
import datetime as dt
from decimal import Decimal
import json
import re

from assemble_supplier_revenue_sources import ROOT, digest, read_json

CONTROL = ROOT / 'data/acquired/supplier_revenue_assembly_20261128/quarterly_release_bridge'
OUT = ROOT / 'output/supplier_quarterly_revenue_release_bridge_v2'
HEADING = re.compile(r'Consolidated\s+(?:Statements\s+of\s+(?:(?:\(Loss\)\s+)?Earnings(?:\s+and\s+Supplementary\s+Information)?|Income|Operations)|Income\s+Statements|Earnings\s+Information)', re.I)
QUARTER = re.compile(r'Three\s+Months\s+Ended|Quarter\s+Ended|FOURTH\s+QUARTER', re.I)
ANNUAL = re.compile(r'Twelve\s+Months|Fiscal\s+Year|For\s+the\s+Year|Fifty[- ](?:Two|Three)\s+Weeks', re.I)
SALES = re.compile(r'\bNet\s+sales\s*\$?\s*([0-9][0-9,]*(?:\.[0-9]+)?)', re.I)
DATE = re.compile(r'(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),?\s+(20\d{2})', re.I)


def extract(text, target):
    text = ' '.join(text.replace('\u200b', '').replace('\ufeff', '').split())
    headings = list(HEADING.finditer(text))
    candidates = []
    for i, heading in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        block = text[heading.start():min(end, heading.start() + 5000)]
        sales = SALES.search(block)
        if not sales:
            continue
        header = block[:sales.start()]
        quarter = QUARTER.search(header); annual = ANNUAL.search(header)
        unit_context = text[max(0, heading.start() - 200):heading.start()] + header
        if not quarter or 'million' not in unit_context.lower():
            continue
        if annual and annual.start() < quarter.start():
            continue
        if target['ticker'] == 'CAG' and re.search(r'YEAR\s+TO\s+DATE', header, re.I):
            continue
        dates = list(DATE.finditer(header))
        if not dates:
            continue
        month, day, year = dates[0].groups()
        quarter_end = dt.datetime.strptime(f'{month} {day} {year}', '%B %d %Y').date().isoformat()
        bridge = target.get('issuer_period_end', '')
        if (bridge and quarter_end != bridge) or (not bridge and quarter_end[:7] != target['vendor_period'][:7]):
            continue
        amount = Decimal(sales.group(1).replace(',', ''))
        if not amount.is_finite() or not 0 < amount < Decimal('1e9'):
            raise ValueError('Invalid quarter-sales amount')
        candidates.append(dict(issuer_period_end=quarter_end, original_revenue_usd=str(amount * 1_000_000),
                               units='USD_millions', source_number=sales.group(1),
                               source_context=text[max(0, heading.start() - 160):heading.start()] + block[:min(sales.end() + 70, 540)]))
    return candidates


def documents(target):
    result = []
    for hit in target['cached_release_candidates']:
        path = (ROOT / hit['path']).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError('Source path outside project')
        record = read_json(path)
        if hit['array_record_index'] is not None:
            record = record[hit['array_record_index']]
        if record.get('ticker') != target['ticker'] or record.get('reported_date') != target['reported_date']:
            raise ValueError('Original release identity mismatch')
        for item in record.get('releases', record.get('exhibits', [])):
            if item.get('text'):
                result.append(dict(text=item['text'], source_url=item.get('source_url', item.get('url')),
                                   path=str(path.relative_to(ROOT)), sha256=digest(path)))
    if target['ticker'] == 'CPB' and target['reported_date'] == '2021-09-01':
        path = CONTROL / 'CPB_2021-09-01.json'; record = read_json(path)
        result.append(dict(text=record['text'], source_url=record['source_url'],
                           path=str(path.relative_to(ROOT)), sha256=digest(path)))
    return result


def main():
    freeze = read_json(CONTROL / 'extraction_freeze_v2.json')
    for name, want in freeze['hashes'].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or digest(path) != want:
            raise ValueError('Frozen release extraction input changed')
    queue = read_json(ROOT / 'output/supplier_revenue_sources_v2/quarterly_release_recovery_queue.json')['targets']
    rows = []
    for target in queue:
        row = dict(target, analyst_accounting_scope_verified=False)
        if (target['ticker'], target['reported_date']) == ('CPB', '2025-09-03'):
            manual = read_json(CONTROL / 'manual_native_html_fact.json')
            row.update(manual, state='original_quarter_release_matched', label_known_by_date=target['reported_date'],
                       source_path=str((CONTROL / 'manual_native_html_fact.json').relative_to(ROOT)),
                       source_sha256=digest(CONTROL / 'manual_native_html_fact.json'))
        else:
            candidates = []
            for source in documents(target):
                for fact in extract(source['text'], target):
                    candidates.append(dict(fact, source_url=source['source_url'], source_path=source['path'],
                                           source_sha256=source['sha256']))
            identities = {(r['issuer_period_end'], r['original_revenue_usd']) for r in candidates}
            if len(identities) == 1:
                row.update(candidates[0], state='original_quarter_release_matched',
                           label_known_by_date=target['reported_date'], agreeing_candidates=len(candidates))
            else:
                row.update(state='no_unambiguous_quarter_statement' if not identities else 'conflicting_quarter_statements',
                           candidate_identities=sorted(identities))
        rows.append(row)
    from collections import Counter
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), rows=rows,
                  source_states=dict(Counter(r['state'] for r in rows)),
                  no_model_fitted=True, no_loss_scored=True, analyst_comparisons_approved=0)
    OUT.mkdir(exist_ok=False)
    (OUT / 'release_revenue_matches.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'rows'}, indent=2))


if __name__ == '__main__':
    main()
