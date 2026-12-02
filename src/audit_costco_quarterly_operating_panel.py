"""Independent literal-row/Decimal audit of all original financial columns."""
import datetime as dt
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/costco_quarterly_operating_panel_v2'
CONTROL=ROOT/'data/acquired/costco_quarterly_operating_panel_20261127'
D=Decimal


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tokens(text):
    text=re.sub(r'\(\s*([\d,]+)\s*\)',r'-\1',text)
    for section in ('OPERATING EXPENSES','OTHER INCOME (EXPENSE)',
                    'NET INCOME PER COMMON SHARE ATTRIBUTABLE TO COSTCO:',
                    'NET INCOME PER COMMON SHARE:'):
        text=text.replace(section,'')
    pieces=text.replace('$',' ').split();values=[]
    for p in pieces:
        value=D(0) if p in ('—','–') else D(p.replace(',',''))
        if not value.is_finite():raise ValueError('Nonfinite source value')
        values.append(value)
    return values


def segment(text,label,next_label):
    i=text.index(label)+len(label);j=text.index(next_label,i)
    return tokens(text[i:j])


def main():
    freeze=json.loads((CONTROL/'pre_extraction_freeze_v2.json').read_text())
    for name,want in freeze['hashes'].items():
        if sha(ROOT/name)!=want:raise ValueError('Changed panel input')
    records=json.loads((OUT/'quarterly_operating_rows.json').read_text())
    if len(records)!=23 or {r['cached_source'] for r in records}!=set(freeze['release_files']):
        raise ValueError('Fixed original release coverage differs')
    fields=columns=identities=0;eps_max=D(0);source_keys=set();presentation_counts={}
    for r in records:
        raw=json.loads((ROOT/r['cached_source']).read_text())
        source=[x for x in raw['releases'] if x['source_url']==r['source_url']]
        if len(source)!=1:raise ValueError('Wrong issuer exhibit')
        full=source[0]['text'];start=full.index('REVENUE Net sales')
        after=full[start:]
        ends=[after.index(x) for x in ('COSTCO WHOLESALE CORPORATION','Press Release') if x in after]
        text=after[:min(ends)] if ends else after
        preopening='Preopening expenses' in text;nci='Net income including noncontrolling interests' in text
        labels=[('net_sales','Net sales'),('membership_fees','Membership fees'),('total_revenue','Total revenue'),
                ('merchandise_costs','Merchandise costs'),('selling_general_administrative','Selling, general and administrative')]
        if preopening:labels.append(('separately_presented_preopening_expenses','Preopening expenses'))
        labels.extend([('operating_income','Operating income'),('interest_expense','Interest expense'),
                       ('interest_and_other','Interest income and other, net'),('pretax_income','INCOME BEFORE INCOME TAXES'),
                       ('income_tax','Provision for income taxes')])
        if nci:
            labels.extend([('income_including_nci','Net income including noncontrolling interests'),
                           ('signed_nci_adjustment','Net income attributable to noncontrolling interests'),
                           ('income_attributable','NET INCOME ATTRIBUTABLE TO COSTCO')])
        else:labels.append(('income_attributable','NET INCOME'))
        expected={}
        for j,(name,label) in enumerate(labels):
            expected[name]=segment(text,label,labels[j+1][1] if j+1<len(labels) else 'Basic')
        before,shares=text.split('Shares used in calculation',1)
        expected['diluted_eps']=tokens(before.split('Diluted',1)[1])
        expected['diluted_shares_thousands']=tokens(shares.split('Diluted',1)[1])
        if set(expected)!=set(r['financial_rows']):raise ValueError('Source row population differs')
        n=len(expected['net_sales'])
        if n not in (2,4) or n!=len(r['columns']):raise ValueError('Wrong number of financial columns')
        for name,values in expected.items():
            if len(values)!=n or values!=[D(v) for v in r['financial_rows'][name]['values']]:
                raise ValueError('Extracted row does not match literal source values: '+name)
            fields+=n
        header=full[:start].rsplit('CONSOLIDATED STATEMENTS OF INCOME',1)[1]
        ends=re.findall(r'[A-Z][a-z]+ \d{1,2}, \d{4}',header)
        expected_dates=[dt.datetime.strptime(x,'%B %d, %Y').date().isoformat() for x in ends]
        weeks=[int(x) for x in re.findall(r'(\d+) Weeks Ended',header)]
        expanded=([weeks[0]]*2 if n==2 else [weeks[0]]*2+[weeks[1]]*2) if len(weeks)<4 else weeks
        if expected_dates!=[x['end'] for x in r['columns']] or expanded!=[x['fiscal_weeks'] for x in r['columns']]:
            raise ValueError('Fiscal period/length mismatch')
        for j in range(n):
            v={key:values[j] for key,values in expected.items()}
            equations=[v['net_sales']+v['membership_fees']-v['total_revenue'],
                v['total_revenue']-v['merchandise_costs']-v['selling_general_administrative']-v.get('separately_presented_preopening_expenses',D(0))-v['operating_income'],
                v['operating_income']+v['interest_expense']+v['interest_and_other']-v['pretax_income'],
                v['pretax_income']-v['income_tax']-v.get('income_including_nci',v['income_attributable'])]
            if nci:equations.append(v['income_including_nci']+v['signed_nci_adjustment']-v['income_attributable'])
            if any(abs(x)>1 for x in equations):raise ValueError('Accounting does not balance')
            identities+=len(equations)
            difference=abs(v['income_attributable']*1000/v['diluted_shares_thousands']-v['diluted_eps'])
            eps_max=max(eps_max,difference)
            if difference>D('.00501'):raise ValueError('EPS does not reconcile to income and share units')
        fiscal=int(re.search(r'FISCAL (?:YEAR )?(\d{4})',full)[1])
        label=re.search(r'REPORTS (FIRST|SECOND|THIRD|FOURTH) QUARTER',full)[1]
        quarter=['FIRST','SECOND','THIRD','FOURTH'].index(label)+1
        if (fiscal,quarter)!=(r['fiscal_year'],r['fiscal_quarter']):raise ValueError('Wrong fiscal quarter label')
        if (fiscal,quarter) in source_keys:raise ValueError('Duplicate current quarter')
        source_keys.add((fiscal,quarter));columns+=n
        dateline=dt.datetime.strptime(re.search(r'ISSAQUAH, Wash., ([A-Z][a-z]+ \d{1,2}, \d{4})',full)[1],'%B %d, %Y').date().isoformat()
        acceptance=dt.datetime.fromisoformat(raw['acceptance_datetime'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).date().isoformat()
        if r['issuer_publication_date']!=dateline or r['conservative_known_by_date']!=max(dateline,acceptance,raw['reported_date']):
            raise ValueError('Wrong conservative availability date')
        if r['analyst_compatible_eps_basis_verified']:raise ValueError('Unsupported analyst-basis approval')
        presentation_counts[r['preopening_presentation']]=presentation_counts.get(r['preopening_presentation'],0)+1
    missing={(y,q) for y in range(2021,2027) for q in range(1,5)}-source_keys
    if missing!={(2021,1)}:raise ValueError('Unexpected fiscal coverage')
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,
        original_current_quarters=23,financial_columns_replayed=columns,numeric_source_fields_replayed=fields,
        accounting_equations_checked=identities,eps_share_scale_checks=columns,
        maximum_absolute_eps_rounding_difference=str(eps_max),eps_rounding_tolerance='.00501',
        preopening_presentation_counts=presentation_counts,missing_current_quarter={'fiscal_year':2021,'quarter':1},
        analyst_compatible_basis_approvals=0,new_forecasts_or_fit_or_payoff_scores=False,
        limitations='Independent literal source-row and Decimal replay without production imports; shared cached text extraction, no independent original HTML re-fetch or analyst-target semantic approval. Comparative/YTD columns are not additional independent quarterly outcomes.',
        hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'quarterly_operating_rows.json',CONTROL/'pre_extraction_freeze_v2.json']})
    with (OUT/'independent_financial_source_audit.json').open('x') as f:
        json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
