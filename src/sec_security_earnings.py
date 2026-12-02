"""Resolve one stock's available reported EPS growth without issuer substitution."""
import math

from sec_earnings_identity import continuous_identity
from sec_reported_earnings import latest_asof


def security_feature(permno, graph_date, signal_date, intervals, issuer_states, reports_by_cik):
    result = {'permno': permno, 'graph_date': graph_date, 'signal_date': signal_date}
    identity, status = continuous_identity(intervals, graph_date, graph_date, signal_date)
    if identity is None:
        return {**result, 'status': status}
    cik = identity['cik']
    result.update(identity)
    state = issuer_states.get(cik)
    if state != 'resolved':
        return {**result, 'status': state or 'unqueried_historical_issuer'}
    # A resolved issuer must have an explicit report-list entry, even if empty.
    if cik not in reports_by_cik:
        raise ValueError('Resolved issuer missing from report index')
    reports = reports_by_cik[cik]
    if any(r['cik'] != cik for r in reports):
        raise ValueError('Report index contains another issuer')
    report, status = latest_asof(reports, signal_date)
    if report is not None:
        result.update(report_period_end=report['period_end'], filed=report['filed'],
                      available_date=report['available_date'], accessions=report['accessions'])
    if status != 'usable':
        return {**result, 'status': status}
    identity, status = continuous_identity(intervals, report['filed'], graph_date, signal_date, cik)
    if identity is None:
        return {**result, 'status': status}
    growth = report['growth']
    if isinstance(growth, bool) or not isinstance(growth, (int, float)) or not math.isfinite(growth) or not -1 <= growth <= 1:
        raise ValueError('Invalid usable reported-growth value')
    return {**result, 'status': 'usable', 'growth': growth, 'decimal_growth': report['decimal_growth'],
            'concept': report['concept']}
