"""Extract original-release financial rows without fitting or scoring a model."""
import datetime as dt
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
CONTROL=ROOT/'data/acquired/costco_quarterly_operating_panel_20261127'
OUT=ROOT/'output/costco_quarterly_operating_panel_v2'
NUMBER=re.compile(r'\(\s*-?\d[\d,]*(?:\.\d+)?\s*\)|-?\d[\d,]*(?:\.\d+)?|[—–]')
DATE=r'[A-Z][a-z]+ \d{1,2}, \d{4}'
QUARTERS={'FIRST':1,'SECOND':2,'THIRD':3,'FOURTH':4}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def date(value):
    return dt.datetime.strptime(value,'%B %d, %Y').date()


def numbers(value,count):
    tokens=NUMBER.findall(value)
    residue=NUMBER.sub('',value).replace('$','').strip()
    if residue or len(tokens)!=count:
        raise ValueError('Unexpected numeric row structure: '+value[:150])
    values=[]
    for token in tokens:
        if token in ('—','–'):
            values.append('0')
        else:
            x=token.replace(',','').replace(' ','')
            if x.startswith('('):x='-'+x[1:-1]
            number=Decimal(x)
            if not number.is_finite() or abs(number)>Decimal('1e12'):
                raise ValueError('Unbounded financial value')
            values.append(str(number))
    return dict(values=values,source_tokens=tokens)


def row(text,begin,end,count):
    matches=list(re.finditer(begin+r'\s+(.*?)\s+(?='+end+r')',text,re.S))
    if len(matches)!=1:
        raise ValueError('Missing/ambiguous financial row '+begin)
    return numbers(matches[0][1],count)


def extract(path):
    if path.stat().st_size>2_000_000:
        raise ValueError('Oversized release input')
    original=json.loads(path.read_text());entries=[r for r in original['releases'] if 'REVENUE Net sales' in r['text']]
    if len(entries)!=1:
        raise ValueError('Expected one issuer income statement exhibit')
    source=entries[0];full=source['text']
    publication=re.search('ISSAQUAH, Wash., ('+DATE+')',full)
    quarter=re.search(r'REPORTS (FIRST|SECOND|THIRD|FOURTH) QUARTER',full)
    fiscal=re.search(r'FISCAL (?:YEAR )?(\d{4})',full)
    statement=full.find('REVENUE Net sales');heading=full.rfind('CONSOLIDATED STATEMENTS OF INCOME',0,statement)
    if not publication or not quarter or not fiscal or heading<0:
        raise ValueError('Unsupported issuer date/quarter/statement heading')
    header=full[heading:statement]
    boundaries=[i for marker in ('Press Release','COSTCO WHOLESALE CORPORATION') if (i:=full.find(marker,statement))>=0]
    text=full[statement:min(boundaries) if boundaries else None]
    has_preopening='Preopening expenses' in text
    if 'dollars in millions, except per share data' not in header:
        raise ValueError('Unverified financial statement units')
    dates=[date(v).isoformat() for v in re.findall(DATE,header)]
    weeks=[int(v) for v in re.findall(r'(\d+) Weeks Ended',header)]
    count=len(dates)
    if count not in (2,4) or len(weeks) not in (1,2,4):
        raise ValueError('Unsupported financial-column date/week schema')
    if len(weeks)==1 and count==2:counts=[weeks[0],weeks[0]]
    elif len(weeks)==2 and count==4:counts=[weeks[0],weeks[0],weeks[1],weeks[1]]
    elif len(weeks)==4 and count==4:counts=weeks
    else:raise ValueError('Ambiguous fiscal week lengths')
    columns=['current_quarter','prior_year_quarter']+(['current_cumulative','prior_year_cumulative'] if count==4 else [])
    rows={}
    for name,start,finish in [
        ('net_sales','Net sales','Membership fees'),('membership_fees','Membership fees','Total revenue'),
        ('total_revenue','Total revenue','OPERATING EXPENSES'),
        ('merchandise_costs','Merchandise costs','Selling, general and administrative'),
        ('selling_general_administrative','Selling, general and administrative','Preopening expenses' if has_preopening else 'Operating income'),
        ('operating_income','Operating income',r'OTHER INCOME \(EXPENSE\)'),
        ('interest_expense','Interest expense','Interest income and other, net'),
        ('interest_and_other','Interest income and other, net','INCOME BEFORE INCOME TAXES'),
        ('pretax_income','INCOME BEFORE INCOME TAXES','Provision for income taxes'),
        ('income_tax','Provision for income taxes',r'(?:Net income including noncontrolling interests|NET INCOME)')]:
        rows[name]=row(text,start,finish,count)
    if has_preopening:
        rows['separately_presented_preopening_expenses']=row(text,'Preopening expenses','Operating income',count)
    if 'Net income including noncontrolling interests' in text:
        rows['income_including_nci']=row(text,'Net income including noncontrolling interests','Net income attributable to noncontrolling interests',count)
        rows['signed_nci_adjustment']=row(text,'Net income attributable to noncontrolling interests','NET INCOME ATTRIBUTABLE TO COSTCO',count)
        rows['income_attributable']=row(text,'NET INCOME ATTRIBUTABLE TO COSTCO','NET INCOME PER COMMON SHARE',count)
        nci_state='explicit_including_and_signed_adjustment_rows'
    else:
        rows['income_attributable']=row(text,'NET INCOME',r'NET INCOME PER COMMON SHARE',count)
        nci_state='no_separate_nci_rows_reported_do_not_invent_one'
    if 'Shares used in calculation' not in text:
        raise ValueError('Missing diluted-share unit context')
    earnings,shares=text.split('Shares used in calculation',1)
    rows['diluted_eps']=row(earnings,'Diluted',r'$',count)
    unit=re.match(r"\s*\(([^)]+)\):",shares)
    if not unit or '000' not in unit[1]:
        raise ValueError('Unknown diluted-share scale')
    rows['diluted_shares_thousands']=row(shares,'Diluted',r'$',count)
    values={name:[Decimal(v) for v in r['values']] for name,r in rows.items()}
    identities=[]
    for j,label in enumerate(columns):
        v={name:r[j] for name,r in values.items()}
        residuals={
            'revenue':v['net_sales']+v['membership_fees']-v['total_revenue'],
            'operating_income':v['total_revenue']-v['merchandise_costs']-v['selling_general_administrative']-v.get('separately_presented_preopening_expenses',Decimal(0))-v['operating_income'],
            'pretax':v['operating_income']+v['interest_expense']+v['interest_and_other']-v['pretax_income'],
            'after_tax':v['pretax_income']-v['income_tax']-v.get('income_including_nci',v['income_attributable'])}
        if 'signed_nci_adjustment' in v:
            residuals['attributable_income']=v['income_including_nci']+v['signed_nci_adjustment']-v['income_attributable']
        if any(abs(x)>1 for x in residuals.values()):
            raise ValueError('Financial identity outside one-million rounding tolerance')
        if v['diluted_shares_thousands']<=0:
            raise ValueError('Nonpositive diluted shares')
        eps=v['income_attributable']*1000/v['diluted_shares_thousands']
        difference=eps-v['diluted_eps']
        if abs(difference)>Decimal('.00501'):
            raise ValueError('EPS/share scale does not reconcile to rounded published EPS')
        identities.append(dict(column=label,monetary_residual_usd_millions={k:str(x) for k,x in residuals.items()},
                               income_over_shares_eps=str(eps),reported_eps_difference=str(difference)))
    published=date(publication[1]).isoformat();acceptance=dt.datetime.fromisoformat(original['acceptance_datetime'].replace('Z','+00:00'))
    if acceptance.tzinfo is None:raise ValueError('Unzoned SEC acceptance timestamp')
    known=max(published,original['reported_date'],acceptance.astimezone(ZoneInfo('America/New_York')).date().isoformat())
    headline=full[:heading];flags={key:bool(re.search(pattern,headline,re.I)) for key,pattern in
        [('tax_benefit','tax benefit'),('tariff_refund','tariff refund'),('writeoff','write.off'),
         ('charge',r'\bcharge\b'),('nonrecurring','non.recurring'),('covid_incremental_cost','incremental expenses for COVID')]}
    return dict(fiscal_year=int(fiscal[1]),fiscal_quarter=QUARTERS[quarter[1]],
        issuer_publication_date=published,cached_metadata_date=original['reported_date'],
        sec_acceptance_at=original['acceptance_datetime'],conservative_known_by_date=known,
        exact_first_public_clock_verified=False,columns=[dict(name=n,end=d,fiscal_weeks=w) for n,d,w in zip(columns,dates,counts)],
        money_unit='USD_millions',eps_unit='USD_per_share',diluted_shares_unit='thousands',
        financial_rows=rows,nci_reporting_state=nci_state,
        preopening_presentation='explicit_separate_expense_row' if has_preopening else 'not_separately_presented_not_economic_zero',
        accounting_checks=identities,
        headline_special_item_disclosure_flags=flags,analyst_compatible_eps_basis_verified=False,
        source_url=source['source_url'],accession=original['accession'],cached_source=str(path.relative_to(ROOT)),
        cached_source_sha256=sha(path),comparative_columns_not_independent_new_outcomes=True)


def main():
    freeze=json.loads((CONTROL/'pre_extraction_freeze_v2.json').read_text())
    for name,want in freeze['hashes'].items():
        p=(ROOT/name).resolve()
        if not p.is_relative_to(ROOT) or sha(p)!=want:raise ValueError('Frozen operating input changed')
    if len(freeze['release_files'])!=23:raise ValueError('Fixed release population changed')
    covered=[];cases=[]
    for name in freeze['release_files']:
        try:
            row_=extract(ROOT/name);covered.append(row_)
            cases.append(dict(source=name,state='extracted_and_accounting_checked',fiscal_year=row_['fiscal_year'],fiscal_quarter=row_['fiscal_quarter']))
        except (ValueError,KeyError,TypeError) as error:
            cases.append(dict(source=name,state='unresolved_extraction_retained',reason=str(error)))
    keys=[(r['fiscal_year'],r['fiscal_quarter']) for r in covered]
    if len(keys)!=len(set(keys)):raise ValueError('Duplicate current-quarter source')
    missing=[dict(fiscal_year=y,fiscal_quarter=q,state='no_cached_current_release')
        for y in range(2021,2027) for q in range(1,5) if (y,q) not in keys]
    OUT.mkdir(exist_ok=False)
    (OUT/'quarterly_operating_rows.json').write_text(json.dumps(covered,indent=2)+'\n')
    (OUT/'coverage.json').write_text(json.dumps(dict(source_files=cases,missing_fiscal_slots=missing),indent=2)+'\n')
    report=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),fixed_release_files=23,
        recovered_original_current_quarters=len(covered),unresolved_sources=23-len(covered),
        financial_columns_checked=sum(len(r['columns']) for r in covered),missing_current_quarter_slots=missing,
        analyst_compatible_eps_targets_approved=0,new_forecasts_or_regressions_computed=False,
        profitable_edge_verified=False,hashes={str(p.relative_to(ROOT)):sha(p) for p in
        [Path(__file__),OUT/'quarterly_operating_rows.json',OUT/'coverage.json',CONTROL/'pre_extraction_freeze_v2.json']})
    (OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
