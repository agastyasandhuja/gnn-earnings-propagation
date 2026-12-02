"""Change only transaction costs in an isolated, explicitly post-result diagnostic."""
import datetime as dt
import gzip
import json
from pathlib import Path

import numpy as np

import filing_reaction_reconstruction as engine
from filing_reaction_accounts import PHASES, WEIGHT_FIELDS, bootstrap_draws
from run_filing_reaction_reconstruction import ROOT, FORM, CONTROL, load, summarize, sha

OUT = FORM/'zero_cost_research_diagnostic_v1'


def simulate_zero_cost(*args, **kwargs):
    if engine.COST != .0025:
        raise ValueError('Unexpected incoming cost policy')
    try:
        engine.COST = 0.
        return engine.simulate(*args, **kwargs)
    finally:
        engine.COST = .0025


def main():
    freeze_path = CONTROL/'zero_cost_research_diagnostic_pre_score_freeze.json'
    freeze = json.loads(freeze_path.read_text())
    for name, expected in freeze['hashes'].items():
        path = (ROOT/name).resolve()
        if not path.is_relative_to(ROOT) or sha(path) != expected:
            raise ValueError('Changed zero-cost input: '+name)
    for name, expected in json.loads((CONTROL/'reconstructed_research_accounts_pre_score_freeze.json').read_text())['hashes'].items():
        if sha(ROOT/name) != expected:
            raise ValueError('Changed original reconstruction context')
    OUT.mkdir(exist_ok=False)
    folder = OUT/'zero_cost_lag5'; folder.mkdir()
    dates, factors, targets, prices, events, _ = load()
    costed = json.loads((FORM/'reconstructed_research_accounts_v1/research_results.json').read_text())
    costed = costed['scenarios']['lag5_dividend']
    summaries = {}; comparisons = {}; matrix = bootstrap_draws()
    for phase,(first,last) in PHASES.items():
        indices = [i for i,d in dates.items() if f'{first}-01-01' <= d <= f'{last}-12-31']
        summaries[phase] = {}; books = {}
        with gzip.open(folder/f'{phase}_trace.jsonl.gz','wt') as trace:
            for mode in WEIGHT_FIELDS:
                def emit(row):
                    trace.write(json.dumps(dict(row,mode=mode,phase=phase),sort_keys=True,allow_nan=False)+'\n')
                book = simulate_zero_cost(indices, dates, factors, targets[mode], prices, events,
                                          mode, lag=5, dell_dividend=True, emit=emit)
                if book['fees'] != 0 or any(d.get('fees',0) != 0 for d in book['daily']):
                    raise ValueError('Nonzero fees in zero-cost counterfactual')
                summaries[phase][mode] = summarize(book); books[mode] = book
                print(json.dumps(dict(phase=phase,mode=mode,summary=summaries[phase][mode]),allow_nan=False),flush=True)
            summaries[phase]['cash'] = costed['phase_summaries'][phase]['cash']
        (folder/f'{phase}_accounts.json').write_text(json.dumps(books,indent=2,allow_nan=False)+'\n')
        if phase == 'evaluation':
            customer = np.array([r['monthly_return'] for r in books['customer']['monthly']])
            if len(customer) != 84:
                raise ValueError('Changed primary calendar')
            for mode in ('equal','own_price'):
                if not books['customer']['complete_account'] or not books[mode]['complete_account']:
                    comparisons[mode] = dict(assessable=False)
                    continue
                control = np.array([r['monthly_return'] for r in books[mode]['monthly']])
                delta = customer-control
                comparisons[mode] = dict(assessable=True,mean_monthly_difference=float(delta.mean()),
                    one_sided_98_75_lower=float(np.sort(delta[matrix].mean(axis=1))[62]),
                    customer_minus_control_cagr=summaries[phase]['customer']['net_cagr']-summaries[phase][mode]['net_cagr'])
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        scenarios={'zero_cost_lag5':dict(phase_summaries=summaries,primary_matched_comparisons=comparisons)},
        transaction_cost=0.,diagnostic_chosen_after_costed_result=True,
        model='Same conditional research reconstruction, with hypothetical free transactions; residual rights remain unpriced.',
        original_production_and_costed_outputs_unchanged=True,independent_money_replay_passed=False,
        profitable_edge_verified=False,fresh_holdout=False,freeze_sha256=sha(freeze_path),
        output_hashes={str(p.relative_to(OUT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file()})
    (OUT/'research_results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
