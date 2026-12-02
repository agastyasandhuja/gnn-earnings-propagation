"""Compare preserved EPS signs to same-filing net income, without returns.

NetIncomeLoss is a diagnostic control, not always the EPS numerator. A match
does not certify EPS, and a disagreement is not an instruction to negate it.
"""
import argparse
import datetime as dt
import gzip
import hashlib
import json
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / 'data/acquired/sec_income_sign_controls_20261126'
REPORTS = ROOT / 'output/sec_reported_earnings_v1'
OUT = ROOT / 'output/sec_eps_income_sign_diagnostic_v2'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError('Invalid numeric fact')
    try:
        result = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError('Invalid numeric fact') from error
    if not result.is_finite():
        raise ValueError('Nonfinite fact')
    return result


def income_index(document):
    """Never combine another filing, restatement, dimension or duration."""
    facts = document.get('units', {}).get('USD', [])
    if not isinstance(facts, list):
        raise ValueError('Invalid USD series')
    result = {}
    for fact in facts:
        if not isinstance(fact, dict):
            raise ValueError('Invalid fact object')
        if fact.get('form') != '10-Q':
            continue
        key = tuple(fact.get(field) for field in ('accn', 'filed', 'start', 'end'))
        if any(not isinstance(value, str) for value in key):
            continue
        try:
            value = number(fact.get('val'))
        except ValueError:
            value = None
        result.setdefault(key, set()).add(value)
    return result


def _check_one_original(report, index):
    """An unusable intended report stays unusable; no stale fallback."""
    if report['status'] != 'usable':
        return {'status': 'original_eps_unusable', 'original_status': report['status']}
    accessions = report.get('accessions', [])
    if len(accessions) != 1:
        raise ValueError('Usable report must have one original accession')
    checks = {}
    for side in ('current', 'prior'):
        key = (accessions[0], report['filed'], report[side + '_start'], report[side + '_end'])
        values = index.get(key, set())
        if not values:
            checks[side] = {'status': 'missing_same_filing_period_income'}
        elif None in values or len(values) != 1:
            checks[side] = {'status': 'ambiguous_or_invalid_income'}
        else:
            income = next(iter(values))
            eps = number(report[side + '_eps'])
            if not eps:
                state = 'rounded_zero_eps'
            elif not income:
                state = 'zero_income_nonzero_eps'
            else:
                state = 'same_sign' if (eps > 0) == (income > 0) else 'opposite_sign'
            checks[side] = dict(status=state, income=str(income), eps=str(eps))
    states = {item['status'] for item in checks.values()}
    if 'opposite_sign' in states:
        status = 'income_sign_discordant'
    elif states == {'same_sign'}:
        status = 'income_sign_concordant'
    else:
        status = 'income_sign_not_established'
    return dict(status=status, comparisons=checks)


def check_report(report, index):
    """Require concordance for every equally early original, never pick one."""
    if report['status'] != 'usable':
        return _check_one_original(report, index)
    accessions = report.get('accessions', [])
    if not accessions or any(not isinstance(a, str) for a in accessions) or len(accessions) != len(set(accessions)):
        raise ValueError('Missing or duplicate original accessions')
    if len(accessions) == 1:
        return _check_one_original(report, index)
    checks = {a: _check_one_original(dict(report, accessions=[a]), index) for a in accessions}
    statuses = {r['status'] for r in checks.values()}
    if 'income_sign_discordant' in statuses:
        status = 'income_sign_discordant'
    elif statuses == {'income_sign_concordant'}:
        status = 'income_sign_concordant'
    else:
        status = 'income_sign_not_established'
    return dict(status=status, comparisons_by_original=checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', action='store_true', help='Diagnostic snapshot only; never a complete-source claim')
    args = parser.parse_args()
    plan = json.loads((SOURCES / 'plan.json').read_text())
    raw = (SOURCES / 'acquisition_journal.jsonl').read_bytes()
    if raw and not raw.endswith(b'\n'):
        if not args.prefix:
            raise ValueError('Incomplete journal record')
        raw = raw[:raw.rfind(b'\n') + 1]
    records = {}
    for line in raw.splitlines():
        record = json.loads(line)
        cik = record['cik']
        if cik not in plan['ciks'] or cik in records or record['tag'] != 'NetIncomeLoss':
            raise ValueError('Unexpected/duplicate source record')
        records[cik] = record
    if not args.prefix and set(records) != set(plan['ciks']):
        raise ValueError('Full source inventory not complete')
    manifest = json.loads((REPORTS / 'manifest.json').read_text())
    if (sha(REPORTS / 'reports.jsonl.gz') != manifest['reports_sha256'] or
            sha(REPORTS / 'manifest.json') != plan['context_sha256'][str((REPORTS / 'manifest.json').relative_to(ROOT))]):
        raise ValueError('Original report bytes changed')
    indexes = {}
    for cik, record in records.items():
        if record['status'] != 'acquired':
            continue
        expected = SOURCES / 'concepts' / f'CIK{cik}_NetIncomeLoss.json'
        if record['path'] != str(expected.relative_to(ROOT)) or expected.stat().st_size > 2 * 1024**2 or sha(expected) != record['sha256']:
            raise ValueError('Source payload/path mismatch')
        doc = json.loads(expected.read_text())
        if int(doc.get('cik', -1)) != int(cik) or doc.get('taxonomy') != 'us-gaap' or doc.get('tag') != 'NetIncomeLoss':
            raise ValueError('Source identity mismatch')
        indexes[cik] = income_index(doc)
    destination = OUT if not args.prefix else OUT.with_name(f'{OUT.name}_prefix_{len(records):06d}')
    destination.mkdir(exist_ok=False)
    counts = Counter()
    conflict_ciks = set()
    count = 0
    with gzip.open(REPORTS / 'reports.jsonl.gz', 'rt') as source, gzip.open(destination / 'report_diagnostics.jsonl.gz', 'wt') as target:
        for line in source:
            report = json.loads(line)
            cik = report['cik']
            if args.prefix and cik not in records:
                continue
            if report['status'] != 'usable':
                result = check_report(report, {})
            elif cik not in records:
                result = {'status': 'income_source_not_collected'}
            elif cik not in indexes:
                result = {'status': 'income_source_' + records[cik]['status']}
            else:
                result = check_report(report, indexes[cik])
            row = dict(cik=cik, period_end=report['period_end'], filed=report['filed'],
                       accessions=report['accessions'], **result)
            counts[row['status']] += 1
            count += 1
            if row['status'] == 'income_sign_discordant':
                conflict_ciks.add(cik)
            target.write(json.dumps(row, allow_nan=False) + '\n')
    if not args.prefix and count != manifest['report_count']:
        raise ValueError('Report count mismatch')
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), prefix_only=args.prefix,
                  source_records=len(records), planned_issuers=len(plan['ciks']), report_count=count,
                  report_states=dict(counts), discordant_ciks=sorted(conflict_ciks),
                  report_source_sha256=manifest['reports_sha256'], source_plan_sha256=sha(SOURCES / 'plan.json'),
                  journal_prefix_sha256=hashlib.sha256(raw).hexdigest(), implementation_sha256=sha(Path(__file__)),
                  diagnostic_sha256=sha(destination / 'report_diagnostics.jsonl.gz'), strategy_payoffs_scored=False,
                  scope='Income sign concordance is a diagnostic, not EPS numerator validation or an automated correction. No returns/ranks/trading results read.')
    (destination / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
