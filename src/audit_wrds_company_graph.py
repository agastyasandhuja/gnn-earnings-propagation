"""Independent stdlib CSV/SQLite reconstruction of every temporal supply edge."""
import bisect
import csv
import datetime as dt
import gzip
import hashlib
import itertools
import json
import sqlite3
import tempfile
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/wrds_full_company_graph'


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def run():
    import duckdb
    manifest_path=OUT/'manifest.json';m=json.loads(manifest_path.read_text())
    raw=ROOT/m['raw_source'];database=OUT/'company_graph.duckdb'
    assert sha(raw)==m['source_sha256'] and sha(database)==m['database_sha256']
    assert sha(ROOT/'src/build_wrds_company_graph.py')==m['code_sha256']
    calendar=[f'{y}-12-31' for y in range(2003,2026)]
    rows=zero=0;nodes=set();types=Counter();raw_rejections=Counter()
    with tempfile.TemporaryDirectory(prefix='wrds_graph_independent_') as temp:
        sql=sqlite3.connect(str(Path(temp)/'audit.sqlite'))
        sql.execute('PRAGMA journal_mode=OFF');sql.execute('PRAGMA synchronous=OFF')
        sql.execute('PRAGMA cache_size=-65536')
        sql.execute('''CREATE TABLE versions(id TEXT,rel TEXT,source TEXT,target TEXT,
           start TEXT,end TEXT,rejected TEXT,
           PRIMARY KEY(id,rel,source,target,start,end)) WITHOUT ROWID''')
        sql.execute('''CREATE TABLE supplies(supplier TEXT,customer TEXT,start TEXT,end TEXT,
           PRIMARY KEY(supplier,customer,start,end)) WITHOUT ROWID''')
        batch=[];supplies=[]
        with gzip.open(raw,'rt',newline='',encoding='utf-8-sig') as stream:
            reader=csv.DictReader(stream)
            assert len(reader.fieldnames)==len(set(reader.fieldnames))==33
            for r in reader:
                assert len(r)==33 and None not in r and all(v is not None for v in r.values())
                rows+=1;types[r['rel_type']]+=1;zero+=r['start_']==r['end_']
                source,target=r['source_company_id'],r['target_company_id']
                if source:nodes.add(source)
                if target:nodes.add(target)
                reason=''
                if not r['id'] or not source or not target:reason='missing_stable_identity'
                elif source==target:reason='self_relationship'
                else:
                    try:
                        start,end=dt.date.fromisoformat(r['start_']),dt.date.fromisoformat(r['end_'])
                    except ValueError:reason='missing_or_invalid_date'
                    else:
                        if start>end:reason='reversed_interval'
                        elif start.year>=4000:reason='future_start_sentinel'
                if reason:raw_rejections[reason]+=1
                batch.append((r['id'],r['rel_type'],source,target,r['start_'],r['end_'],reason))
                if not reason and r['rel_type'] in ('CUSTOMER','SUPPLIER'):
                    supplier,customer=(source,target) if r['rel_type']=='CUSTOMER' else (target,source)
                    supplies.append((supplier,customer,r['start_'],r['end_']))
                if len(batch)==20000:
                    sql.executemany('INSERT OR IGNORE INTO versions VALUES(?,?,?,?,?,?,?)',batch)
                    sql.executemany('INSERT OR IGNORE INTO supplies VALUES(?,?,?,?)',supplies)
                    batch.clear();supplies.clear()
                if rows%1000000==0:print(json.dumps({'phase':'independent_csv_sqlite','rows':rows}),flush=True)
        sql.executemany('INSERT OR IGNORE INTO versions VALUES(?,?,?,?,?,?,?)',batch)
        sql.executemany('INSERT OR IGNORE INTO supplies VALUES(?,?,?,?)',supplies);sql.commit()
        counts=m['counts']
        assert rows==counts['raw_relationships']==6652216
        assert zero==counts['raw_zero_day_versions']
        assert dict(types)==m['relationship_types']
        assert sql.execute('SELECT count(*) FROM versions').fetchone()[0]==counts['claim_versions']
        assert sql.execute('SELECT count(DISTINCT id) FROM versions').fetchone()[0]==counts['distinct_relationship_ids']
        rejects=dict(sql.execute("SELECT rejected,count(*) FROM versions WHERE rejected<>'' GROUP BY rejected"))
        assert rejects==m['rejection_reasons']
        assert sum(rejects.values())==counts['rejected_claim_versions']
        assert counts['claim_versions']-sum(rejects.values())==counts['typed_relationships']
        assert sql.execute('SELECT count(*) FROM supplies').fetchone()[0]==counts['supply_intervals']
        assert sql.execute('SELECT count(*) FROM supplies WHERE start=end').fetchone()[0]==counts['supply_zero_day_intervals']
        years=[0]*len(calendar);previous=None;mask=0;pair_count=0;edge_count=0
        def add_years(bits):
            for i in range(len(calendar)):years[i]+=bool(bits&(1<<i))
        with duckdb.connect(str(database),read_only=True) as db:
            assert nodes=={r[0] for r in db.execute('SELECT company_id FROM nodes').fetchall()}
            assert len(nodes)==counts['nodes']
            expected=db.execute('''SELECT supplier_id,customer_id,start_date::VARCHAR,end_date::VARCHAR
                                  FROM supply_intervals ORDER BY ALL''')
            independent=sql.execute('SELECT * FROM supplies ORDER BY supplier,customer,start,end')
            while True:
                a=independent.fetchmany(10000);b=expected.fetchmany(10000)
                assert a==b,'A normalized edge, orientation or date differs from original-CSV reconstruction'
                if not a:break
                for supplier,customer,start,end in a:
                    pair=(supplier,customer)
                    if pair!=previous:
                        if previous is not None:add_years(mask)
                        pair_count+=1;previous=pair;mask=0
                    lo=bisect.bisect_right(calendar,start);hi=bisect.bisect_left(calendar,end)
                    if hi>lo:mask|=((1<<(hi-lo))-1)<<lo
                    edge_count+=1
            if previous is not None:add_years(mask)
        assert edge_count==counts['supply_intervals']
        assert pair_count==counts['distinct_supply_pairs_all_history']
        assert dict(zip(map(str,range(2003,2026)),years))==m['year_end_strict_interior_supply_pairs']
        sql.close()
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,
            'raw_csv_rows_verified':rows,'stable_company_nodes_verified':len(nodes),
            'every_supply_interval_reconstructed':edge_count,'distinct_supply_pairs_verified':pair_count,
            'all_23_interior_snapshot_counts_verified':True,'rejections':rejects,
            'manifest_sha256':sha(manifest_path),'database_sha256':sha(database),
            'scope':'Original gzip/CSV parsed with stdlib, independent SQLite deduplication and exact sorted edge comparison; no builder import.',
            'historical_public_availability_verified':False,'working_trading_edge_verified':False}
    (OUT/'independent_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':run()
