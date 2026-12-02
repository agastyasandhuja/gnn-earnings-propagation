"""Independently verify the conservative raw-control overlay on audited keys.

Imports no production EPS, income, identity, selection or masking helper.
"""
import datetime as dt
import gzip
import hashlib
import itertools
import json
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/acquired/sec_income_sign_controls_20261126'
BASE = ROOT / 'output/sec_stock_earnings_features_v1'
REPORTS = ROOT / 'output/sec_reported_earnings_v1'
OUT = ROOT / 'output/sec_stock_earnings_income_screen_v1'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def decimal(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def period_values(document, unit, accession, filed, start, end):
    rows = document.get('units', {}).get(unit, [])
    if not isinstance(rows, list):
        raise ValueError('Malformed source series')
    values = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('Malformed source fact')
        if (row.get('form'), row.get('accn'), row.get('filed'), row.get('start'), row.get('end')) == ('10-Q', accession, filed, start, end):
            values.add(decimal(row.get('val')))
    return values


def independently_accept(report, income, alternate):
    if report['status'] != 'usable' or income is None:
        return False
    if not report['accessions'] or len(report['accessions']) != len(set(report['accessions'])):
        raise ValueError('Missing or duplicate original report accessions')
    for accession in report['accessions']:
        for side in ('current', 'prior'):
            eps = decimal(report[side + '_eps'])
            if eps is None or eps == 0:
                return False
            args = (accession, report['filed'], report[side + '_start'], report[side + '_end'])
            values = period_values(income, 'USD', *args)
            if len(values) != 1 or None in values:
                return False
            value = next(iter(values))
            if value == 0 or (value.is_signed() != eps.is_signed()):
                return False
            other = period_values(alternate, 'USD/shares', *args)
            if any(candidate is None or candidate != eps for candidate in other):
                return False
    return True


def verify_audit(path):
    doc = json.loads(path.read_text())
    if doc.get('passed') is not True:
        raise ValueError('Original independent audit not passed')
    for name, expected in doc.get('hashes', {}).items():
        if digest(ROOT / name) != expected:
            raise ValueError('Changed audited dependency: ' + name)
    return doc


def main():
    result_path = OUT / 'independent_stock_feature_audit.json'
    if result_path.exists():
        raise ValueError('Preserve prior independent screen audit')
    freeze = SOURCE / 'screen_multiple_originals_correction_pre_payoff_freeze.json'
    for name, expected in json.loads(freeze.read_text())['hashes'].items():
        if digest(ROOT / name) != expected:
            raise ValueError('Changed pre-payoff screen implementation/context')
    verify_audit(BASE / 'independent_stock_feature_audit.json')
    manifest = json.loads((OUT / 'manifest.json').read_text())
    for name, expected in manifest['hashes'].items():
        if digest(ROOT / name) != expected:
            raise ValueError('Changed screened input')
    for directory, payload, key in ((BASE, 'stock_features.jsonl.gz', 'features_sha256'),
                                    (OUT, 'stock_features.jsonl.gz', 'features_sha256'),
                                    (REPORTS, 'reports.jsonl.gz', 'reports_sha256')):
        info = json.loads((directory / 'manifest.json').read_text())
        if digest(directory / payload) != info[key]:
            raise ValueError('Changed audited/generated payload')
    plan = json.loads((SOURCE / 'plan.json').read_text())
    terminal = json.loads((SOURCE / 'terminal_execution_verification.json').read_text())
    journal = SOURCE / 'acquisition_journal.jsonl'
    raw = journal.read_bytes()
    if not raw.endswith(b'\n') or digest(journal) != terminal['journal_sha256'] or terminal.get('exit_code') != 0:
        raise ValueError('Income source job not verified terminal')
    records = {}
    for line in raw.splitlines():
        row = json.loads(line)
        cik = row['cik']
        if cik in records or cik not in plan['ciks'] or row['tag'] != 'NetIncomeLoss':
            raise ValueError('Unplanned/duplicate control record')
        if row['status'] == 'concept_absent' and row.get('http_status') != 404:
            raise ValueError('Absent source lacks 404')
        if row['status'] not in ('acquired', 'concept_absent', 'source_error'):
            raise ValueError('Unresolved control source state')
        records[cik] = row
    if set(records) != set(plan['ciks']) or len(records) != 4182:
        raise ValueError('Incomplete issuer inventory')
    eps_records = {}
    for name in ('sec_graph_earnings_20261126', 'sec_earnings_industry_controls_20261126'):
        for line in (ROOT / 'data/acquired' / name / 'acquisition_journal.jsonl').read_text().splitlines():
            row = json.loads(line)
            key = row['cik'], row['tag']
            if key in eps_records:
                raise ValueError('Duplicate original EPS request')
            eps_records[key] = row
    documents = {}

    def document(cik, tag, record):
        key = cik, tag
        if key in documents:
            return documents[key]
        if record['status'] != 'acquired':
            if record['status'] == 'concept_absent' and record.get('http_status') == 404:
                documents[key] = {'units': {}}
            else:
                documents[key] = None
            return documents[key]
        path = ROOT / record['path']
        if path.stat().st_size > 2 * 1024**2 or digest(path) != record['sha256']:
            raise ValueError('Changed source response')
        doc = json.loads(path.read_text())
        if int(doc['cik']) != int(cik) or doc['tag'] != tag or doc['taxonomy'] != 'us-gaap':
            raise ValueError('Source identity mismatch')
        documents[key] = doc
        return doc

    accepted = set()
    report_count = 0
    with gzip.open(REPORTS / 'reports.jsonl.gz', 'rt') as stream:
        for line in stream:
            row = json.loads(line)
            report_count += 1
            if row['status'] != 'usable':
                continue
            cik = row['cik']
            income = document(cik, 'NetIncomeLoss', records[cik])
            other = 'EarningsPerShareBasicAndDiluted' if row['concept'] == 'EarningsPerShareDiluted' else 'EarningsPerShareDiluted'
            alternate = document(cik, other, eps_records[cik, other])
            if alternate is None:
                raise ValueError('Unresolved alternate source behind an original usable report')
            if independently_accept(row, income, alternate):
                key = (cik, row['period_end'], row['filed'], tuple(row['accessions']))
                if key in accepted:
                    raise ValueError('Duplicate report identity')
                accepted.add(key)
    if report_count != json.loads((REPORTS / 'manifest.json').read_text())['report_count']:
        raise ValueError('Original report coverage changed')
    counts = Counter()
    total = changed = 0
    with gzip.open(BASE / 'stock_features.jsonl.gz', 'rt') as old, gzip.open(OUT / 'stock_features.jsonl.gz', 'rt') as new:
        for before, after in itertools.zip_longest(old, new):
            if before is None or after is None:
                raise ValueError('Screen added or removed stock keys')
            original, actual = json.loads(before), json.loads(after)
            identity = (original.get('cik'), original.get('report_period_end'), original.get('filed'), tuple(original.get('accessions', [])))
            expected = dict(original)
            if original['status'] == 'usable' and identity not in accepted:
                expected = {k: v for k, v in original.items() if k not in ('growth', 'decimal_growth')}
                expected['status'] = 'unsupported_income_or_alternate_eps_screen'
                changed += 1
            if actual != expected:
                raise ValueError('Incorrect mask, changed accepted value/evidence, or stale substitution')
            total += 1
            counts[actual['status']] += 1
    if total != manifest['stock_month_rows'] or dict(counts) != manifest['status_counts']:
        raise ValueError('Incomplete screened inventory')
    files = [Path(__file__), freeze, BASE / 'independent_stock_feature_audit.json', BASE / 'manifest.json',
             REPORTS / 'manifest.json', OUT / 'manifest.json', SOURCE / 'plan.json', journal,
             SOURCE / 'terminal_execution_verification.json']
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), passed=True,
                  stock_month_rows_verified=total, usable_stock_months_verified=counts['usable'],
                  masked_original_usable_features=changed, accepted_original_reports=len(accepted),
                  status_counts=dict(counts), hashes={str(p.relative_to(ROOT)): digest(p) for p in files},
                  payoffs_scored=False, scope='Independent raw same-filing income/alternate-EPS screen and exact overlay on previously audited stock keys, values, selection and identity. Conservative concordance only; not proof of original financial-statement semantic accuracy.')
    result_path.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
