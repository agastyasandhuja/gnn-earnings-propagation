"""Independent NumPy checkpoint inference, source joins and score replay.

Does not import the production builder/trainer or deserialize executable objects.
"""
import datetime as dt
import gzip
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
import duckdb
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/network_nonlinear_growth_v1'
PRIOR=ROOT/'output/network_next_report_growth_v1'


def sha(path):
    with path.open('rb') as stream: return hashlib.file_digest(stream,'sha256').hexdigest()


def read(path):
    with gzip.open(path,'rt') as stream: return list(map(json.loads,stream))


def close(a,b,tolerance=2e-11):
    if not np.allclose(a,b,rtol=0,atol=tolerance): raise ValueError('Independent numeric mismatch')


def main():
    manifest=json.loads((OUT/'dataset_manifest.json').read_text())
    for filename,expected in manifest['payload_sha256'].items():
        if sha(OUT/filename)!=expected: raise ValueError('Dataset payload changed')
    rows=read(OUT/'events.jsonl.gz')
    if rows!=[r for r in read(PRIOR/'events.jsonl.gz') if r['status']=='usable']: raise ValueError('Event population changed')
    with np.load(OUT/'graph_inputs.npz',allow_pickle=False) as archive: data={k:archive[k] for k in archive.files}
    if data['event_id'].tolist()!=[r['event_id'] for r in rows]: raise ValueError('Event order changed')
    offsets=data['offsets']; owner=np.repeat(np.arange(len(rows)),np.diff(offsets))
    # Independent source query starts from the event/dated stock rows rather than the production signals-first join.
    with duckdb.connect(str(ROOT/'output/sec_earnings_graph_income_screen_v3/formation.duckdb'),read_only=True) as db:
        db.execute("ATTACH '"+str(ROOT/'output/wrds_customer_momentum_identity_v2/panel.duckdb')+"' AS prices (READ_ONLY)").fetchall()
        db.execute("CREATE TEMP TABLE events AS SELECT * FROM read_json(?,format='newline_delimited',compression='gzip')",[str(OUT/'events.jsonl.gz')]).fetchall()
        source=db.execute('''SELECT e.event_id,l.customer_id,p.permno,p.sector,n.growth,i.industry_growth,p.ret,p.industry_ret
            FROM events e JOIN prices.features own ON own.permno=e.permno AND own.month_end=CAST(e.signal_date AS DATE)
            JOIN links l ON l.supplier_permno=e.permno AND l.graph_period=own.period-1
            JOIN prices.company_security_mapping m ON m.company_id=l.customer_id AND m.period=l.graph_period
            JOIN prices.features p ON p.permno=m.permno AND p.period=own.period AND p.permno<>own.permno
            JOIN earnings n ON n.permno=p.permno AND n.signal_period=p.period AND n.status='usable'
            JOIN industry_earnings i ON i.sector=p.sector AND i.signal_period=p.period
            ORDER BY e.event_id,l.customer_id''').fetchall()
        coverage=dict((event,(known,usable)) for event,known,usable in db.execute('''SELECT e.event_id,s.known_customer_links,s.earnings_usable_customers
            FROM events e JOIN signals s ON s.permno=e.permno AND s.signal_date=CAST(e.signal_date AS DATE)''').fetchall())
    index={r['event_id']:i for i,r in enumerate(rows)}
    grouped=[[] for _ in rows]
    for row in source: grouped[index[row[0]]].append(row)
    stock={(r['permno'],r['signal_date']):r for r in read(ROOT/'output/sec_stock_earnings_income_screen_v1/stock_features.jsonl.gz') if r['status']=='usable'}
    reports={(r['cik'],r['period_end'],r['filed'],tuple(r['accessions'])):r for r in read(ROOT/'output/sec_reported_earnings_v1/reports.jsonl.gz') if r['status']=='usable'}
    evidence=read(OUT/'neighbor_evidence.jsonl.gz')
    def extras(meta,issue):
        report=reports[meta['cik'],meta['report_period_end'],meta['filed'],tuple(meta['accessions'])]
        if not report['available_date']<=issue or meta['available_date']>issue: raise ValueError('Future data')
        return [1. if float(report['current_eps'])>0 else -1.,(dt.date.fromisoformat(issue)-dt.date.fromisoformat(report['filed'])).days/180]
    for j,event in enumerate(rows):
        neighbors=grouped[j]; start,end=offsets[j:j+2]; known,usable=coverage[event['event_id']]
        if end-start!=usable or len(neighbors)!=usable or len({r[1] for r in neighbors})!=usable: raise ValueError('Source customer count')
        if data['focal_sector'][j]!=event['sector']: raise ValueError('Focal sector')
        focal=[event[k] for k in ('own_growth','industry_growth','own_price','customer_price','customer_growth')]
        close(data['focal'][j],focal+extras(stock[event['permno'],event['signal_date']],event['signal_date'])+[math.log1p(usable),usable/known])
        close(event['customer_growth'],math.fsum(r[4]-r[5] for r in neighbors)/usable)
        for k,row in enumerate(neighbors,start):
            _,company,permno,sector,*numeric=row
            if company!=data['customer_id'][k] or permno!=data['customer_permno'][k] or sector!=data['customer_sector'][k]: raise ValueError('Customer identity')
            meta=stock[permno,event['signal_date']]
            close(data['customer'][k],numeric+extras(meta,event['signal_date']))
            expected=dict(event_id=event['event_id'],customer_id=company,permno=permno,signal_date=event['signal_date'],
                          cik=meta['cik'],period_end=meta['report_period_end'],filed=meta['filed'],available_date=meta['available_date'],accessions=meta['accessions'])
            if evidence[k]!=expected: raise ValueError('Customer report evidence')
    result=json.loads((OUT/'results.json').read_text()); phase_audits={}
    for phase,cutoff,end,first,last in [('stability','2012-12-31','2018-12-31',2013,2018),('primary','2018-12-31','2025-12-31',2019,2025)]:
        train=np.array([i for i,r in enumerate(rows) if '2010-01-01'<=r['target_available_date']<=cutoff])
        evaluate=np.array([i for i,r in enumerate(rows) if cutoff<r['target_available_date']<=end and r['signal_date']>=cutoff])
        train_customer=np.isin(owner,train); recipe=json.loads((OUT/(phase+'_normalizer.json')).read_text())
        sectors=sorted(set(data['focal_sector'][train])|set(data['customer_sector'][train_customer]))
        if sectors!=recipe['sectors']: raise ValueError('Training-only sector dictionary')
        normalized={}
        for key,select in [('focal',train),('customer',train_customer)]:
            mean=data[key][select].mean(0); scale=data[key][select].std(0); scale[scale==0]=1
            close(mean,recipe[key]['mean']);close(scale,recipe[key]['scale'])
            normalized[key]=np.column_stack(((data[key]-mean)/scale,*[data[key+'_sector']==s for s in sectors]))
        recorded=read(OUT/(phase+'_predictions.jsonl.gz'))
        if [r['event_id'] for r in recorded]!=[rows[i]['event_id'] for i in evaluate]: raise ValueError('Evaluation alignment')
        predictions={};maximum=0.
        counts=np.diff(offsets).astype(float)
        for seed in (17,29,43):
            for mode in ('mean','graph'):
                key=f'{mode}_{seed}'
                with np.load(OUT/(phase+'_'+key+'_weights.npz'),allow_pickle=False) as archive: weights={k:archive[k] for k in archive.files}
                def layer(x,name): return x@weights[name+'.weight'].T+weights[name+'.bias']
                def encode(x): return np.maximum(layer(np.maximum(layer(x,'encoder.0'),0),'encoder.2'),0)
                if mode=='graph': message=np.add.reduceat(encode(normalized['customer']),offsets[:-1],axis=0)/counts[:,None]
                else: message=encode(np.add.reduceat(normalized['customer'],offsets[:-1],axis=0)/counts[:,None])
                joined=np.column_stack((normalized['focal'][evaluate],message[evaluate]))
                prediction=np.tanh(layer(np.maximum(layer(joined,'head.0'),0),'head.2')).flatten()
                close(prediction,[r[key] for r in recorded]);maximum=max(maximum,float(np.max(np.abs(prediction-[r[key] for r in recorded]))))
                predictions[key]=prediction
                log=result['phases'][phase]['training_logs'][key]
                if len(log['epoch_losses'])!=30 or log['parameters']!=sum(w.size for w in weights.values()): raise ValueError('Training/checkpoint dimensions')
        for mode in ('mean','graph'):
            predictions[mode+'_ensemble']=sum(predictions[f'{mode}_{s}'] for s in (17,29,43))/3
            close(predictions[mode+'_ensemble'],[r[mode+'_ensemble'] for r in recorded])
        prior=read(PRIOR/(phase+'_predictions.jsonl.gz'))
        for key in ('augmented','zero','persistence','industry'):
            predictions[key]=np.array([r[key] for r in prior]);close(predictions[key],[r[key] for r in recorded])
        sample=[rows[i] for i in evaluate];y=np.array([r['target_growth'] for r in sample]); firms=Counter(r['cik'] for r in sample)
        w=np.array([1/(len(firms)*firms[r['cik']]) for r in sample]); metrics={}
        for key,p in predictions.items():
            metrics[key]={'mse':float(sum(w*(y-p)**2)),'mae':float(sum(w*np.abs(y-p)))}
            for field,value in metrics[key].items(): close(value,result['phases'][phase]['metrics'][key][field])
        rng=np.random.Generator(np.random.PCG64(17));nq=(last-first+1)*4
        starts=rng.integers(0,nq-3,size=(5000,(nq+3)//4))
        draws=(starts[:,:,None]+np.arange(4)).reshape(5000,-1)[:,:nq]
        if not np.array_equal(draws,np.load(PRIOR/(phase+'_bootstrap_draws.npy'),allow_pickle=False)): raise ValueError('Bootstrap changed')
        q=np.array([(dt.date.fromisoformat(r['target_available_date']).year-first)*4+(dt.date.fromisoformat(r['target_available_date']).month-1)//3 for r in sample])
        denominator=np.bincount(q,weights=w,minlength=nq)[draws].sum(1); comparisons={}
        for key in ('mean_ensemble','augmented','zero','persistence','industry'):
            delta=(y-predictions[key])**2-(y-predictions['graph_ensemble'])**2
            lower=np.partition(np.bincount(q,weights=w*delta,minlength=nq)[draws].sum(1)/denominator,49)[49]
            values=dict(mse_gain=float(sum(w*delta)),relative_mse_improvement=float(sum(w*delta))/metrics[key]['mse'],lower_one_sided_99=float(lower))
            for field,value in values.items(): close(value,result['phases'][phase]['comparisons'][key][field])
            comparisons[key]=values
        stable=all(metrics['graph_ensemble'][k]<metrics['mean_ensemble'][k] for k in ('mse','mae'))
        breadth=len(sample)>=5000 and len(firms)>=200 and len(set(q))>=20
        primary=breadth and all(comparisons[k]['relative_mse_improvement']>=.01 and metrics['graph_ensemble']['mae']<metrics[k]['mae'] for k in ('mean_ensemble','augmented')) and all(c['mse_gain']>0 and c['lower_one_sided_99']>0 for c in comparisons.values())
        if stable!=result['phases'][phase]['stability_pass'] or primary!=result['phases'][phase]['primary_style_pass']: raise ValueError('Decision mismatch')
        phase_audits[phase]=dict(verified_reports=len(sample),maximum_numpy_checkpoint_prediction_difference=maximum,stability_pass=stable,primary_style_pass=primary)
    candidate=phase_audits['primary']['primary_style_pass'] and phase_audits['stability']['stability_pass']
    if result['candidate_pass']!=candidate: raise ValueError('Combined decision')
    paths=[Path(__file__),OUT/'dataset_manifest.json',OUT/'results.json',OUT/'training_inputs_freeze.json']
    paths+=sorted(OUT.glob('*_weights.npz'))+sorted(OUT.glob('*_normalizer.json'))+sorted(OUT.glob('*_predictions.jsonl.gz'))
    audit=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),passed=True,events_verified=len(rows),
        dated_customer_observations_verified=len(source),phases=phase_audits,candidate_pass_confirmed=candidate,
        hashes={str(p.relative_to(ROOT)):sha(p) for p in paths},
        scope='Independent source joins, report identity/availability and all numeric inputs; training-only normalization; NumPy inference of all twelve saved checkpoints; every prediction, issuer metric and bootstrap comparison. Not an independent re-training or semantic certification of every SEC filing.')
    (OUT/'independent_audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit,indent=2))


if __name__=='__main__':main()
