"""Separate issuer-normalized operating forecast; no fitted coefficients."""
import copy
import datetime as dt
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path

from costco_structural_nowcast import predict, sha
from paper_eps_forecasts import append_unique, anchor_ledger

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / 'data/acquired/costco_adjusted_nowcast_20261128'
OUT = ROOT / 'output/costco_adjusted_operating_nowcast_v1'


def read_json(path):
    if path.stat().st_size > 8_000_000:
        raise ValueError('Oversized local JSON input')
    return json.loads(path.read_text())


def bounded(value):
    number = Decimal(value)
    if not number.is_finite() or abs(number) > Decimal('1e12'):
        raise ValueError('Invalid normalization number')
    return number


def adjusted_predict(rows, monthly, decision, target_fy, adjustments):
    # Discard unavailable rows before accessing or copying financial values.
    known = [r for r in rows if r['conservative_known_by_date'] < decision]
    candidates = [r for r in known if (r['fiscal_year'], r['fiscal_quarter']) == (target_fy - 1, 1)]
    facts = [a for a in adjustments if a['fiscal_year'] == target_fy - 1 and a['known_by_date'] < decision]
    if len(candidates) != 1 or len(facts) != 1:
        raise ValueError('Missing/ambiguous prior-known normalization')
    seasonal = candidates[0]
    if seasonal.get('money_unit') != 'USD_millions' or seasonal.get('diluted_shares_unit') != 'thousands':
        raise ValueError('Incompatible normalization units')
    fact = facts[0]
    copied = copy.deepcopy(known)
    amended = next(r for r in copied if (r['fiscal_year'], r['fiscal_quarter']) == (target_fy - 1, 1))
    with localcontext() as ctx:
        ctx.prec = 50
        tax_benefit = bounded(fact['tax_benefit_usd_millions'])
        charge = bounded(fact['pretax_operating_charge_usd_millions'])
        charge_eps = bounded(fact['aftertax_operating_charge_eps'])
        shares = bounded(seasonal['financial_rows']['diluted_shares_thousands']['values'][0])
        if min(tax_benefit, charge, charge_eps) < 0 or shares <= 0:
            raise ValueError('Invalid normalization sign or denominator')
        aftertax_charge = charge_eps * shares / 1000
        tax_adjustment = tax_benefit + charge - aftertax_charge
        for name, delta in [('operating_income', charge), ('pretax_income', charge), ('income_tax', tax_adjustment)]:
            original = bounded(amended['financial_rows'][name]['values'][0])
            amended['financial_rows'][name]['values'][0] = str(original + delta)
        result = predict(copied, monthly, decision, target_fy)
    components = result['components_decimal']
    components['forecast_adjusted_diluted_eps'] = components.pop('forecast_gaap_diluted_eps')
    components.pop('seasonal_gaap_eps_baseline')
    components['seasonal_adjusted_eps_baseline'] = fact['rounded_adjusted_eps']
    result.update(target_kind='issuer_normalized_adjusted_diluted_EPS',
                  normalization_source=fact,
                  normalization_components=dict(aftertax_operating_charge_usd_millions=str(aftertax_charge),
                                                tax_provision_adjustment_usd_millions=str(tax_adjustment)),
                  rounded_disclosure_approximation=True)
    return result


def main():
    freeze = read_json(CONTROL / 'pre_prediction_freeze.json')
    for relative, expected in freeze['hashes'].items():
        path = (ROOT / relative).resolve()
        if not path.is_relative_to(ROOT) or sha(path) != expected:
            raise ValueError('Frozen input/code/protocol changed')
    rows = read_json(ROOT / 'output/costco_quarterly_operating_panel_v2/quarterly_operating_rows.json')
    supplement = read_json(ROOT / 'data/acquired/costco_quarterly_operating_panel_20261127/recovered_fy2021_q1_supplement.json')
    rows.append(dict(fiscal_year=2021, fiscal_quarter=1,
                     conservative_known_by_date=supplement['conservative_known_by_date'],
                     money_unit='USD_millions', eps_unit='USD_per_share', diluted_shares_unit='thousands',
                     columns=[dict(end=supplement['quarter_end'], fiscal_weeks=12)],
                     financial_rows={k: dict(values=[v]) for k, v in supplement['financial_current_quarter_values'].items()}))
    adjustments = read_json(CONTROL / 'normalization_sources.json')
    monthly = read_json(ROOT / 'output/costco_operating_pilot_v1/source_alignment.json')
    predictions = [adjusted_predict(rows, c['monthly'], f"{c['monthly']['calendar_year']}-11-27",
                                   c['monthly']['calendar_year'] + 1, adjustments) for c in monthly]
    OUT.mkdir(exist_ok=False)
    (OUT / 'predictions.json').write_text(json.dumps(predictions, indent=2) + '\n')
    now = dt.datetime.now(dt.timezone.utc)
    if now >= dt.datetime(2026, 12, 10, 21, 15, tzinfo=dt.timezone.utc):
        raise ValueError('Prospective issuance deadline passed')
    current = dict(predictions[-1], issued_at_utc=now.isoformat(), actually_prospective=True,
                   model='issuer_normalized_operating_nowcast_v1',
                   protocol_sha256=sha(ROOT / 'docs/protocol-costco-adjusted-operating-nowcast.md'),
                   context_marketbeat_consensus='4.92', context_earnings_whispers_consensus='4.89',
                   current_provider_target_compatibility_verified=False)
    current['forecast_id'] = hashlib.sha256(json.dumps(current, sort_keys=True).encode()).hexdigest()
    ledger = OUT / 'forward_ledger.jsonl'
    append_unique(ledger, [current], 'forecast_id', list(current))
    anchor_ledger(ledger)
    # No development target is loaded until predictions and forward ledger exist.
    targets = read_json(ROOT / 'data/acquired/costco_target_bridge_20261128/fixed_five_case_reconciliation.json')
    archive = read_json(ROOT / 'output/costco_structural_nowcast_v1/analyst_target_alignment.json')
    development = []
    for p in predictions[:-1]:
        fy = p['target_fiscal_year']
        t = next(r for r in targets['records'] if r['target_fiscal_year'] == fy)
        a = next(r for r in archive['rows'] if r['target_fiscal_year'] == fy)
        actual = Decimal(t['publisher_adjusted_actual_eps'])
        estimate = Decimal(p['components_decimal']['forecast_adjusted_diluted_eps'])
        baseline = Decimal(p['components_decimal']['seasonal_adjusted_eps_baseline'])
        consensus = a['complete_predecision_consensus']
        development.append(dict(target_fiscal_year=fy, actual_adjusted_eps=str(actual), model_eps=str(estimate),
                                seasonal_adjusted_eps=str(baseline), model_absolute_error=str(abs(actual - estimate)),
                                seasonal_absolute_error=str(abs(actual - baseline)),
                                complete_decision_window_consensus=consensus,
                                consensus_absolute_error=(str(abs(actual - Decimal(consensus))) if consensus is not None else None),
                                consumed_development_case=True))
    subset = [r for r in development if r['consensus_absolute_error'] is not None]
    average = lambda rs, key: str(sum(Decimal(r[key]) for r in rs) / len(rs))
    result = dict(at_utc=now.isoformat(), development=development,
                  full_five_case_model_mae=average(development, 'model_absolute_error'),
                  full_five_case_seasonal_mae=average(development, 'seasonal_absolute_error'),
                  incomplete_analyst_subset_n=len(subset),
                  incomplete_subset_model_mae=average(subset, 'model_absolute_error'),
                  incomplete_subset_consensus_mae=average(subset, 'consensus_absolute_error'),
                  forward_adjusted_eps=current['components_decimal']['forecast_adjusted_diluted_eps'],
                  independent_replay_passed=False, analyst_superiority_verified=False,
                  profitable_edge_verified=False, goal_achieved=False,
                  limitations=['Consumed development history', 'One company, five Q1 outcomes',
                               'Three consensus cases; two missing', 'Rounded adjustment approximation',
                               'Current-provider compatibility unverified', 'No trading return test'])
    (OUT / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
