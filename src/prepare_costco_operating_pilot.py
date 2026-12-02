"""Bounded public-sales/quarterly-source alignment, without a predictive fit."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data/acquired/costco_operating_pilot_20261127'
OUT=ROOT/'output/costco_operating_pilot_v1'
RELEASES=ROOT/'data/ecosystems/staples/bias_confirmation/issuer_releases'
CASES={
    2021:('monthly_sources_B.json','https://investor.costco.com/news/news-details/2021/Costco-Wholesale-Corporation-Reports-October-Sales-Results-11-03-2021/default.aspx'),
    2022:('monthly_sources_A.json','https://investor.costco.com/news/news-details/2022/Costco-Wholesale-Corporation-Reports-October-Sales-Results/default.aspx'),
    2023:('monthly_sources_A.json','https://investor.costco.com/news/news-details/2023/Costco-Wholesale-Corporation-Reports-October-Sales-Results/default.aspx'),
    2024:('monthly_sources_B.json','https://investor.costco.com/news/news-details/2024/Costco-Wholesale-Corporation-Reports-October-Sales-Results/default.aspx'),
    2025:('monthly_sources_A.json','https://s201.q4cdn.com/287523651/files/doc_news/Costco-Wholesale-Corporation-Reports-October-Sales-Results-2025.pdf'),
    2026:('monthly_sources_B.json','https://s201.q4cdn.com/287523651/files/doc_news/Costco-Wholesale-Corporation-Reports-October-Sales-Results-2026.pdf'),
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def day(text):
    return dt.datetime.strptime(text.replace('Nov.','November'),'%B %d, %Y').date().isoformat()


def monthly(year,name,url):
    capture=SOURCE/name
    if capture.stat().st_size>2_000_000:
        raise ValueError('Oversized web capture')
    raw=json.loads(capture.read_text())
    pieces=[p for p in raw.split('--------------------------------------------------------------------------------') if f'({url})' in p]
    if len(pieces)!=1:
        raise ValueError('Missing/ambiguous primary monthly source block')
    text=re.sub(r'^L\d+(?:@P\d+(?:-\d+)?)?:\s*','',pieces[0],flags=re.M)
    text=' '.join(text.split())
    date=re.search(r'ISSAQUAH, Wash\., (Nov(?:ember)?\.? \d{1,2}, \d{4})',text)
    period=re.search(r'four weeks ended ([A-Za-z]+ \d{1,2}, \d{4})',text)
    sales=re.search(r'\b(nine|eight) weeks.{0,180}?\$(\d+\.\d+) billion.{0,100}?from \$(\d+\.\d+) billion',text)
    if not date or not period or not sales:
        raise ValueError('Unparsed monthly period/sales fields '+str(year))
    count={'nine':9,'eight':8}[sales[1]]
    previous_end=re.search(r'first eight weeks of fiscal year 2023 ended ([A-Za-z]+ \d{1,2}, \d{4})',text)
    totals=re.findall(r'Total Company[^0-9-]{0,15}(-?\d+\.\d+)%[^0-9-]{0,15}(-?\d+\.\d+)%',text)
    return dict(calendar_year=year,fiscal_quarter=f'FY{year+1}Q1',source_url=url,
        source_capture=str(capture.relative_to(ROOT)),capture_sha256=sha(capture),
        stated_publication_date=day(date[1]),monthly_window_end=day(period[1]),
        partial_fiscal_weeks=count,current_partial_net_sales_usd_billions=sales[2],
        prior_comparable_partial_net_sales_usd_billions=sales[3],
        partial_end_date=day(period[1]),
        partial_end_date_source='explicit_ytd_sentence' if year<=2023 else 'same_release_monthly_window_end_context_not_explicit_in_ytd_sentence',
        prior_comparable_partial_end_date=day(previous_end[1]) if previous_end else None,
        reported_partial_comparable_sales_growth_percent=totals[0][1] if len(totals)>=1 else None,
        fuel_fx_adjusted_partial_comparable_sales_growth_percent=totals[1][1] if len(totals)>=2 else None,
        first_public_dissemination_exhaustively_verified=False,analysts_had_access_to_this_public_information=True)


def quarterly(year):
    paths=list(RELEASES.glob(f'COST_{year}-12-*.json'))
    if len(paths)!=1:
        raise ValueError('Quarterly source is missing/ambiguous')
    p=paths[0];raw=json.loads(p.read_text())
    entries=[r for r in raw['releases'] if 'REPORTS FIRST QUARTER' in r['text']]
    if len(entries)!=1:
        raise ValueError('Expected one first-quarter issuer exhibit')
    entry=entries[0];text=entry['text']
    publication=re.search(r'ISSAQUAH, Wash\., ([A-Za-z]+ \d{1,2}, \d{4})',text)
    end=re.search(r'ended (November \d{1,2}, \d{4})',text)
    sales=re.search(r'net sales.{0,90}?(?:to|of) \$(\d+\.\d+) billion.{0,150}?from \$(\d+\.\d+) billion',text,re.I)
    eps=re.search(r'Net income for the quarter was.{0,60}?\$?(\d+\.\d+) per diluted share, compared to.{0,60}?\$?(\d+\.\d+) per diluted share',text)
    if not publication or not end or not sales or not eps or 'twelve weeks' not in text[:650]:
        raise ValueError('Unparsed quarterly source '+str(year))
    date=day(publication[1])
    return dict(issuer_release_date=date,cached_metadata_reported_date=raw['reported_date'],
        metadata_date_agrees_with_issuer_dateline=(date==raw['reported_date']),
        quarter_end=day(end[1]),fiscal_weeks=12,quarter_net_sales_usd_billions=sales[1],
        prior_quarter_year_net_sales_usd_billions=sales[2],gaap_diluted_eps=eps[1],prior_year_gaap_diluted_eps=eps[2],
        current_and_prior_eps_special_item_disclosures_present=('tax benefit' in text[:2200]),
        analyst_compatible_adjusted_eps=None,eps_basis_for_forecast_comparison_verified=False,
        source_url=entry['source_url'],cached_source=str(p.relative_to(ROOT)),cached_source_sha256=sha(p),
        quarterly_comparative_values_are_later_source_check_not_original_pre_decision_vintage=True)


def main():
    freeze=json.loads((SOURCE/'pre_assembly_freeze.json').read_text())
    for name,want in freeze['hashes'].items():
        p=(ROOT/name).resolve()
        if not p.is_relative_to(ROOT) or sha(p)!=want:
            raise ValueError('Frozen pilot input changed')
    rows=[]
    for year,(name,url) in CASES.items():
        m=monthly(year,name,url);q=quarterly(year) if year<2026 else None
        if q:
            if not m['stated_publication_date']<q['quarter_end']<q['issuer_release_date']:
                raise ValueError('Partial-sales chronology conflict')
            lead=(dt.date.fromisoformat(q['issuer_release_date'])-dt.date.fromisoformat(m['stated_publication_date'])).days
        else:
            lead=None
        rows.append(dict(monthly=m,quarterly=q,publication_lead_to_completed_earnings_days=lead,
            state='retrospective_source_pair_not_predictive_score' if q else 'future_quarter_outcome_not_requested',
            approved_for_predictive_model=False))
    OUT.mkdir(exist_ok=False)
    (OUT/'source_alignment.json').write_text(json.dumps(rows,indent=2)+'\n')
    report=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),fixed_cases=6,monthly_sources_recovered=6,
        completed_quarter_sources=5,future_quarter_sources_requested=0,
        partial_week_counts={str(y):r['monthly']['partial_fiscal_weeks'] for y,r in zip(CASES,rows)},
        metadata_date_conflicts=[r['monthly']['calendar_year'] for r in rows if r['quarterly'] and not r['quarterly']['metadata_date_agrees_with_issuer_dateline']],
        comparable_eps_forecast_targets_approved=0,regressions_or_correlations_computed=False,
        new_forecasts_or_profit_results=False,profitable_edge_verified=False,
        payload_sha256=sha(OUT/'source_alignment.json'),implementation_sha256=sha(Path(__file__)))
    (OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
