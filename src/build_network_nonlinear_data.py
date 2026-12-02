"""Build dated one-hop inputs for the fixed matched aggregation experiment."""
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / 'data/acquired/network_nonlinear_growth_20261126'
EVENTS = ROOT / 'output/network_next_report_growth_v1'
GRAPH = ROOT / 'output/sec_earnings_graph_income_screen_v3'
STOCK = ROOT / 'output/sec_stock_earnings_income_screen_v1'
REPORTS = ROOT / 'output/sec_reported_earnings_v1'
OLD = ROOT / 'output/wrds_customer_momentum_identity_v2'
OUT = ROOT / 'output/network_nonlinear_growth_v1'
FOCAL_FIELDS = ('own_growth', 'industry_growth', 'own_price', 'customer_price', 'customer_growth',
                'eps_sign', 'filing_age_over_180', 'log1p_customer_count', 'usable_known_fraction')
CUSTOMER_FIELDS = ('growth', 'industry_growth', 'return', 'industry_return', 'eps_sign', 'filing_age_over_180')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_hashes(path):
    doc = json.loads(path.read_text())
    for name, expected in doc['hashes'].items():
        if sha(ROOT / name) != expected:
            raise ValueError('Changed fixed dependency: ' + name)
    return doc


def earnings_extras(meta, eps, issue):
    key = meta['cik'], meta['report_period_end'], meta['filed'], tuple(meta['accessions'])
    current = eps[key]
    if not math.isfinite(current) or current == 0:
        raise ValueError('Unsupported EPS sign')
    age = (dt.date.fromisoformat(issue) - dt.date.fromisoformat(meta['filed'])).days
    if age < 0 or meta['available_date'] > issue:
        raise ValueError('Future input report')
    return 1. if current > 0 else -1., age / 180


def main():
    verify_hashes(CONTROL / 'implementation_pre_training_freeze.json')
    audited = verify_hashes(EVENTS / 'independent_forecast_audit.json')
    if audited.get('passed') is not True:
        raise ValueError('Audited forecast events required')
    verify_hashes(GRAPH / 'independent_formation_audit.json')
    verify_hashes(STOCK / 'independent_stock_feature_audit.json')
    for directory, name, key in [(GRAPH, 'formation.duckdb', 'database_sha256'),
                                 (STOCK, 'stock_features.jsonl.gz', 'features_sha256'),
                                 (REPORTS, 'reports.jsonl.gz', 'reports_sha256')]:
        manifest_name = 'formation_freeze.json' if directory == GRAPH else 'manifest.json'
        if sha(directory / name) != json.loads((directory / manifest_name).read_text())[key]:
            raise ValueError('Changed source payload')
    with gzip.open(EVENTS / 'events.jsonl.gz', 'rt') as stream:
        events = [r for r in map(json.loads, stream) if r['status'] == 'usable']
    if len(events) != audited['verified_forward_quarter_labels']:
        raise ValueError('Event coverage changed')
    indexes = {r['event_id']: i for i, r in enumerate(events)}
    if len(indexes) != len(events):
        raise ValueError('Duplicate event')
    meta = {}
    with gzip.open(STOCK / 'stock_features.jsonl.gz', 'rt') as stream:
        for line in stream:
            row = json.loads(line)
            if row['status'] == 'usable':
                meta[row['permno'], row['signal_date']] = row
    eps = {}
    with gzip.open(REPORTS / 'reports.jsonl.gz', 'rt') as stream:
        for line in stream:
            row = json.loads(line)
            if row['status'] == 'usable':
                eps[row['cik'], row['period_end'], row['filed'], tuple(row['accessions'])] = float(row['current_eps'])
    focal = np.empty((len(events), len(FOCAL_FIELDS)), dtype=np.float64)
    neighbors = defaultdict(list)
    expected_counts = {}
    with duckdb.connect(str(GRAPH / 'formation.duckdb'), read_only=True) as db:
        db.execute("SET memory_limit='1GB'").fetchall()
        db.execute("ATTACH '" + str(OLD / 'panel.duckdb').replace("'", "''") + "' AS old (READ_ONLY)").fetchall()
        db.execute('''CREATE TEMP TABLE forecast_events AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip',
            columns={event_id:'VARCHAR',status:'VARCHAR',signal_date:'DATE',permno:'BIGINT'}) WHERE status='usable' ''',
            [str(EVENTS / 'events.jsonl.gz')]).fetchall()
        rows = db.execute('''SELECT e.event_id,s.known_customer_links,s.earnings_usable_customers FROM forecast_events e
            JOIN signals s ON s.permno=e.permno AND s.signal_date=e.signal_date''').fetchall()
        if len(rows) != len(events):
            raise ValueError('Missing event graph snapshot')
        for identity, known, usable in rows:
            i = indexes[identity]; event = events[i]
            sign, age = earnings_extras(meta[event['permno'], event['signal_date']], eps, event['signal_date'])
            if not 0 < usable <= known:
                raise ValueError('Invalid customer coverage')
            focal[i] = [event[k] for k in FOCAL_FIELDS[:5]] + [sign, age, math.log1p(usable), usable/known]
            expected_counts[i] = usable
        cursor = db.execute('''SELECT e.event_id,l.customer_id,c.permno,c.sector,ce.growth,i.industry_growth,c.ret,c.industry_ret
            FROM forecast_events e JOIN signals s ON s.permno=e.permno AND s.signal_date=e.signal_date
            JOIN links l ON l.graph_period=s.holding_period-2 AND l.supplier_id=s.supplier_id AND l.supplier_permno=s.permno
            JOIN old.company_security_mapping cm ON cm.period=l.graph_period AND cm.company_id=l.customer_id
            JOIN old.features c ON c.period=l.graph_period+1 AND c.permno=cm.permno AND c.permno<>s.permno
            JOIN earnings ce ON ce.signal_period=c.period AND ce.permno=c.permno AND ce.status='usable'
            JOIN industry_earnings i ON i.signal_period=c.period AND i.sector=c.sector
            ORDER BY e.event_id,l.customer_id''')
        for identity, customer, permno, sector, growth, industry, price, industry_price in cursor.fetchall():
            index = indexes[identity]; issue = events[index]['signal_date']
            evidence = meta[permno, issue]
            if evidence['sector'] != sector or abs(evidence['growth'] - growth) > 1e-12:
                raise ValueError('Neighbor earnings identity/industry mismatch')
            sign, age = earnings_extras(evidence, eps, issue)
            neighbors[index].append((customer, permno, sector, [growth, industry, price, industry_price, sign, age], evidence))
    customer_values, customer_sectors, customer_ids, customer_permnos = [], [], [], []
    offsets = [0]
    max_mean_difference = 0.
    OUT.mkdir(exist_ok=False)
    with gzip.open(OUT / 'neighbor_evidence.jsonl.gz', 'wt') as stream:
        for i, event in enumerate(events):
            rows = sorted(neighbors[i], key=lambda r: r[0])
            if len(rows) != expected_counts[i] or len({r[0] for r in rows}) != len(rows):
                raise ValueError('Neighbor company count/deduplication mismatch')
            residual_mean = math.fsum(r[3][0]-r[3][1] for r in rows)/len(rows)
            difference = abs(residual_mean-event['customer_growth'])
            max_mean_difference = max(max_mean_difference, difference)
            if difference > 1e-12:
                raise ValueError('Neighbor earnings mean differs from audited graph')
            for customer, permno, sector, values, evidence in rows:
                customer_ids.append(customer); customer_permnos.append(permno)
                customer_sectors.append(sector); customer_values.append(values)
                stream.write(json.dumps(dict(event_id=event['event_id'],customer_id=customer,permno=permno,
                    signal_date=event['signal_date'],cik=evidence['cik'],period_end=evidence['report_period_end'],
                    filed=evidence['filed'],available_date=evidence['available_date'],accessions=evidence['accessions']),sort_keys=True)+'\n')
            offsets.append(len(customer_values))
    customer_values = np.asarray(customer_values, dtype=np.float64)
    if not np.isfinite(focal).all() or not np.isfinite(customer_values).all():
        raise ValueError('Nonfinite neural inputs')
    np.savez_compressed(OUT / 'graph_inputs.npz', focal=focal, focal_sector=np.array([r['sector'] for r in events], dtype=np.int16),
        customer=customer_values,customer_sector=np.array(customer_sectors,dtype=np.int16),offsets=np.array(offsets,dtype=np.int64),
        customer_id=np.array(customer_ids,dtype=str),customer_permno=np.array(customer_permnos,dtype=np.int64),
        event_id=np.array([r['event_id'] for r in events],dtype=str))
    with gzip.open(OUT / 'events.jsonl.gz', 'wt') as stream:
        for row in events:
            stream.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n')
    files = [Path(__file__), CONTROL / 'implementation_pre_training_freeze.json', EVENTS / 'independent_forecast_audit.json',
             GRAPH / 'formation_freeze.json', STOCK / 'manifest.json', REPORTS / 'manifest.json']
    result = dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),events=len(events),
        customer_company_observations=len(customer_values),focal_fields=list(FOCAL_FIELDS),customer_fields=list(CUSTOMER_FIELDS),
        maximum_audited_mean_difference=max_mean_difference,all_customer_counts_match=True,neural_models_trained=False,
        payload_sha256={name:sha(OUT/name) for name in ('graph_inputs.npz','events.jsonl.gz','neighbor_evidence.jsonl.gz')},
        hashes={str(p.relative_to(ROOT)):sha(p) for p in files},
        scope='Same audited forecast events and earnings-usable dated customer company links. Price inputs are this EPS-usable subset; focal customer-price signal retains its original broader price-usable set. No future labels in inputs or learned issuer IDs.')
    (OUT / 'dataset_manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
