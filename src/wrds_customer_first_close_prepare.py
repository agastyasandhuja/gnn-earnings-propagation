"""Build fixed first-close targets without evaluating new strategy returns."""
import csv
import datetime as dt
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / 'output/wrds_customer_momentum_identity_v2'
DATA = ROOT / 'data/acquired/wrds_customer_first_close_20261126'
OUT = ROOT / 'output/wrds_customer_first_close_v1'


def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()


def attach(db, path, alias):
    # Both paths and aliases are fixed program constants; no vendor text is executable.
    if alias not in ('old', 'graph'): raise ValueError('Unknown source alias')
    db.execute("ATTACH '" + str(path).replace("'", "''") + "' AS " + alias + ' (READ_ONLY)')


def main():
    OUT.mkdir(exist_ok=True)
    target = OUT / 'formation_targets.parquet'
    database = OUT / 'formation.duckdb'
    if database.exists() or target.exists(): raise ValueError('Preserve existing formation artifacts')
    freeze = json.loads((DATA / 'protocol_freeze.json').read_text())
    for name, digest in freeze['hashes'].items():
        if sha(ROOT / name) != digest: raise ValueError('Protocol source changed: ' + name)
    days = set()
    with gzip.open(ROOT / 'data/acquired/wrds_customer_daily_recovery_20261125/daily_ciz.csv.gz',
                   'rt', newline='', encoding='utf-8-sig') as stream:
        for r in csv.DictReader(stream):
            if r['PERMNO'] == '84398':
                assert r['DlyPrcFlg'] == 'TR' and float(r['DlyPrc']) > 0
                days.add(dt.date.fromisoformat(r['DlyCalDt']))
    grouped = defaultdict(list)
    for day in sorted(days): grouped[day.year * 12 + day.month - 1].append(day)
    calendar = [(h, dates[0], dates[-1], len(dates)) for h, dates in sorted(grouped.items())]
    with duckdb.connect(str(database)) as db:
        db.execute("SET memory_limit='1GB'")
        attach(db, OLD / 'panel.duckdb', 'old')
        attach(db, ROOT / 'output/wrds_full_company_graph/company_graph.duckdb', 'graph')
        db.execute('CREATE TABLE calendar(period BIGINT,first_session DATE,last_session DATE,sessions BIGINT)')
        db.executemany('INSERT INTO calendar VALUES (?,?,?,?)', calendar)
        assert db.execute('SELECT count(*) FROM calendar c JOIN old.calendar o USING(period) WHERE c.last_session<>o.last_session').fetchone()[0] == 0
        # Exactly the same G/S inputs yield exactly the same scores/ranks/weights.
        # Reuse independently audited rows for all 251 overlapping months, changing dates only.
        db.execute('''CREATE TABLE shifted_targets AS SELECT f.* REPLACE(
          f.holding_period-1 AS holding_period,h.month_end AS holding_month,
          c.first_session AS planned_trade_date)
          FROM old.formation_targets f JOIN old.calendar h ON h.period=f.holding_period-1
          JOIN calendar c ON c.period=h.period WHERE h.period BETWEEN 24060 AND 24311''')
        # The last fast holding month has no old delayed target, so construct it from
        # the same audited historical mapping/features and immutable full graph.
        db.execute('''CREATE TABLE last_links AS SELECT DISTINCT m.period AS graph_period,
          m.month_end AS graph_date,m.company_id AS supplier_id,m.permno AS supplier_permno,e.customer_id
          FROM old.company_security_mapping m JOIN graph.supply_intervals e ON m.company_id=e.supplier_id
          AND e.start_date<m.month_end AND e.end_date>m.month_end WHERE m.period=24309''')
        db.execute('''CREATE TABLE last_signals AS SELECT a.graph_period+2 AS holding_period,
          a.graph_date,s.month_end AS signal_date,a.supplier_id,a.supplier_permno AS permno,
          s.sector,s.ret AS own_signal,avg(c.ret-c.industry_ret) AS customer_signal,
          count(*) AS known_customer_links,count(cm.permno) AS mapped_customers,count(c.ret) AS usable_customers
          FROM last_links a JOIN old.features s ON s.period=a.graph_period+1 AND s.permno=a.supplier_permno
          LEFT JOIN old.company_security_mapping cm ON cm.period=a.graph_period AND cm.company_id=a.customer_id
          LEFT JOIN old.features c ON c.period=a.graph_period+1 AND c.permno=cm.permno AND c.permno<>s.permno
          GROUP BY ALL HAVING count(c.ret)>0''')
        db.execute('''CREATE TABLE last_targets AS WITH cohort AS (
          SELECT * FROM (SELECT *,count(*) OVER(PARTITION BY holding_period,sector) AS industry_n
          FROM last_signals) WHERE industry_n>=10), ranked AS (
          SELECT *,count(*) OVER(PARTITION BY holding_period) AS cohort_n,
          row_number() OVER(PARTITION BY holding_period,sector ORDER BY customer_signal DESC,permno) AS customer_rank,
          row_number() OVER(PARTITION BY holding_period,sector ORDER BY own_signal DESC,permno) AS own_rank FROM cohort)
          SELECT r.*,h.month_end AS holding_month,c.first_session AS planned_trade_date,
          1.0/cohort_n AS equal_weight,
          CASE WHEN customer_rank<=floor(industry_n/5) THEN 1.0*industry_n/cohort_n/floor(industry_n/5) ELSE 0 END AS customer_weight,
          CASE WHEN own_rank<=floor(industry_n/5) THEN 1.0*industry_n/cohort_n/floor(industry_n/5) ELSE 0 END AS own_weight
          FROM ranked r JOIN old.calendar h ON h.period=r.holding_period JOIN calendar c ON c.period=r.holding_period''')
        db.execute('CREATE TABLE formation_targets AS SELECT * FROM shifted_targets UNION ALL BY NAME SELECT * FROM last_targets')
        assert db.execute('SELECT count(DISTINCT holding_period) FROM shifted_targets').fetchone()[0] == 251
        assert db.execute('SELECT count(DISTINCT holding_period) FROM formation_targets').fetchone()[0] == 252
        assert db.execute('''SELECT count(*) FROM formation_targets WHERE NOT
          (graph_date<signal_date AND signal_date<planned_trade_date AND planned_trade_date<holding_month)''').fetchone()[0] == 0
        assert db.execute('''SELECT count(*) FROM (SELECT holding_period,permno,count(*) n FROM formation_targets GROUP BY 1,2 HAVING n>1)''').fetchone()[0] == 0
        coverage = db.execute('''SELECT holding_period,count(*),count(*) FILTER(WHERE customer_weight>0),max(customer_weight),
          sum(equal_weight),sum(customer_weight),sum(own_weight) FROM formation_targets GROUP BY 1 ORDER BY 1''').fetchall()
        assert all(all(abs(w-1)<1e-10 for w in r[4:]) for r in coverage)
        db.table('formation_targets').order('holding_period,permno').write_parquet(str(target), compression='zstd')
        rows = db.execute('SELECT count(*) FROM formation_targets').fetchone()[0]
        last_rows = db.execute('SELECT count(*) FROM last_targets').fetchone()[0]
        db.execute('DETACH old'); db.execute('DETACH graph'); db.execute('CHECKPOINT')
    artifact = {'at_utc': dt.datetime.now(dt.timezone.utc).isoformat(), 'new_payoffs_scored': False,
                'protocol_freeze_sha256': sha(DATA / 'protocol_freeze.json'),
                'implementation_sha256': sha(Path(__file__)), 'database_sha256': sha(database),
                'targets_sha256': sha(target), 'months': 252, 'target_rows': rows,
                'unchanged_audited_score_and_weight_months_shifted': 251,
                'new_december_2025_target_rows': last_rows, 'coverage': coverage,
                'primary_coverage_pass': all(r[1]>=200 and r[2]>=40 and r[3]<=.05 for r in coverage if r[0]>=24228),
                'independent_formation_audit_pass': False,
                'note': '251 months reuse exact independently audited G/S scores, ranks and weights with earlier first-close execution; final month rebuilt from same frozen graph/mapping/features. First-session calendar comes from the previously retained SPY daily source, without scoring new timing payoffs.'}
    (OUT / 'formation_freeze.json').write_text(json.dumps(artifact, indent=2) + '\n')
    print(json.dumps({k:v for k,v in artifact.items() if k!='coverage'}, indent=2))


if __name__ == '__main__': main()
