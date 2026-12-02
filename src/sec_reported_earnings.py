"""Dated same-filing GAAP EPS growth with explicit unsupported intended reports."""
import bisect
import datetime as dt
import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation

TAGS = ('EarningsPerShareDiluted', 'EarningsPerShareBasicAndDiluted')
MIN_DATE = dt.date(2009, 1, 1)
MAX_DATE = dt.date(2025, 12, 31)


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        result = Decimal(str(value))
        return result if result.is_finite() else None
    except InvalidOperation:
        return None


def date(value):
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def availability(filed, sessions):
    """Second actual market session strictly after the filed calendar date."""
    index = bisect.bisect_right(sessions, filed)
    return sessions[index + 1] if index + 1 < len(sessions) else None


def bounded_growth(current, prior):
    current, prior = number(current), number(prior)
    if current is None or prior is None:
        return None
    denominator = abs(current) + abs(prior)
    return (current - prior) / denominator if denominator > 0 else None


def quarter_facts(document):
    """Preserve values and economic periods; never use fy/fp/frame as dates."""
    out = defaultdict(list)
    for row in document.get('units', {}).get('USD/shares', []):
        if row.get('form') != '10-Q':
            continue
        start, end, filed = (date(row.get(k)) for k in ('start', 'end', 'filed'))
        accession = row.get('accn', '')
        if start is None or end is None or filed is None or not re.fullmatch(r'[0-9]{10}-[0-9]{2}-[0-9]{6}', accession):
            continue
        if 60 <= (end - start).days + 1 <= 120:
            out[accession].append({'start': start, 'end': end, 'filed': filed,
                                   'value': number(row.get('val'))})
    return out


def pair_for_concept(facts, report_end, filed):
    """Missing pairs permit tag fallback; conflicting/undefined pairs do not."""
    current = [r for r in facts if r['end'] == report_end]
    if not current:
        return {'status': 'missing_current_eps', 'fallback_allowed': True}
    if any(r['filed'] != filed for r in current):
        return {'status': 'publication_date_conflict', 'fallback_allowed': False}
    current_keys = {(r['start'], r['end'], r['value']) for r in current}
    if len(current_keys) != 1 or next(iter(current_keys))[2] is None:
        return {'status': 'ambiguous_current_period_or_value', 'fallback_allowed': False}
    current_start, _, current_value = next(iter(current_keys))
    duration = (report_end - current_start).days + 1
    prior = [r for r in facts if 351 <= (report_end - r['end']).days <= 379
             and abs(((r['end'] - r['start']).days + 1) - duration) <= 14]
    if not prior:
        return {'status': 'missing_comparative_eps', 'fallback_allowed': True}
    if any(r['filed'] != filed for r in prior):
        return {'status': 'comparative_publication_date_conflict', 'fallback_allowed': False}
    prior_keys = {(r['start'], r['end'], r['value']) for r in prior}
    if len(prior_keys) != 1 or next(iter(prior_keys))[2] is None:
        return {'status': 'ambiguous_comparative_period_or_value', 'fallback_allowed': False}
    prior_start, prior_end, prior_value = next(iter(prior_keys))
    growth = bounded_growth(str(current_value), str(prior_value))
    common = {'current_start': current_start.isoformat(), 'current_end': report_end.isoformat(),
              'current_eps': str(current_value), 'prior_start': prior_start.isoformat(),
              'prior_end': prior_end.isoformat(), 'prior_eps': str(prior_value),
              'fallback_allowed': False}
    if growth is None:
        return {**common, 'status': 'zero_pair_undefined_growth'}
    assert -1 <= growth <= 1
    return {**common, 'status': 'usable', 'decimal_growth': str(growth), 'growth': float(growth)}


def accession_pair(by_tag, accession, report_end, filed):
    facts = [r for tag in TAGS for r in by_tag[tag].get(accession, [])]
    if not facts:
        return {'status': 'missing_current_and_comparative_eps'}
    if max(r['end'] for r in facts) != report_end:
        return {'status': 'current_quarter_end_differs_from_submission'}
    if not 0 <= (filed - report_end).days <= 120:
        return {'status': 'report_filing_delay_outside_bound'}
    for tag in TAGS:
        result = pair_for_concept(by_tag[tag].get(accession, []), report_end, filed)
        if result['status'] == 'usable' or not result['fallback_allowed']:
            return {**result, 'concept': tag}
    return {'status': 'missing_valid_same_accession_pair'}


def build_reports(cik, documents, filings, sessions):
    """Both concepts must be acquired or confirmed absent, not still pending.

    documents[tag] is its validated SEC document, or None for a documented 404.
    filings contains the complete original submissions history for this CIK.
    Unsupported intended reports remain in the returned series.
    """
    if set(documents) != set(TAGS):
        raise ValueError('Both concept acquisition states must be resolved')
    if sessions != sorted(set(sessions)):
        raise ValueError('Calendar must be sorted unique actual sessions')
    by_tag = {}
    for tag in TAGS:
        doc = documents[tag]
        if doc is None:
            by_tag[tag] = defaultdict(list)
            continue
        if int(doc.get('cik', -1)) != int(cik) or doc.get('tag') != tag or doc.get('taxonomy') != 'us-gaap':
            raise ValueError('Concept issuer/tag mismatch')
        by_tag[tag] = quarter_facts(doc)
    periods = defaultdict(list); unknown_period = []
    for item in filings:
        if item.get('form') != '10-Q':
            continue
        filed = date(item.get('filed')); end = date(item.get('report_date'))
        accession = item.get('accession', '')
        if filed is None or not MIN_DATE <= filed <= MAX_DATE:
            continue
        if not re.fullmatch(r'[0-9]{10}-[0-9]{2}-[0-9]{6}', accession):
            end = None
        available = availability(filed.isoformat(), sessions)
        if end is None or end > filed:
            unknown_period.append({'cik': cik, 'filed': filed.isoformat(), 'available_date': available,
                                    'accessions': [accession], 'period_end': None,
                                    'status': 'unverified_report_period_metadata'})
        else:
            periods[end].append((filed, accession))
    reports = list(unknown_period)
    for end, items in sorted(periods.items()):
        first = min(filed for filed, _ in items)
        accessions = sorted({accn for filed, accn in items if filed == first})
        results = [accession_pair(by_tag, accn, end, first) for accn in accessions]
        # A duplicate same-day original is allowed only with identical evidence.
        canonical = {repr(sorted(r.items())) for r in results}
        result = results[0] if len(canonical) == 1 else {'status': 'conflicting_earliest_original_accessions'}
        reports.append({'cik': cik, 'period_end': end.isoformat(), 'filed': first.isoformat(),
                        'available_date': availability(first.isoformat(), sessions),
                        'accessions': accessions, **result})
    return sorted(reports, key=lambda r: (r['filed'], r['period_end'] or '', r['accessions']))


def latest_asof(reports, asof):
    """Return intended report and status; never hide a newer unsupported report."""
    if len({r['cik'] for r in reports}) > 1:
        raise ValueError('As-of selection requires one historical issuer')
    when = date(asof)
    if when is None:
        raise ValueError('Invalid signal date')
    available = [r for r in reports if r['available_date'] is not None and r['available_date'] <= asof]
    known = [r for r in available if r['period_end'] is not None]
    if not known:
        return None, 'no_available_report'
    latest_end = max(r['period_end'] for r in known)
    candidates = [r for r in known if r['period_end'] == latest_end]
    if len(candidates) != 1:
        return None, 'ambiguous_latest_report'
    selected = candidates[0]
    unknown = [r for r in available if r['period_end'] is None and r['filed'] >= selected['filed']]
    if unknown:
        return None, 'newer_unverified_report_period'
    if (when - date(selected['filed'])).days > 180:
        return selected, 'stale_report'
    return selected, selected['status']
