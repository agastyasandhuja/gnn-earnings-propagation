"""Seven fixed first-close accounts and six-comparison earnings-graph screen."""
import argparse
import csv
import datetime as dt
import json
import math
from pathlib import Path

import duckdb
import numpy as np

from sec_earnings_identity import sha
from wrds_customer_first_close_accounts import dictionaries, equity_account, proxy_account
from wrds_customer_momentum_accounts_recovered import summary

ROOT = Path(__file__).resolve().parents[1]
FORM = ROOT / 'output/sec_earnings_graph_v1'
FAST = ROOT / 'output/wrds_customer_first_close_v1'
OLD = ROOT / 'output/wrds_customer_momentum_identity_v2'
RECOVERY = ROOT / 'data/acquired/wrds_customer_daily_recovery_20261125'
FROZEN = ROOT / 'data/acquired/sec_graph_earnings_20261126'
FACTORS = ROOT / 'data/acquired/revision_replication_20261119/q5_factors_monthly_2025.csv'
OUT = FORM / 'accounts_v1'
PHASES = {'development': (24120,24155), 'validation': (24156,24227), 'evaluation': (24228,24311)}
EQUITY = ('customer','equal','own_earnings','own_price','customer_price')
COMPARATORS = ('equal','own_earnings','own_price','customer_price','market','cash')


def bootstrap_indices():
    rng = np.random.default_rng(17)
    draws = np.empty((5000,84), dtype=np.int16)
    for row in range(5000):
        sequence = []
        while len(sequence)<84:
            start = int(rng.integers(0,73))
            sequence.extend(range(start,start+12))
        draws[row] = sequence[:84]
    return draws


def complete_primary(book):
    if not book or book.get('complete_account') is not True:
        return False
    rows = book.get('monthly', [])
    if [r.get('period') for r in rows] != list(range(24228,24312)):
        return False
    return all(isinstance(r.get('monthly_return'), (int,float))
               and not isinstance(r['monthly_return'],bool) and math.isfinite(r['monthly_return'])
               and r['monthly_return']>=-1 for r in rows)


def compare_primary(books, summaries, coverage, indices):
    if indices.shape != (5000,84) or not np.issubdtype(indices.dtype,np.integer) or indices.min()<0 or indices.max()>83:
        raise ValueError('Invalid common fixed bootstrap draw matrix')
    comparisons = {}
    for mode in COMPARATORS:
        if not complete_primary(books.get('customer')) or not complete_primary(books.get(mode)):
            comparisons[mode] = {'assessable': False, 'reason': 'incomplete or misaligned 84-month account'}
            continue
        difference = np.array([a['monthly_return']-b['monthly_return']
                               for a,b in zip(books['customer']['monthly'],books[mode]['monthly'])])
        comparisons[mode] = {'assessable': True, 'mean_monthly_improvement': float(np.mean(difference)),
                             'lower_one_sided_99_1667': float(np.sort(difference[indices].mean(axis=1))[41]),
                             'higher_net_cagr': summaries['customer']['cagr']>summaries[mode]['cagr']}
    customer = summaries.get('customer', {})
    passed = (coverage and complete_primary(books.get('customer')) and customer.get('cagr') is not None
              and customer['cagr']>0 and all(c.get('assessable') and c['higher_net_cagr']
                  and c['mean_monthly_improvement']>0 and c['lower_one_sided_99_1667']>0 for c in comparisons.values()))
    return comparisons, bool(passed)


def attach(db, path):
    db.execute("ATTACH '"+str(path).replace("'","''")+"' AS formation (READ_ONLY)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    args = parser.parse_args()
    ready = (FORM / 'formation_freeze.json').exists()
    if args.dry_run:
        print(json.dumps({'formation_artifact_exists':ready,'accounts_evaluated':False,'comparators':list(COMPARATORS)})); return
    if not ready:
        raise ValueError('Frozen earnings graph targets required')
    if OUT.exists():
        raise ValueError('Preserve first new earnings-graph account evaluation')
    form = json.loads((FORM / 'formation_freeze.json').read_text())
    if sha(FORM / 'formation.duckdb')!=form['database_sha256'] or sha(FORM / 'formation_targets.parquet')!=form['targets_sha256']:
        raise ValueError('Frozen graph formation artifact changed')
    daily = json.loads((FAST / 'daily_panel_freeze.json').read_text())
    endpoint_audit = json.loads((RECOVERY / 'endpoint_independent_audit.json').read_text())
    if (sha(FAST / 'first_session.duckdb')!=daily['compact_database_sha256']
            or endpoint_audit.get('passed') is not True
            or sha(RECOVERY / 'endpoint_recovery_ledger.json')!=endpoint_audit['ledger_sha256']):
        raise ValueError('First-close source or endpoint audit changed')
    frozen = json.loads((FROZEN / 'account_implementation_pre_payoff_freeze.json').read_text())
    for name,digest in frozen['hashes'].items():
        if sha(ROOT / name)!=digest:
            raise ValueError('Pre-payoff account implementation/input changed: '+name)
    # The old independently audited engine/data are immutable dependencies; this
    # is not an independent audit of this new portfolio's cash account.
    prior = json.loads((FAST / 'accounts_v1/evaluation_freeze.json').read_text())
    for name,digest in prior['hashes'].items():
        if sha(ROOT / name)!=digest:
            raise ValueError('Original first-close engine/source changed: '+name)
    OUT.mkdir()
    files = [Path(__file__), FORM / 'formation_freeze.json', FORM / 'formation.duckdb', FORM / 'formation_targets.parquet',
             FROZEN / 'account_implementation_pre_payoff_freeze.json', FAST / 'accounts_v1/evaluation_freeze.json',
             FAST / 'daily_panel_freeze.json', RECOVERY / 'endpoint_recovery_ledger.json', FACTORS]
    freeze_path = OUT / 'evaluation_freeze.json'
    freeze_path.write_text(json.dumps({'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'new_payoffs_scored':False,
        'hashes':{str(p.relative_to(ROOT)):sha(p) for p in files}},indent=2)+'\n')
    indices = bootstrap_indices()
    np.save(OUT / 'bootstrap_indices.npy',indices,allow_pickle=False)
    targets = {}
    with duckdb.connect(str(FORM / 'formation.duckdb'),read_only=True) as db:
        for h,p,c,e,oe,op,cp in db.execute('''SELECT holding_period,permno,customer_weight,equal_weight,
                own_earnings_weight,own_price_weight,customer_price_weight FROM formation_targets''').fetchall():
            month = targets.setdefault(h,{mode:{} for mode in EQUITY})
            for mode,weight in zip(EQUITY,(c,e,oe,op,cp)):
                if weight>0: month[mode][p]=weight
        calendar = {h:(first,last,n) for h,first,last,n in db.execute('SELECT * FROM calendar').fetchall()}
    with duckdb.connect(str(FAST / 'first_session.duckdb'),read_only=True) as db:
        attach(db,FORM / 'formation.duckdb')
        first = {(r['permno'],r['period']):r for r in dictionaries(db,'''SELECT d.* FROM first_session d JOIN
            (SELECT permno,holding_period AS period FROM formation.formation_targets UNION
             SELECT permno,holding_period+1 AS period FROM formation.formation_targets) needed USING(permno,period)''')}
        first_market = dict(db.execute('SELECT period,ret FROM market_first_session WHERE variants=1').fetchall())
    with duckdb.connect(str(OLD / 'panel.duckdb'),read_only=True) as db:
        attach(db,FORM / 'formation.duckdb')
        returns = {(r['permno'],r['period']):r for r in dictionaries(db,'''SELECT d.* FROM monthly_returns d JOIN
            (SELECT DISTINCT permno,holding_period AS period FROM formation.formation_targets) needed USING(permno,period)''')}
        quotes = {(r['permno'],r['period']):r for r in dictionaries(db,'''SELECT q.* FROM monthly_quotes q JOIN
            (SELECT permno,holding_period-1 AS period FROM formation.formation_targets UNION
             SELECT permno,holding_period AS period FROM formation.formation_targets) needed USING(permno,period)''')}
        market = dict(db.execute('SELECT period,ret FROM market_returns WHERE variants=1').fetchall())
    for row in json.loads((RECOVERY / 'endpoint_recovery_ledger.json').read_text())['return_overrides']:
        key = row['permno'],row['period']
        if key in returns:
            returns[key]={'ret':row['return'],'retflag':'EP','delflag':'N','variants':1}
    rf = {}
    with FACTORS.open(newline='',encoding='utf-8-sig') as stream:
        for row in csv.DictReader(stream):rf[int(row['year'])*12+int(row['month'])-1]=float(row['R_F'])/100
    accounts = {}; summaries = {}; artifacts = {}
    for phase,(start,end) in PHASES.items():
        periods = list(range(start,end+1))
        books = {mode:equity_account(periods,targets,first,quotes,returns,calendar,rf,mode) for mode in EQUITY}
        books.update({mode:proxy_account(periods,market,first_market,calendar,rf,mode) for mode in ('market','cash')})
        path = OUT / (phase+'_accounts.json')
        path.write_text(json.dumps(books,indent=2,allow_nan=False)+'\n')
        artifacts[phase]={'path':str(path.relative_to(ROOT)),'sha256':sha(path)}
        summaries[phase]={mode:summary(book) for mode,book in books.items()};accounts[phase]=books
    coverage_rows = {row['holding_period']:row for row in form['coverage']}
    coverage = all(h in coverage_rows and coverage_rows[h]['cohort']>=200 and coverage_rows[h]['selected']>=40
                   and coverage_rows[h]['max_weight'] is not None and coverage_rows[h]['max_weight']<=.05
                   for h in range(24228,24312))
    comparisons,passed = compare_primary(accounts['evaluation'],summaries['evaluation'],coverage,indices)
    result = {'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'evaluation_freeze_sha256':sha(freeze_path),
              'bootstrap_indices_sha256':sha(OUT / 'bootstrap_indices.npy'),'bootstrap_lower_sorted_index':41,
              'phase_summaries':summaries,'account_files':artifacts,'primary_comparisons':comparisons,
              'coverage_pass':coverage,'numerical_candidate_screen_pass':passed,
              'independent_source_feature_formation_and_account_audits_passed':False,'profitable_edge_verified':False,
              'limitations':['Historical research with project-wide search risk; not a pristine holdout.',
                  'Fractional closing execution and capacity unverified.', 'Provider terminal cash receipt timing unverified.',
                  'Cash proxy uses geometric monthly-to-daily splitting, not actual broker interest.',
                  'A numerical candidate requires independent reconstruction and new confirmation.']}
    (OUT / 'account_results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'phase_summaries':summaries,'primary_comparisons':comparisons,
                      'coverage_pass':coverage,'numerical_candidate_screen_pass':passed,'profitable_edge_verified':False},indent=2))


if __name__=='__main__':
    main()
