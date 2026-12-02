"""Same filing-array validation with a separately bounded 200-archive catalog.

Source-only capacity variant for the frozen post-terminal recovery stage.
The original 20-archive validator remains unchanged.
"""
import datetime as dt
import re

MIN_DATE = dt.date(2009, 1, 1)
MAX_DATE = dt.date(2025, 12, 31)
KEYS = ('accessionNumber', 'filingDate', 'reportDate', 'form')


def historical_archives(cik, document):
    if not isinstance(document, dict) or not isinstance(document.get('filings'), dict):
        raise ValueError('Invalid submissions history object')
    if int(document.get('cik', -1)) != int(cik):
        raise ValueError('Submissions issuer mismatch')
    selected = []
    files = document['filings'].get('files', [])
    if not isinstance(files, list) or any(not isinstance(item, dict) for item in files):
        raise ValueError('Invalid submissions archive list')
    for item in files:
        name = item.get('name', '')
        if not re.fullmatch('CIK' + re.escape(cik) + r'-submissions-[0-9]{1,6}\.json', name):
            raise ValueError('Unexpected same-issuer archive filename')
        first = dt.date.fromisoformat(item.get('filingFrom', ''))
        last = dt.date.fromisoformat(item.get('filingTo', ''))
        if first > last:
            raise ValueError('Inverted archive coverage')
        if first <= MAX_DATE and last >= MIN_DATE:
            selected.append({'name': name, 'filingFrom': first.isoformat(), 'filingTo': last.isoformat()})
    if len(selected) > 200 or len({x['name'] for x in selected}) != len(selected):
        raise ValueError('Excessive or duplicate overlapping archive list')
    return sorted(selected, key=lambda x: x['name'])


def filing_rows(block):
    if not isinstance(block, dict) or any(not isinstance(block.get(key), list) for key in KEYS):
        raise ValueError('Missing submissions filing arrays')
    size = len(block['form'])
    if any(len(block[key]) != size for key in KEYS):
        raise ValueError('Conflicting submissions array lengths')
    out = []
    for i in range(size):
        form = block['form'][i]
        if form not in ('10-Q', '10-Q/A'):
            continue
        accession = block['accessionNumber'][i]
        filed = block['filingDate'][i]
        # Unknown report dates must survive extraction to mask stale features.
        if not isinstance(accession, str) or not isinstance(filed, str):
            raise ValueError('Invalid original report accession/date metadata')
        day = dt.date.fromisoformat(filed)
        if MIN_DATE <= day <= MAX_DATE:
            out.append({'accession': accession, 'filed': filed,
                        'report_date': block['reportDate'][i] or '', 'form': form})
    return out


def merge_filing_rows(blocks):
    rows = [r for block in blocks for r in filing_rows(block)]
    by_accession = {}
    for row in rows:
        key = row['accession']
        if key in by_accession and by_accession[key] != row:
            raise ValueError('Conflicting metadata for the same accession')
        by_accession[key] = row
    return sorted(by_accession.values(), key=lambda r: (r['filed'], r['accession']))
