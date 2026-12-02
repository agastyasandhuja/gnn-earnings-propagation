"""Exact table equality of two pre-payoff deterministic graph formations."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / 'output/sec_earnings_graph_income_screen_v3'
REPLAY = ROOT / 'output/sec_earnings_graph_income_screen_v3_repeatcheck'
TABLES = ('earnings', 'industry_earnings', 'links', 'signals', 'cohort', 'ranked_targets', 'formation_targets', 'calendar')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    output = CANONICAL / 'deterministic_replay_audit.json'
    if output.exists():
        raise ValueError('Preserve the exact replay audit')
    freezes = []
    for directory in (CANONICAL, REPLAY):
        manifest = json.loads((directory / 'formation_freeze.json').read_text())
        if manifest.get('aggregation_order') != 'ascending_numeric_value_no_rounding':
            raise ValueError('Unexpected reduction policy')
        if sha(directory / 'formation.duckdb') != manifest['database_sha256'] or sha(directory / 'formation_targets.parquet') != manifest['targets_sha256']:
            raise ValueError('Frozen formation payload changed')
        for name, expected in json.loads((directory / 'pre_assembly_freeze.json').read_text())['hashes'].items():
            if sha(ROOT / name) != expected:
                raise ValueError('Replayed formation input changed')
        freezes.append(manifest)
    if freezes[0]['counts'] != freezes[1]['counts'] or freezes[0]['coverage'] != freezes[1]['coverage']:
        raise ValueError('Repeated formation counts/coverage differ')
    results = {}
    with duckdb.connect(str(CANONICAL / 'formation.duckdb'), read_only=True) as db:
        db.execute("SET memory_limit='768MB'").fetchall()
        db.execute("ATTACH '" + str(REPLAY / 'formation.duckdb').replace("'", "''") + "' AS replay (READ_ONLY)").fetchall()
        for table in TABLES:
            # Table identifiers come only from this fixed internal tuple.
            query = f'''SELECT count(*) FROM (
                (SELECT * FROM main.{table} EXCEPT ALL SELECT * FROM replay.{table})
                UNION ALL (SELECT * FROM replay.{table} EXCEPT ALL SELECT * FROM main.{table}))'''
            different = db.execute(query).fetchall()[0][0]
            rows = db.execute('SELECT count(*) FROM main.' + table).fetchall()[0][0]
            results[table] = dict(rows=rows, differing_rows=different)
            if different:
                raise ValueError('Repeated table differs: ' + table + ' ' + str(different))
    files = [Path(__file__)]
    for directory in (CANONICAL, REPLAY):
        files.extend(directory / name for name in ('formation_freeze.json', 'pre_assembly_freeze.json', 'formation.duckdb', 'formation_targets.parquet'))
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), passed=True,
                  exact_all_column_table_comparisons=results,
                  hashes={str(p.relative_to(ROOT)): sha(p) for p in files}, payoffs_scored=False,
                  scope='Exact complete multiset equality of every materialized earnings/industry/graph/signal/cohort/rank/target/calendar row in independently repeated ordered-average formation. No tolerance or rounding; no returns evaluated. Independent source/financial graph reconstruction remains a separate audit.')
    with output.open('x') as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
