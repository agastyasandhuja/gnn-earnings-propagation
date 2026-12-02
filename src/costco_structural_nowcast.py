"""Fixed mechanical GAAP forecast; no fitted parameters or future-quarter reads."""
import datetime as dt
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path

from paper_eps_forecasts import append_unique, anchor_ledger, verify_ledger

ROOT=Path(__file__).resolve().parents[1]
CONTROL=ROOT/'data/acquired/costco_structural_nowcast_20261128'
OUT=ROOT/'output/costco_structural_nowcast_v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def predict(rows,monthly,decision,target_fy):
    # Filter availability before reading any income/EPS values.
    known=[r for r in rows if r['conservative_known_by_date']<decision]
    seasonal=[r for r in known if r['fiscal_year']==target_fy-1 and r['fiscal_quarter']==1]
    if len(seasonal)!=1 or not known or monthly['stated_publication_date']>=decision:
        raise ValueError('Missing/ambiguous or unavailable forecast inputs')
    seasonal=seasonal[0];latest=max(known,key=lambda r:r['columns'][0]['end'])
    for r in (seasonal,latest):
        if (r.get('money_unit'),r.get('eps_unit'),r.get('diluted_shares_unit'))!=('USD_millions','USD_per_share','thousands'):
            raise ValueError('Incompatible model units')
    if latest['columns'][0]['end']>=decision or len(latest['columns'])<2:
        raise ValueError('Missing previous-year latest-quarter fee comparison')
    def number(row,name,column=0):
        value=Decimal(row['financial_rows'][name]['values'][column])
        if not value.is_finite() or abs(value)>Decimal('1e12'):
            raise ValueError('Invalid financial number')
        return value
    with localcontext() as ctx:
        ctx.prec=50
        prior_sales=number(seasonal,'net_sales');prior_fees=number(seasonal,'membership_fees')
        prior_pretax=number(seasonal,'pretax_income');previous_fee=number(latest,'membership_fees',1)
        shares=number(latest,'diluted_shares_thousands')
        before=Decimal(monthly['prior_comparable_partial_net_sales_usd_billions'])
        current=Decimal(monthly['current_partial_net_sales_usd_billions'])
        weeks=Decimal(latest['columns'][0]['fiscal_weeks']);previous_weeks=Decimal(latest['columns'][1]['fiscal_weeks'])
        if min(prior_sales,prior_pretax,previous_fee,shares,before,current,weeks,previous_weeks)<=0:
            raise ValueError('Nonpositive model denominator')
        growth=current/before
        sales=prior_sales*growth
        fee_growth=(number(latest,'membership_fees')/weeks)/(previous_fee/previous_weeks)
        fees=prior_fees*fee_growth
        retail_margin=(number(seasonal,'operating_income')-prior_fees)/prior_sales
        operating=sales*retail_margin+fees
        nonop=(number(latest,'pretax_income')-number(latest,'operating_income'))/weeks*12
        pretax=operating+nonop
        etr=number(seasonal,'income_tax')/prior_pretax
        tax=pretax*etr
        nci=(number(latest,'signed_nci_adjustment')/weeks*12
             if 'signed_nci_adjustment' in latest['financial_rows'] else Decimal(0))
        net=pretax-tax+nci
        eps=net*1000/shares
        components=dict(partial_sales_ratio=growth,net_sales_usd_millions=sales,
            membership_fee_growth_per_week=fee_growth,membership_fees_usd_millions=fees,
            retail_operating_margin_ex_membership=retail_margin,operating_income_usd_millions=operating,
            nonoperating_income_usd_millions=nonop,pretax_income_usd_millions=pretax,
            seasonal_effective_tax_rate=etr,income_tax_usd_millions=tax,signed_nci_usd_millions=nci,
            net_attributable_income_usd_millions=net,diluted_shares_thousands=shares,
            forecast_gaap_diluted_eps=eps,seasonal_gaap_eps_baseline=number(seasonal,'diluted_eps'))
    return dict(target_fiscal_year=target_fy,target_fiscal_quarter=1,decision_date=decision,
        assumed_target_weeks=12,target_kind='reported_GAAP_diluted_EPS',
        components_decimal={k:str(v) for k,v in components.items()},
        seasonal_source=(seasonal['fiscal_year'],seasonal['fiscal_quarter']),
        latest_source=(latest['fiscal_year'],latest['fiscal_quarter']),
        source_known_by_dates=[seasonal['conservative_known_by_date'],latest['conservative_known_by_date']],
        partial_source_url=monthly['source_url'],no_new_material_nci_assumed_if_no_separate_row=True,
        analyst_compatible_target_basis_verified=False,profitable_edge_verified=False)


def main():
    freeze=json.loads((CONTROL/'pre_prediction_freeze.json').read_text())
    for name,want in freeze['hashes'].items():
        path=(ROOT/name).resolve()
        if not path.is_relative_to(ROOT) or sha(path)!=want:
            raise ValueError('Frozen structural-model input changed')
    panel=ROOT/'output/costco_quarterly_operating_panel_v2'
    if not json.loads((panel/'independent_financial_source_audit.json').read_text())['passed']:
        raise ValueError('Independent financial panel replay required')
    rows=json.loads((panel/'quarterly_operating_rows.json').read_text())
    supplement=json.loads((ROOT/'data/acquired/costco_quarterly_operating_panel_20261127/recovered_fy2021_q1_supplement.json').read_text())
    rows.append(dict(fiscal_year=2021,fiscal_quarter=1,conservative_known_by_date=supplement['conservative_known_by_date'],
        money_unit='USD_millions',eps_unit='USD_per_share',diluted_shares_unit='thousands',
        columns=[dict(end=supplement['quarter_end'],fiscal_weeks=12)],
        financial_rows={k:dict(values=[v]) for k,v in supplement['financial_current_quarter_values'].items()}))
    monthly=json.loads((ROOT/'output/costco_operating_pilot_v1/source_alignment.json').read_text())
    predictions=[]
    for case in monthly:
        m=case['monthly'];year=m['calendar_year'];decision=f'{year}-11-27'
        predictions.append(predict(rows,m,decision,year+1))
    OUT.mkdir(exist_ok=False)
    # Predictions are committed before this program reads any development target EPS.
    (OUT/'predictions.json').write_text(json.dumps(predictions,indent=2)+'\n')
    current=predictions[-1];now=dt.datetime.now(dt.timezone.utc)
    if now>=dt.datetime(2026,12,10,21,15,tzinfo=dt.timezone.utc):
        raise ValueError('Future forecast can no longer be issued before scheduled earnings')
    current_record=dict(current,issued_at_utc=now.isoformat(),actually_prospective=True,
        current_captured_marketbeat_consensus='4.92',current_captured_earnings_whispers_consensus='4.89',
        comparator_target_compatibility_pending=True,model='fixed_mechanical_operating_nowcast_v1',
        protocol_sha256=sha(ROOT/'docs/protocol-costco-structural-nowcast.md'))
    identity='|'.join(['COST','FY2027Q1',current_record['protocol_sha256'],sha(OUT/'predictions.json')])
    current_record['forecast_id']=hashlib.sha256(identity.encode()).hexdigest()
    ledger=OUT/'forward_ledger.jsonl';verify_ledger(ledger)
    append_unique(ledger,[current_record],'forecast_id',list(current_record));anchor_ledger(ledger)
    development=[]
    for p in predictions[:-1]:
        target=[r for r in rows if (r['fiscal_year'],r['fiscal_quarter'])==(p['target_fiscal_year'],1)]
        if len(target)!=1 or target[0]['conservative_known_by_date']<=p['decision_date']:
            raise ValueError('Missing/ambiguous or already observed development target')
        actual=Decimal(target[0]['financial_rows']['diluted_eps']['values'][0])
        forecast=Decimal(p['components_decimal']['forecast_gaap_diluted_eps'])
        baseline=Decimal(p['components_decimal']['seasonal_gaap_eps_baseline'])
        development.append(dict(target_fiscal_year=p['target_fiscal_year'],actual_gaap_eps=str(actual),
            model_eps=str(forecast),seasonal_gaap_eps=str(baseline),model_absolute_error=str(abs(actual-forecast)),
            seasonal_absolute_error=str(abs(actual-baseline)),retrospective_consumed_history=True,
            same_clock_historical_analyst_comparison_available=False))
    model_mae=sum(Decimal(r['model_absolute_error']) for r in development)/len(development)
    baseline_mae=sum(Decimal(r['seasonal_absolute_error']) for r in development)/len(development)
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),development=development,
        n_historical_development_cases=len(development),model_dollar_mae=str(model_mae),
        seasonal_baseline_dollar_mae=str(baseline_mae),development_sanity_check_pass=model_mae<baseline_mae,
        current_forward_eps=current['components_decimal']['forecast_gaap_diluted_eps'],
        future_actual_requested=False,new_trading_result=False,analyst_superiority_verified=False,
        goal_achieved=False,independent_forecast_replay_passed=False,
        scope='Five consumed historical Q1GAAP development cases vs a weak seasonal baseline; one separately locked unscored future GAAP prediction. Not a new holdout, analyst-beating or profitable-edge result.',
        payload_sha256={str(p.relative_to(OUT)):sha(p) for p in [OUT/'predictions.json',ledger,ledger.with_name(ledger.name+'.anchors.jsonl')]})
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
