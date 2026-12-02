"""Independent SQL reconstruction of raw CCM identity intersections and coverage."""
import csv
import datetime as dt
import gzip
import hashlib
import itertools
import json
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/acquired/wrds_sec_identity_20261126'
OUT = ROOT / 'output/wrds_sec_identity_preflight'


def sha(p):
    with p.open('rb') as stream: return hashlib.file_digest(stream, 'sha256').hexdigest()


def compare(cursor, path):
    count = 0
    with gzip.open(path, 'rt', newline='', encoding='utf-8') as stream:
        reader = csv.reader(stream); next(reader)
        def sql_rows():
            while True:
                batch = cursor.fetchmany(4096)
                if not batch: return
                yield from batch
        for actual, expected in itertools.zip_longest(reader, sql_rows()):
            assert actual is not None and expected is not None
            assert actual == [str(x) if x is not None else '' for x in expected], (actual, expected)
            count += 1
    return count


def main():
    output = OUT / 'independent_audit.json'
    if output.exists(): raise ValueError('Preserve first independent mapping audit')
    manifest_path = OUT / 'manifest.json'; manifest = json.loads(manifest_path.read_text())
    source = DATA / 'ccm_identity.csv.gz'
    assert sha(source) == manifest['source_sha256']
    assert sha(OUT/'historical_cik_intervals.csv.gz') == manifest['intervals_sha256']
    assert sha(OUT/'formation_identity_coverage.csv.gz') == manifest['formation_coverage_sha256']
    with duckdb.connect() as db:
        db.execute("SET memory_limit='1GB'")
        db.execute("CREATE TABLE raw AS SELECT * FROM read_csv(?,header=true,all_varchar=true,strict_mode=true,compression='gzip')",[str(source)])
        assert db.execute('SELECT count(*) FROM raw').fetchone()[0] == manifest['source_rows'] == 1109904
        assert db.execute('SELECT count(*) FROM (SELECT DISTINCT * FROM raw)').fetchone()[0] == manifest['exact_distinct_raw_rows']
        db.execute('''CREATE TABLE typed AS SELECT *,
          CASE WHEN regexp_full_match(LPERMNO,'[0-9]+') AND try_cast(LPERMNO AS BIGINT)>0 THEN cast(try_cast(LPERMNO AS BIGINT) AS VARCHAR) ELSE '' END AS p,
          CASE WHEN regexp_full_match(LPERMCO,'[0-9]+') AND try_cast(LPERMCO AS BIGINT)>0 THEN cast(try_cast(LPERMCO AS BIGINT) AS VARCHAR) ELSE '' END AS pc,
          CASE WHEN regexp_full_match(HCIK,'[0-9]{1,10}') AND try_cast(HCIK AS BIGINT)>0 THEN lpad(HCIK,10,'0') ELSE '' END AS historical_cik,
          CASE WHEN regexp_full_match(cik,'[0-9]{1,10}') AND try_cast(cik AS BIGINT)>0 THEN lpad(cik,10,'0') ELSE '' END AS current_cik,
          CASE WHEN LINKDT IN ('B','.B') THEN DATE '0001-01-01' ELSE try_cast(LINKDT AS DATE) END AS ls,
          CASE WHEN LINKENDDT IN ('E','.E') THEN DATE '9999-12-31' ELSE try_cast(LINKENDDT AS DATE) END AS le,
          CASE WHEN HCHGDT IN ('B','.B') THEN DATE '0001-01-01' ELSE try_cast(HCHGDT AS DATE) END AS hs,
          CASE WHEN HCHGENDDT IN ('E','.E') THEN DATE '9999-12-31' ELSE try_cast(HCHGENDDT AS DATE) END AS he
          FROM raw''')
        db.execute('''CREATE TABLE classified AS SELECT *,CASE
          WHEN p='' THEN 'no_positive_linked_permno'
          WHEN historical_cik='' THEN 'missing_or_invalid_historical_cik'
          WHEN ls IS NULL OR le IS NULL OR hs IS NULL OR he IS NULL THEN 'unknown_or_invalid_date_endpoint'
          WHEN ls>le OR hs>he THEN 'inverted_source_interval'
          WHEN greatest(ls,hs)>least(le,he) THEN 'nonoverlapping_link_and_company_history'
          ELSE 'accepted' END AS reason FROM typed''')
        rejected = dict(db.execute("SELECT reason,count(*) FROM classified WHERE reason<>'accepted' GROUP BY 1").fetchall())
        assert rejected == manifest['quarantine_row_counts']
        db.execute('''CREATE TABLE intervals AS SELECT DISTINCT gvkey,p AS permno,pc AS permco,
          coalesce(LIID,'') AS issue_id,coalesce(LINKTYPE,'') AS link_type,coalesce(LINKPRIM,'') AS primary_flag,
          historical_cik,current_cik,cast(greatest(ls,hs) AS VARCHAR) AS start_date,
          cast(least(le,he) AS VARCHAR) AS end_date,coalesce(HCONM,'') AS historical_name,
          coalesce(HCOSTAT,'') AS historical_status,coalesce(HFYRC,'') AS fiscal_year_end_month
          FROM classified WHERE reason='accepted' ''')
        interval_count = compare(db.execute('SELECT * FROM intervals ORDER BY ALL'), OUT/'historical_cik_intervals.csv.gz')
        assert interval_count == manifest['distinct_usable_intersections_all_link_classes']
        old = ROOT/'output/wrds_customer_first_close_v1/formation.duckdb'
        db.execute("ATTACH '"+str(old).replace("'","''")+"' AS formation (READ_ONLY)")
        db.execute('''CREATE TABLE coverage AS SELECT holding_period,f.permno,f.graph_date,
          CASE WHEN count(DISTINCT historical_cik)=0 THEN 'missing'
               WHEN count(DISTINCT historical_cik)=1 THEN 'one_historical_cik' ELSE 'competing_historical_ciks' END AS status,
          coalesce(string_agg(DISTINCT historical_cik,'|' ORDER BY historical_cik),'') AS historical_ciks,
          coalesce(string_agg(DISTINCT gvkey,'|' ORDER BY gvkey),'') AS gvkeys,
          coalesce(string_agg(DISTINCT link_type,'|' ORDER BY link_type),'') AS link_types,
          coalesce(string_agg(DISTINCT primary_flag,'|' ORDER BY primary_flag),'') AS primary_flags
          FROM formation.formation_targets f LEFT JOIN intervals i ON f.permno=try_cast(i.permno AS BIGINT)
          AND f.graph_date BETWEEN cast(start_date AS DATE) AND cast(end_date AS DATE) GROUP BY 1,2,3''')
        coverage_count = compare(db.execute('SELECT * FROM coverage ORDER BY holding_period,permno'),OUT/'formation_identity_coverage.csv.gz')
        assert coverage_count == manifest['formation_rows'] == 187493
        totals = dict(db.execute('SELECT status,count(*) FROM coverage GROUP BY 1').fetchall())
        assert all(manifest['formation_identity_coverage'][k] == n for k,n in totals.items())
        assert db.execute("SELECT count(*) FROM coverage WHERE contains(gvkeys,'|')").fetchone()[0] == manifest['formation_identity_coverage']['multiple_gvkeys']
        valid = {r[0] for r in db.execute("SELECT DISTINCT historical_ciks FROM coverage WHERE status='one_historical_cik'").fetchall()}
        assert valid == set((OUT/'observed_formation_ciks.txt').read_text().splitlines())
        assert len(valid) == manifest['distinct_ciks_on_unambiguous_formation_rows_all_link_classes']
        assert db.execute("SELECT count(*) FROM typed WHERE historical_cik<>'' AND current_cik<>'' AND historical_cik<>current_cik").fetchone()[0] == manifest['current_cik_differs_from_valid_historical_cik_raw_rows']
        source_types = dict(db.execute('SELECT LINKTYPE,count(*) FROM raw GROUP BY 1').fetchall())
        assert source_types == manifest['raw_link_types']
        report = {'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,
          'manifest_sha256':sha(manifest_path),'audit_implementation_sha256':sha(Path(__file__)),
          'raw_rows_verified':manifest['source_rows'],'normalized_intersections_verified':interval_count,
          'dated_formation_coverage_rows_verified':coverage_count,'unambiguous_formation_ciks_verified':len(valid),
          'formation_coverage':totals,'strategy_payoffs_scored':False,'historical_public_delivery_verified':False,
          'scope':'Independent raw-gzip DuckDB parsing, special-date normalization, historical CIK-only identity, inclusive interval intersections, quarantine precedence and exact full normalized-interval/dated-coverage CSV comparisons. All link classes retained; current CIK never fills a missing historical CIK. No preflight-engine import or payoff evaluation.'}
    output.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


if __name__=='__main__':main()
