"""Independent Python reconstruction of fixed earnings graph signals/targets."""
import argparse
import bisect
import datetime as dt
import gzip
import itertools
import json
import math
import hashlib
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

ROOT=Path(__file__).resolve().parents[1]
FORM=ROOT / 'output/sec_earnings_graph_v1'
FEATURES=ROOT / 'output/sec_stock_earnings_features_v1'
OLD=ROOT / 'output/wrds_customer_momentum_identity_v2'
GRAPH=ROOT / 'output/wrds_full_company_graph'
FROZEN=ROOT / 'data/acquired/sec_graph_earnings_20261126'
RANKS=(('customer_earnings_signal','customer_rank','customer_weight'),
       ('own_earnings_signal','own_earnings_rank','own_earnings_weight'),
       ('own_price_signal','own_price_rank','own_price_weight'),
       ('customer_price_signal','customer_price_rank','customer_price_weight'))


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verify_audit(path):
    audit=json.loads(path.read_text())
    if audit.get('passed') is not True:raise ValueError('Required independent audit not passed')
    for name,value in audit.get('hashes',{}).items():
        if digest(ROOT / name)!=value:raise ValueError('Audited dependency changed: '+name)
    return audit


def active_pairs(dates,intervals):
    """Sweep strict-interior snapshots, counting overlapping pair intervals."""
    if dates!=sorted(set(dates)):raise ValueError('Graph snapshots must be sorted unique')
    events=defaultdict(Counter)
    for supplier,customer,start,end in intervals:
        lo,hi=bisect.bisect_right(dates,start),bisect.bisect_left(dates,end)
        if lo<hi:
            events[lo][supplier,customer]+=1;events[hi][supplier,customer]-=1
    active=Counter()
    for index,date in enumerate(dates):
        for pair,change in events[index].items():
            active[pair]+=change
            if active[pair]<0:raise ValueError('Invalid graph interval event balance')
            if active[pair]==0:del active[pair]
        yield date,set(active)


def signals_for_month(h,graph_date,signal_date,pairs,mapping,prices,earnings):
    industry=defaultdict(list)
    for permno,record in earnings.items():
        if record['status']=='usable':industry[record['sector']].append(record['growth'])
    means={sector:math.fsum(values)/len(values) for sector,values in industry.items()}
    customers=defaultdict(set)
    for supplier,customer in pairs:customers[supplier].add(customer)
    signals={}
    for supplier,supplier_permno in mapping.items():
        own=earnings.get(supplier_permno);price=prices.get(supplier_permno)
        if not own or own['status']!='usable' or not price or supplier not in customers:continue
        eps=[];momentum=[];mapped=0
        for customer in sorted(customers[supplier]):
            stock=mapping.get(customer)
            if stock is not None:mapped+=1
            if stock is None or stock==supplier_permno or stock not in prices:continue
            current=prices[stock];momentum.append(current['ret']-current['industry_ret'])
            feature=earnings.get(stock)
            if feature and feature['status']=='usable':eps.append(feature['growth']-means[current['sector']])
        if not eps:continue
        if supplier_permno in signals:raise ValueError('Multiple company identities share a supplier stock')
        signals[supplier_permno]=dict(holding_period=h,graph_date=graph_date,signal_date=signal_date,
            supplier_id=supplier,permno=supplier_permno,sector=price['sector'],own_earnings_signal=own['growth'],
            own_price_signal=price['ret'],customer_earnings_signal=math.fsum(eps)/len(eps),
            customer_price_signal=math.fsum(momentum)/len(momentum),known_customer_links=len(customers[supplier]),
            mapped_customers=mapped,price_usable_customers=len(momentum),earnings_usable_customers=len(eps))
    return signals


def targets_for_month(signals):
    """Rank independently using the verified stored floating-point scores."""
    industries=defaultdict(list)
    for record in signals.values():industries[record['sector']].append(record)
    industries={sector:rows for sector,rows in industries.items() if len(rows)>=10}
    total=sum(map(len,industries.values()));targets={}
    for sector,rows in industries.items():
        n=len(rows);selected=n//5
        for record in rows:
            targets[record['permno']]=dict(record,industry_n=n,cohort_n=total,equal_weight=1/total)
        for signal,rank,weight in RANKS:
            for position,record in enumerate(sorted(rows,key=lambda r:(-r[signal],r['permno'])),1):
                targets[record['permno']][rank]=position
                targets[record['permno']][weight]=(n/total/selected) if position<=selected else 0.
    return targets


def compare_fields(expected,actual,fields):
    maximum=0.
    for field in fields:
        a,b=expected[field],actual[field]
        if isinstance(a,float):
            if not isinstance(b,(int,float)) or isinstance(b,bool) or not math.isfinite(a) or not math.isfinite(b):
                raise ValueError('Nonfinite independent formation comparison')
            error=abs(a-b);maximum=max(maximum,error)
            if error>5e-14:raise ValueError('Independent formation value differs: '+field)
        elif a!=b:raise ValueError('Independent formation evidence differs: '+field)
    return maximum


def dictionaries(cursor):
    names=[item[0] for item in cursor.description]
    return [dict(zip(names,row)) for row in cursor.fetchall()]


def stream(cursor):
    while True:
        rows=cursor.fetchmany(8192)
        if not rows:return
        yield from rows


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args();ready=(FORM / 'formation_freeze.json').exists()
    if args.dry_run:
        print(json.dumps({'formation_artifact_exists':ready,'historical_formation_audit_run':False,'payoffs_scored':False}));return
    if not ready:raise ValueError('Frozen earnings graph formation required')
    output=FORM / 'independent_formation_audit.json'
    if output.exists():raise ValueError('Preserve independent earnings graph formation audit')
    frozen=json.loads((FROZEN / 'graph_auditor_implementation_pre_audit_freeze.json').read_text())
    for name,value in frozen['hashes'].items():
        if digest(ROOT / name)!=value:raise ValueError('Independent graph auditor implementation/input changed')
    verify_audit(FEATURES / 'independent_stock_feature_audit.json')
    graph_audit=verify_audit(GRAPH / 'independent_audit.json')
    if digest(GRAPH / 'company_graph.duckdb')!=graph_audit['database_sha256']:
        raise ValueError('Independently audited full graph changed')
    old_audit=verify_audit(OLD / 'formation_independent_audit.json')
    old=json.loads((OLD / 'formation_freeze.json').read_text())
    if digest(OLD / 'formation_freeze.json')!=old_audit['formation_freeze_sha256'] or digest(OLD / 'panel.duckdb')!=old['database_sha256']:
        raise ValueError('Audited historical stock/company source changed')
    form=json.loads((FORM / 'formation_freeze.json').read_text())
    if digest(FORM / 'formation.duckdb')!=form['database_sha256'] or digest(FORM / 'formation_targets.parquet')!=form['targets_sha256']:
        raise ValueError('New graph formation artifact changed')
    features=json.loads((FEATURES / 'manifest.json').read_text())
    if digest(FEATURES / 'stock_features.jsonl.gz')!=features['features_sha256']:
        raise ValueError('Audited earnings features changed')
    earnings=defaultdict(dict)
    with gzip.open(FEATURES / 'stock_features.jsonl.gz','rt',encoding='utf-8') as source:
        for line in source:
            record=json.loads(line);h=record['holding_period'];p=record['permno']
            if p in earnings[h]:raise ValueError('Duplicate audited earnings stock key')
            earnings[h][p]=record
    mappings=defaultdict(dict);prices=defaultdict(dict)
    with duckdb.connect(str(OLD / 'panel.duckdb'),read_only=True) as db:
        for period,company,permno in db.execute('''SELECT period,company_id,permno FROM company_security_mapping
                WHERE period BETWEEN 24118 AND 24309''').fetchall():
            if company in mappings[period]:raise ValueError('Ambiguous audited company/security mapping')
            mappings[period][company]=permno
        for record in dictionaries(db.execute('''SELECT period,permno,ret,industry_ret,sector,month_end
                FROM features WHERE period BETWEEN 24119 AND 24310''')):
            prices[record['period']][record['permno']]=record
    with duckdb.connect(str(FORM / 'formation.duckdb'),read_only=True) as db:
        signals=defaultdict(dict);targets=defaultdict(dict)
        for table,destination in (('signals',signals),('formation_targets',targets)):
            for row in dictionaries(db.execute('SELECT * FROM '+table)):
                h=row['holding_period'];p=row['permno']
                if p in destination[h]:raise ValueError('Duplicate formation stock key')
                destination[h][p]=row
        calendar={h:(first,last,n) for h,first,last,n in db.execute('SELECT * FROM calendar').fetchall()}
    graph_dates=[dt.date(h//12,(h%12)+1,1)-dt.timedelta(days=1) for h in range(24119,24311)]
    suppliers=sorted({company for mapping in mappings.values() for company in mapping})
    with duckdb.connect(str(GRAPH / 'company_graph.duckdb'),read_only=True) as db:
        intervals=db.execute('''SELECT supplier_id,customer_id,start_date,end_date FROM supply_intervals
            WHERE supplier_id IN (SELECT unnest(?)) AND start_date<? AND end_date>?''',
            [suppliers,graph_dates[-1],graph_dates[0]]).fetchall()
    links_verified=signals_verified=targets_verified=0;maximum=0.;coverage=[]
    with duckdb.connect(str(FORM / 'formation.duckdb'),read_only=True) as link_db:
        groups=itertools.groupby(stream(link_db.execute('''SELECT graph_period,graph_date,supplier_id,supplier_permno,customer_id
            FROM links ORDER BY graph_period,supplier_id,customer_id''')),key=lambda row:row[0])
        current=next(groups,None)
        for index,(graph_date,pairs) in enumerate(active_pairs(graph_dates,intervals)):
            h=24120+index;g=h-2;s=h-1;mapping=mappings[g]
            expected_links={(g,graph_date,supplier,mapping[supplier],customer) for supplier,customer in pairs if supplier in mapping}
            if current is not None and current[0]<g:raise ValueError('Unexpected earlier graph link snapshot')
            actual_links=set(current[1]) if current is not None and current[0]==g else set()
            if current is not None and current[0]==g:current=next(groups,None)
            if actual_links!=expected_links:raise ValueError('Independent full dated graph links differ')
            links_verified+=len(expected_links)
            signal_date=dt.date(s//12,(s%12)+1,calendar_month_days(s))
            expected_signals=signals_for_month(h,graph_date,signal_date,pairs,mapping,prices[s],earnings[h])
            if set(expected_signals)!=set(signals[h]):raise ValueError('Independent earnings graph supplier cohort differs')
            for p,row in expected_signals.items():maximum=max(maximum,compare_fields(row,signals[h][p],row.keys()))
            signals_verified+=len(expected_signals)
            # Independently verified numerical signals, then independent exact
            # ranks on the actual stored double scores (no rounding/tie change).
            expected_targets=targets_for_month(signals[h])
            if set(expected_targets)!=set(targets[h]):raise ValueError('Independent industry-qualified cohort differs')
            for p,row in expected_targets.items():
                maximum=max(maximum,compare_fields(row,targets[h][p],row.keys()))
                record=targets[h][p]
                if record['planned_trade_date']!=calendar[h][0] or record['holding_month']!=dt.date(h//12,h%12+1,calendar_month_days(h)):
                    raise ValueError('Independent target holding/entry date differs')
            targets_verified+=len(expected_targets)
            selected=[r for r in expected_targets.values() if r['customer_weight']>0]
            coverage.append(dict(holding_period=h,cohort=len(expected_targets),selected=len(selected),
                                 max_weight=max((r['customer_weight'] for r in selected),default=None)))
        if current is not None:raise ValueError('Unexpected graph links after fixed period')
    if len(form['coverage'])!=len(coverage):raise ValueError('Independent scheduled coverage months differ')
    for expected,actual in zip(coverage,form['coverage']):
        compare_fields(expected,actual,expected.keys())
    if (links_verified!=form['counts']['links'] or signals_verified!=form['counts']['signals']
            or targets_verified!=form['counts']['formation_targets']):raise ValueError('Independent full formation totals differ')
    coverage_pass=all(r['cohort']>=200 and r['selected']>=40 and r['max_weight'] is not None and r['max_weight']<=.05
                      for r in coverage if r['holding_period']>=24228)
    if coverage_pass!=form['primary_coverage_pass']:raise ValueError('Independent primary coverage gate differs')
    inputs=[Path(__file__),FORM / 'formation_freeze.json',FEATURES / 'independent_stock_feature_audit.json',
            GRAPH / 'independent_audit.json',OLD / 'formation_independent_audit.json',FROZEN / 'graph_auditor_implementation_pre_audit_freeze.json']
    result={'at_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'passed':True,'months_verified':192,
            'dated_graph_links_verified':links_verified,'supplier_signals_verified':signals_verified,
            'all_five_equity_targets_verified':targets_verified,'maximum_signal_or_weight_difference':maximum,
            'primary_coverage_pass':coverage_pass,'hashes':{str(p.relative_to(ROOT)):digest(p) for p in inputs},
            'payoffs_scored':False,'scope':'Independent strict-interior graph event sweep, audited historical highest-cap stock mapping, all-stock industry EPS means, supplier/customer aggregation, common cohort, stored-double ranks/ties, every equity weight and all 192 coverage months. No production formation/feature helper import; returns/cash accounts require separate reconstruction.'}
    output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


def calendar_month_days(period):
    import calendar
    return calendar.monthrange(period//12,period%12+1)[1]


if __name__=='__main__':main()
