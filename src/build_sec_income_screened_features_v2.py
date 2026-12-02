"""Apply the pre-payoff conservative income/alternate-concept screen.

Preserve every original stock key and original artifact. Read no returns.
"""
import datetime as dt
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from diagnose_sec_eps_income_signs_v2 import check_report, income_index, number

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/acquired/sec_income_sign_controls_20261126'
BASE = ROOT / 'output/sec_stock_earnings_features_v1'
REPORTS = ROOT / 'output/sec_reported_earnings_v1'
DIAGNOSTIC = ROOT / 'output/sec_eps_income_sign_diagnostic_v2'
OUT = ROOT / 'output/sec_stock_earnings_income_screen_v1'
TAGS = ('EarningsPerShareDiluted', 'EarningsPerShareBasicAndDiluted')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def alternate_index(doc):
    values = doc.get('units', {}).get('USD/shares', [])
    if not isinstance(values, list):
        raise ValueError('Invalid alternate EPS unit series')
    result = {}
    for row in values:
        if row.get('form') != '10-Q':
            continue
        key = tuple(row.get(field) for field in ('accn', 'filed', 'start', 'end'))
        if any(not isinstance(value, str) for value in key):
            continue
        try:
            value = number(row.get('val'))
        except ValueError:
            value = None
        result.setdefault(key, set()).add(value)
    return result


def alternate_concordant(report, index):
    for accession in report['accessions']:
        for side in ('current', 'prior'):
            key = (accession, report['filed'], report[side + '_start'], report[side + '_end'])
            values = index.get(key, set())
            if values and values != {number(report[side + '_eps'])}:
                return False
    return True


def mask_feature(feature, accepted):
    result = dict(feature)
    if feature['status'] == 'usable' and not accepted:
        result['status'] = 'unsupported_income_or_alternate_eps_screen'
        result.pop('growth', None)
        result.pop('decimal_growth', None)
    return result


def main():
    freeze_path = SOURCE / 'screen_multiple_originals_correction_pre_payoff_freeze.json'
    freeze = json.loads(freeze_path.read_text())
    for name, digest in freeze['hashes'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Pre-payoff screened implementation/context changed: ' + name)
    status = json.loads((SOURCE / 'acquisition_status.json').read_text())
    if status['state'] not in ('completed', 'completed_with_source_errors') or status['completed_jobs'] != 4182:
        raise ValueError('Complete income-control inventory required')
    terminal = json.loads((SOURCE / 'terminal_execution_verification.json').read_text())
    if terminal.get('exit_code') != 0 or terminal['journal_sha256'] != sha(SOURCE / 'acquisition_journal.jsonl'):
        raise ValueError('Actual source terminal execution not attested')
    diagnostic = json.loads((DIAGNOSTIC / 'manifest.json').read_text())
    if diagnostic['prefix_only'] or diagnostic['source_records'] != 4182:
        raise ValueError('Full diagnostic required')
    if diagnostic['journal_prefix_sha256'] != sha(SOURCE / 'acquisition_journal.jsonl'):
        raise ValueError('Diagnostic source inventory changed')
    base_manifest = json.loads((BASE / 'manifest.json').read_text())
    if sha(BASE / 'stock_features.jsonl.gz') != base_manifest['features_sha256']:
        raise ValueError('Original features changed')
    old_audit = json.loads((BASE / 'independent_stock_feature_audit.json').read_text())
    if old_audit.get('passed') is not True:
        raise ValueError('Original independent stock audit required')
    for name, digest in old_audit['hashes'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Original audited context changed')
    report_manifest = json.loads((REPORTS / 'manifest.json').read_text())
    if sha(REPORTS / 'reports.jsonl.gz') != report_manifest['reports_sha256']:
        raise ValueError('Original report content changed')
    records = {r['cik']: r for r in map(json.loads, (SOURCE / 'acquisition_journal.jsonl').read_text().splitlines())}
    if len(records) != 4182:
        raise ValueError('Incomplete control inventory')
    eps_records = {}
    for directory in ('sec_graph_earnings_20261126', 'sec_earnings_industry_controls_20261126'):
        for line in (ROOT / 'data/acquired' / directory / 'acquisition_journal.jsonl').read_text().splitlines():
            record = json.loads(line)
            key = record['cik'], record['tag']
            if key in eps_records:
                raise ValueError('Duplicate original concept source')
            eps_records[key] = record
    income_cache = {}
    alternate_cache = {}
    accepted = set()
    report_counts = Counter()
    with gzip.open(REPORTS / 'reports.jsonl.gz', 'rt') as source:
        for line in source:
            report = json.loads(line)
            if report['status'] != 'usable':
                continue
            cik = report['cik']
            control = records[cik]
            if cik not in income_cache:
                if control['status'] == 'acquired':
                    path = SOURCE / 'concepts' / f'CIK{cik}_NetIncomeLoss.json'
                    if sha(path) != control['sha256']:
                        raise ValueError('Changed income source')
                    doc = json.loads(path.read_text())
                    if int(doc['cik']) != int(cik) or doc['tag'] != 'NetIncomeLoss' or doc['taxonomy'] != 'us-gaap':
                        raise ValueError('Income source identity mismatch')
                    income_cache[cik] = income_index(doc)
                else:
                    income_cache[cik] = None
            index = income_cache[cik]
            if index is None or check_report(report, index)['status'] != 'income_sign_concordant':
                report_counts['unsupported_income_sign'] += 1
                continue
            other = TAGS[1] if report['concept'] == TAGS[0] else TAGS[0]
            key = cik, other
            if key not in alternate_cache:
                record = eps_records[key]
                if record['status'] == 'concept_absent' and record.get('http_status') == 404:
                    alternate_cache[key] = {}
                elif record['status'] == 'acquired':
                    path = ROOT / record['path']
                    if sha(path) != record['sha256']:
                        raise ValueError('Changed alternate EPS source')
                    doc = json.loads(path.read_text())
                    if int(doc['cik']) != int(cik) or doc['tag'] != other or doc['taxonomy'] != 'us-gaap':
                        raise ValueError('Alternate source identity mismatch')
                    alternate_cache[key] = alternate_index(doc)
                else:
                    raise ValueError('Original usable report has unresolved alternate concept')
            if not alternate_concordant(report, alternate_cache[key]):
                report_counts['competing_alternate_eps'] += 1
                continue
            identity = cik, report['period_end'], report['filed'], tuple(report['accessions'])
            if identity in accepted:
                raise ValueError('Duplicate report identity')
            accepted.add(identity)
            report_counts['accepted'] += 1
    OUT.mkdir(exist_ok=False)
    counts = Counter()
    count = 0
    with gzip.open(BASE / 'stock_features.jsonl.gz', 'rt') as source, gzip.open(OUT / 'stock_features.jsonl.gz', 'wt') as target:
        for line in source:
            feature = json.loads(line)
            key = (feature.get('cik'), feature.get('report_period_end'), feature.get('filed'), tuple(feature.get('accessions', [])))
            row = mask_feature(feature, key in accepted)
            counts[row['status']] += 1
            count += 1
            target.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
    if count != base_manifest['stock_month_rows']:
        raise ValueError('Original stock key count changed')
    inputs = [Path(__file__), freeze_path, SOURCE / 'plan.json', SOURCE / 'acquisition_journal.jsonl',
              SOURCE / 'terminal_execution_verification.json', DIAGNOSTIC / 'manifest.json',
              BASE / 'manifest.json', BASE / 'independent_stock_feature_audit.json', REPORTS / 'manifest.json']
    result = dict(screen_implementation='v2_all_matching_originals', stock_month_rows=count, status_counts=dict(counts), report_screen_counts=dict(report_counts),
                  features_sha256=sha(OUT / 'stock_features.jsonl.gz'), payoffs_scored=False,
                  hashes={str(p.relative_to(ROOT)): sha(p) for p in inputs},
                  scope='Conservative pre-payoff income/alternate-EPS concordance screen; unchanged accepted EPS values, keys, original as-of selections and identity. Not financial-statement semantic certification.')
    (OUT / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
