"""Build a private typed Revere company graph; historical tradability is unverified."""
import argparse
import csv
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data/acquired/wrds_graph_20261125'
OUT = ROOT/'output/wrds_full_company_graph'
REQUIRED = {'id','rel_type','source_company_id','target_company_id','start_','end_',
            'source_name','target_name','source_ticker','target_ticker',
            'source_cusip','target_cusip','source_isin','target_isin',
            'revenue_percent','percent_estimated'}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def validate_source(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 512*1024**2:
        raise ValueError('Missing, linked or oversized source')
    with gzip.open(path,'rt',newline='',encoding='utf-8-sig') as stream:
        fields = next(csv.reader(stream))
    if len(fields) != len(set(fields)) or not REQUIRED <= set(fields):
        raise ValueError('Duplicate or missing stable-ID/date columns')
    return fields


def transform(db):
    # No vendor text is executed. All SQL identifiers and transformations are fixed.
    db.execute("""
      CREATE TABLE claim_versions AS
      SELECT id AS claim_id, rel_type, source_company_id, target_company_id,
             try_cast(start_ AS DATE) AS start_date,
             try_cast(end_ AS DATE) AS end_date,
             start_ AS raw_start, end_ AS raw_end, count(*) AS source_rows,
             count(DISTINCT struct_pack(revenue_percent,percent_estimated)) AS exposure_variants
      FROM raw_relationships
      GROUP BY id, rel_type, source_company_id, target_company_id, start_, end_
    """)
    db.execute("""
      CREATE TABLE rejected_claim_versions AS
      SELECT *, CASE
        WHEN claim_id IS NULL OR source_company_id IS NULL OR target_company_id IS NULL
          THEN 'missing_stable_identity'
        WHEN source_company_id=target_company_id THEN 'self_relationship'
        WHEN start_date IS NULL OR end_date IS NULL THEN 'missing_or_invalid_date'
        WHEN start_date > end_date THEN 'reversed_interval'
        WHEN start_date >= DATE '4000-01-01' THEN 'future_start_sentinel'
        ELSE NULL END AS reason
      FROM claim_versions
      WHERE claim_id IS NULL OR source_company_id IS NULL OR target_company_id IS NULL
         OR source_company_id=target_company_id OR start_date IS NULL OR end_date IS NULL
         OR start_date > end_date OR start_date >= DATE '4000-01-01'
    """)
    db.execute("""
      CREATE TABLE typed_relationships AS
      SELECT c.* FROM claim_versions c
      WHERE claim_id IS NOT NULL AND source_company_id IS NOT NULL AND target_company_id IS NOT NULL
        AND source_company_id<>target_company_id AND start_date IS NOT NULL AND end_date IS NOT NULL
        AND start_date<=end_date AND start_date < DATE '4000-01-01'
    """)
    db.execute("""
      CREATE TABLE supply_intervals AS
      WITH oriented AS (
        SELECT CASE WHEN rel_type='CUSTOMER' THEN source_company_id ELSE target_company_id END AS supplier_id,
               CASE WHEN rel_type='CUSTOMER' THEN target_company_id ELSE source_company_id END AS customer_id,
               start_date, end_date, claim_id, source_rows, exposure_variants
        FROM typed_relationships WHERE rel_type IN ('CUSTOMER','SUPPLIER')
      )
      SELECT supplier_id, customer_id, start_date, end_date,
             count(*) AS supporting_claim_versions, count(DISTINCT claim_id) AS supporting_claim_ids,
             sum(source_rows) AS supporting_source_rows,
             bool_or(exposure_variants>1) AS conflicting_exposure_versions
      FROM oriented GROUP BY supplier_id,customer_id,start_date,end_date
    """)
    db.execute("""
      CREATE TABLE company_aliases AS
      SELECT source_company_id AS company_id, source_name AS name, source_ticker AS ticker,
             source_cusip AS cusip, source_isin AS isin
      FROM raw_relationships WHERE source_company_id IS NOT NULL
      UNION
      SELECT target_company_id, target_name, target_ticker, target_cusip, target_isin
      FROM raw_relationships WHERE target_company_id IS NOT NULL
    """)
    db.execute("""
      CREATE TABLE nodes AS
      SELECT company_id, count(*) AS alias_variants,
             count(DISTINCT name) AS names, count(DISTINCT ticker) AS tickers,
             count(DISTINCT cusip) AS cusips, count(DISTINCT isin) AS isins
      FROM company_aliases GROUP BY company_id
    """)
    # Preserve raw dates and zero-day versions. Strict interiors avoid assuming endpoint inclusivity.
    db.execute("""
      CREATE TABLE year_end_interior_snapshot_counts AS
      SELECT year, count(DISTINCT (supplier_id,customer_id))
                   FILTER (WHERE supplier_id IS NOT NULL) AS distinct_supply_pairs
      FROM range(2003,2026) y(year)
      LEFT JOIN supply_intervals s ON s.start_date < make_date(year::INTEGER,12,31)
                                  AND s.end_date > make_date(year::INTEGER,12,31)
      GROUP BY year ORDER BY year
    """)


def inventory(db):
    def scalar(sql): return db.execute(sql).fetchone()[0]
    counts = {name:scalar('SELECT count(*) FROM '+name) for name in (
        'raw_relationships','claim_versions','rejected_claim_versions','typed_relationships',
        'supply_intervals','company_aliases','nodes')}
    counts['distinct_relationship_ids'] = scalar('SELECT count(DISTINCT id) FROM raw_relationships')
    counts['raw_zero_day_versions'] = scalar("SELECT count(*) FROM raw_relationships WHERE start_=end_")
    counts['supply_zero_day_intervals'] = scalar('SELECT count(*) FROM supply_intervals WHERE start_date=end_date')
    counts['distinct_supply_pairs_all_history'] = scalar('SELECT count(DISTINCT (supplier_id,customer_id)) FROM supply_intervals')
    return {'counts':counts,
            'relationship_types':dict(db.execute('SELECT rel_type,count(*) FROM raw_relationships GROUP BY rel_type ORDER BY rel_type').fetchall()),
            'rejection_reasons':dict(db.execute('SELECT reason,count(*) FROM rejected_claim_versions GROUP BY reason ORDER BY reason').fetchall()),
            'year_end_strict_interior_supply_pairs':dict(db.execute('SELECT * FROM year_end_interior_snapshot_counts').fetchall())}


def build(source, output):
    import duckdb
    source=source.resolve(); output=output.resolve()
    if not source.is_relative_to(ROOT) or not output.is_relative_to(ROOT):
        raise ValueError('Licensed graph inputs and outputs must remain in the project')
    fields=validate_source(source)
    verification=json.loads((DATA/'export_copy_verification.json').read_text())
    integrity=json.loads((DATA/'gzip_integrity.json').read_text())
    if sha(source) != verification['sha256'] or not integrity['gzip_crc_and_length_verified']:
        raise ValueError('Source hash or complete decompression verification missing')
    if source.stat().st_size != integrity['compressed_bytes']:
        raise ValueError('Integrity record does not match source size')
    output.mkdir(exist_ok=True,parents=True)
    target=output/'company_graph.duckdb'
    if target.exists() or (output/'manifest.json').exists():
        raise ValueError('Preserve existing graph build')
    db=duckdb.connect(str(target))
    try:
        db.execute("SET memory_limit='768MB'")
        db.execute('SET threads=2')
        db.execute('SET temp_directory=?',[str(output/'temporary')])
        db.execute('SET max_temp_directory_size=\'5GB\'')
        db.execute('SET preserve_insertion_order=false')
        db.execute("""CREATE TABLE raw_relationships AS SELECT * FROM read_csv(
            ?, header=true, all_varchar=true, compression='gzip', strict_mode=true,
            ignore_errors=false, null_padding=false, maximum_line_size=1048576)""",[str(source)])
        count=db.execute('SELECT count(*) FROM raw_relationships').fetchone()[0]
        if count != 6652216:
            raise ValueError('CSV rows do not match completed WRDS query')
        print(json.dumps({'phase':'raw_ingested','rows':count}),flush=True)
        transform(db)
        report=inventory(db)
        db.execute('CHECKPOINT')
    finally:
        db.close()
    report.update({'built_at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
                   'query_id':11951808,'raw_source':str(source.relative_to(ROOT)),
                   'source_sha256':sha(source),'code_sha256':sha(Path(__file__)),
                   'database_sha256':sha(target),'database_bytes':target.stat().st_size,
                   'columns':fields,'stable_company_id_nodes':True,
                   'historical_availability_verified':False,'working_trading_edge_verified':False,
                   'snapshot_definition':'Strict interior: start_date < December 31 < end_date. Effective record intervals only; not certified public-knowledge snapshots.',
                   'weights':'No revenue percentage assigned to aggregated supply intervals. Raw claims retain reported values and estimated flags.'})
    (output/'manifest.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=DATA/'relationships_full.csv.gz')
    parser.add_argument('--output',type=Path,default=OUT)
    args=parser.parse_args(); build(args.source,args.output)
