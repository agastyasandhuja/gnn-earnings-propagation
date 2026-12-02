"""Fixed graph earnings signals and common-cohort portfolio targets; no payoffs."""
import argparse
import datetime as dt
import json
from pathlib import Path

import duckdb

from sec_earnings_identity import sha

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ROOT / 'output/sec_stock_earnings_features_v1'
OLD = ROOT / 'output/wrds_customer_momentum_identity_v2'
FAST = ROOT / 'output/wrds_customer_first_close_v1'
GRAPH = ROOT / 'output/wrds_full_company_graph'
OUT = ROOT / 'output/sec_earnings_graph_v1'
FROZEN = ROOT / 'data/acquired/sec_graph_earnings_20261126'
WEIGHTS = ('customer_weight', 'own_earnings_weight', 'own_price_weight', 'customer_price_weight', 'equal_weight')

# Explicit value order prevents parallel reduction order from changing nearly
# tied scores. No rounding, signal transformation or economic weighting.
INDUSTRY_MEAN_SQL = 'avg(growth ORDER BY growth)'
_CUSTOMER_EPS_VALUE = "CASE WHEN ce.status='usable' THEN ce.growth-i.industry_growth END"
CUSTOMER_EPS_MEAN_SQL = f'avg({_CUSTOMER_EPS_VALUE} ORDER BY {_CUSTOMER_EPS_VALUE})'
CUSTOMER_PRICE_MEAN_SQL = 'avg(c.ret-c.industry_ret ORDER BY c.ret-c.industry_ret)'


def attach(db, path, alias):
    if alias not in ('old', 'fast', 'graph'):
        raise ValueError('Unexpected fixed database alias')
    db.execute("ATTACH '" + str(path).replace("'", "''") + "' AS " + alias + ' (READ_ONLY)')


def create_ranked_targets(db):
    """One common cohort, identical industry mass, fixed positive-signal ranks."""
    db.execute('''CREATE TABLE cohort AS SELECT * FROM (
        SELECT *,count(*) OVER(PARTITION BY holding_period,sector) AS industry_n FROM signals
        ) WHERE industry_n>=10''')
    db.execute('''CREATE TABLE ranked_targets AS WITH ranks AS (
        SELECT *,count(*) OVER(PARTITION BY holding_period) AS cohort_n,
        row_number() OVER(PARTITION BY holding_period,sector ORDER BY customer_earnings_signal DESC,permno) AS customer_rank,
        row_number() OVER(PARTITION BY holding_period,sector ORDER BY own_earnings_signal DESC,permno) AS own_earnings_rank,
        row_number() OVER(PARTITION BY holding_period,sector ORDER BY own_price_signal DESC,permno) AS own_price_rank,
        row_number() OVER(PARTITION BY holding_period,sector ORDER BY customer_price_signal DESC,permno) AS customer_price_rank
        FROM cohort)
        SELECT *,1.0/cohort_n AS equal_weight,
        CASE WHEN customer_rank<=floor(industry_n/5) THEN 1.0*industry_n/cohort_n/floor(industry_n/5) ELSE 0 END AS customer_weight,
        CASE WHEN own_earnings_rank<=floor(industry_n/5) THEN 1.0*industry_n/cohort_n/floor(industry_n/5) ELSE 0 END AS own_earnings_weight,
        CASE WHEN own_price_rank<=floor(industry_n/5) THEN 1.0*industry_n/cohort_n/floor(industry_n/5) ELSE 0 END AS own_price_weight,
        CASE WHEN customer_price_rank<=floor(industry_n/5) THEN 1.0*industry_n/cohort_n/floor(industry_n/5) ELSE 0 END AS customer_price_weight
        FROM ranks''')


def export_targets(db, path):
    """Drain the final scalar result before DuckDB2's relation export API."""
    db.fetchall()
    db.table('formation_targets').order('holding_period,permno').write_parquet(str(path), compression='zstd')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    ready = (FEATURES / 'manifest.json').exists()
    if args.dry_run:
        print(json.dumps({'stock_feature_artifact_exists': ready, 'graph_targets_built': False,
                          'payoffs_scored': False})); return
    if not ready:
        raise ValueError('Complete stock earnings feature artifact required')
    if OUT.exists():
        raise ValueError('Preserve existing graph formation artifacts')
    feature_manifest = json.loads((FEATURES / 'manifest.json').read_text())
    if sha(FEATURES / 'stock_features.jsonl.gz') != feature_manifest['features_sha256']:
        raise ValueError('Stock earnings feature artifact changed')
    old = json.loads((OLD / 'formation_freeze.json').read_text())
    fast = json.loads((FAST / 'formation_freeze.json').read_text())
    if sha(OLD / 'panel.duckdb') != old['database_sha256'] or sha(FAST / 'formation.duckdb') != fast['database_sha256']:
        raise ValueError('Fixed historical stock/calendar database changed')
    if sha(GRAPH / 'company_graph.duckdb') != '3c2f21798d41d2b77b9b90c9b4d1fd127910f8b1d6522b76399ac85fb5657a35':
        raise ValueError('Fixed historical graph changed')
    frozen = json.loads((FROZEN / 'graph_formation_implementation_pre_payoff_freeze.json').read_text())
    for name, digest in frozen['hashes'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Pre-payoff graph formation implementation/input changed')
    OUT.mkdir()
    inputs = [Path(__file__), FEATURES / 'manifest.json', OLD / 'formation_freeze.json', FAST / 'formation_freeze.json',
              FROZEN / 'graph_formation_implementation_pre_payoff_freeze.json']
    (OUT / 'pre_assembly_freeze.json').write_text(json.dumps({
        'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'payoffs_scored': False,
        'hashes': {str(p.relative_to(ROOT)): sha(p) for p in inputs}}, indent=2) + '\n')
    database = OUT / 'formation.duckdb'
    with duckdb.connect(str(database)) as db:
        db.execute("SET memory_limit='1GB'")
        attach(db, OLD / 'panel.duckdb', 'old'); attach(db, FAST / 'formation.duckdb', 'fast')
        attach(db, GRAPH / 'company_graph.duckdb', 'graph')
        db.execute('''CREATE TABLE earnings AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',
            columns={permno:'BIGINT',signal_period:'BIGINT',holding_period:'BIGINT',sector:'INTEGER',
                     graph_date:'DATE',signal_date:'DATE',status:'VARCHAR',cik:'VARCHAR',gvkey:'VARCHAR',
                     filed:'DATE',available_date:'DATE',growth:'DOUBLE'})''', [str(FEATURES / 'stock_features.jsonl.gz')])
        if db.execute('SELECT count(*) FROM earnings').fetchone()[0] != feature_manifest['stock_month_rows']:
            raise ValueError('Incomplete stock feature rows')
        if db.execute('''SELECT count(*) FROM (SELECT permno,signal_period,count(*) n FROM earnings GROUP BY 1,2 HAVING n<>1)''').fetchone()[0]:
            raise ValueError('Ambiguous stock earnings feature key')
        if db.execute("SELECT count(*) FROM earnings WHERE status='usable' AND (growth IS NULL OR NOT isfinite(growth) OR abs(growth)>1 OR available_date>signal_date OR filed>signal_date)").fetchone()[0]:
            raise ValueError('Invalid usable feature or availability')
        db.execute(f"CREATE TABLE industry_earnings AS SELECT signal_period,sector,{INDUSTRY_MEAN_SQL} AS industry_growth,count(*) AS members FROM earnings WHERE status='usable' GROUP BY 1,2")
        # Rebuild all graph months, including October 2025, from the immutable
        # full graph. The older delayed-price link table ends one month earlier.
        db.execute('''CREATE TABLE links AS SELECT DISTINCT m.period AS graph_period,
            m.month_end AS graph_date,m.company_id AS supplier_id,m.permno AS supplier_permno,e.customer_id
            FROM old.company_security_mapping m JOIN graph.supply_intervals e ON m.company_id=e.supplier_id
            AND e.start_date<m.month_end AND e.end_date>m.month_end
            WHERE m.period+2 BETWEEN 24120 AND 24311''')
        db.execute(f'''CREATE TABLE signals AS SELECT a.graph_period+2 AS holding_period,
            a.graph_date,s.month_end AS signal_date,a.supplier_id,a.supplier_permno AS permno,s.sector,
            se.growth AS own_earnings_signal,s.ret AS own_price_signal,
            {CUSTOMER_EPS_MEAN_SQL} AS customer_earnings_signal,
            {CUSTOMER_PRICE_MEAN_SQL} AS customer_price_signal,
            count(*) AS known_customer_links,count(cm.permno) AS mapped_customers,
            count(c.ret) AS price_usable_customers,count(*) FILTER(WHERE ce.status='usable') AS earnings_usable_customers
            FROM links a JOIN old.features s ON s.period=a.graph_period+1 AND s.permno=a.supplier_permno
            JOIN earnings se ON se.signal_period=s.period AND se.permno=s.permno AND se.status='usable'
            LEFT JOIN old.company_security_mapping cm ON cm.period=a.graph_period AND cm.company_id=a.customer_id
            LEFT JOIN old.features c ON c.period=a.graph_period+1 AND c.permno=cm.permno AND c.permno<>s.permno
            LEFT JOIN earnings ce ON ce.signal_period=c.period AND ce.permno=c.permno
            LEFT JOIN industry_earnings i ON i.signal_period=c.period AND i.sector=c.sector
            GROUP BY ALL HAVING count(*) FILTER(WHERE ce.status='usable')>0''')
        if db.execute('''SELECT count(*) FROM (SELECT holding_period,permno,count(*) n FROM signals GROUP BY 1,2 HAVING n<>1)''').fetchone()[0]:
            raise ValueError('Multiple graph suppliers share a cohort stock key')
        if db.execute('''SELECT count(*) FROM signals WHERE customer_earnings_signal IS NULL
            OR NOT isfinite(customer_earnings_signal) OR customer_price_signal IS NULL OR NOT isfinite(customer_price_signal)''').fetchone()[0]:
            raise ValueError('Undefined common-cohort comparison signal')
        create_ranked_targets(db)
        db.execute('''CREATE TABLE calendar AS SELECT * FROM fast.calendar''')
        db.execute('''CREATE TABLE formation_targets AS SELECT r.*,h.month_end AS holding_month,
            c.first_session AS planned_trade_date FROM ranked_targets r JOIN old.calendar h ON h.period=r.holding_period
            JOIN calendar c ON c.period=r.holding_period''')
        if db.execute('SELECT count(*) FROM formation_targets').fetchone()[0] != db.execute('SELECT count(*) FROM ranked_targets').fetchone()[0]:
            raise ValueError('Incomplete holding/execution calendar join')
        if db.execute('''SELECT count(*) FROM formation_targets WHERE NOT
            (graph_date<signal_date AND signal_date<planned_trade_date AND planned_trade_date<holding_month)''').fetchone()[0]:
            raise ValueError('Temporal order violation')
        weight_sums = db.execute('''SELECT holding_period,sum(customer_weight),sum(own_earnings_weight),
            sum(own_price_weight),sum(customer_price_weight),sum(equal_weight) FROM formation_targets GROUP BY 1''').fetchall()
        if any(abs(total-1)>1e-10 for row in weight_sums for total in row[1:]):
            raise ValueError('Portfolio weight budget differs from one')
        observed = {row[0]: row[1:] for row in db.execute('''SELECT holding_period,count(*),
            count(*) FILTER(WHERE customer_weight>0),max(customer_weight) FROM formation_targets GROUP BY 1''').fetchall()}
        coverage = [{'holding_period': h, 'cohort': observed.get(h, (0,0,None))[0],
                     'selected': observed.get(h, (0,0,None))[1], 'max_weight': observed.get(h, (0,0,None))[2]}
                    for h in range(24120,24312)]
        counts = {table: db.execute('SELECT count(*) FROM '+table).fetchone()[0]
                  for table in ('earnings','industry_earnings','links','signals','cohort','formation_targets')}
        export_targets(db, OUT / 'formation_targets.parquet')
        for alias in ('old','fast','graph'): db.execute('DETACH '+alias)
        db.execute('CHECKPOINT')
    result = {'aggregation_order': 'ascending_numeric_value_no_rounding', 'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'payoffs_scored': False,
              'database_sha256': sha(database), 'targets_sha256': sha(OUT / 'formation_targets.parquet'),
              'counts': counts, 'coverage': coverage,
              'primary_coverage_pass': all(r['cohort']>=200 and r['selected']>=40 and r['max_weight'] is not None and r['max_weight']<=.05
                                           for r in coverage if r['holding_period']>=24228),
              'independent_feature_and_formation_audits_passed': False,
              'scope': 'Fixed same-cohort industry-weighted earnings graph and four equity comparators. No portfolio returns or working-edge claim.'}
    (OUT / 'formation_freeze.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k:v for k,v in result.items() if k!='coverage'}, indent=2))


if __name__ == '__main__':
    main()
