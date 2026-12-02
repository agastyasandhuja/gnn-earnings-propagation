"""Fixed, paired one-hop aggregation experiment. Numeric checkpoints only."""
import datetime as dt
import gzip
import json
from pathlib import Path
import numpy as np
import torch
from build_network_nonlinear_data import OUT, CONTROL, EVENTS, ROOT, sha, verify_hashes
from network_next_report_forecast import issuer_weights, phase_split, quarter


class Network(torch.nn.Module):
    def __init__(self, focal_dim, customer_dim):
        super().__init__()
        self.encoder = torch.nn.Sequential(torch.nn.Linear(customer_dim, 16), torch.nn.ReLU(),
                                           torch.nn.Linear(16, 16), torch.nn.ReLU())
        self.head = torch.nn.Sequential(torch.nn.Linear(focal_dim + 16, 16), torch.nn.ReLU(),
                                        torch.nn.Linear(16, 1), torch.nn.Tanh())

    def forward(self, focal, customer, owner, counts, graph):
        if graph:
            encoded = self.encoder(customer)
            message = encoded.new_zeros((len(focal), 16)).index_add(0, owner, encoded) / counts[:, None]
        else:
            mean = customer.new_zeros((len(focal), customer.shape[1])).index_add(0, owner, customer) / counts[:, None]
            message = self.encoder(mean)
        return self.head(torch.cat((focal, message), dim=1)).flatten()


def normalize(data, training):
    mask = np.zeros(len(data['customer']), dtype=bool)
    for index in training:
        mask[data['offsets'][index]:data['offsets'][index+1]] = True
    sectors = sorted(set(data['focal_sector'][training].tolist()) | set(data['customer_sector'][mask].tolist()))
    result, recipe = {}, dict(sectors=sectors)
    for key, select in [('focal', training), ('customer', mask)]:
        values = data[key]
        mean, scale = values[select].mean(0), values[select].std(0)
        scale[scale == 0] = 1.
        indicators = np.column_stack([data[key+'_sector'] == s for s in sectors]).astype(float)
        result[key] = torch.from_numpy(np.column_stack(((values-mean)/scale, indicators)))
        recipe[key] = dict(mean=mean.tolist(), scale=scale.tolist())
    return result, recipe


def batch(inputs, offsets, indices):
    counts = offsets[indices+1]-offsets[indices]
    if np.any(counts <= 0):
        raise ValueError('Empty customer set')
    flat = np.concatenate([np.arange(offsets[i], offsets[i+1]) for i in indices])
    return (inputs['focal'][indices], inputs['customer'][flat],
            torch.from_numpy(np.repeat(np.arange(len(indices)), counts)), torch.from_numpy(counts).double())


def infer(model, inputs, offsets, indices, graph):
    with torch.no_grad():
        return np.concatenate([model(*batch(inputs, offsets, indices[start:start+256]), graph).numpy()
                               for start in range(0, len(indices), 256)])


def score(rows, predictions, phase, years):
    y = np.array([r['target_growth'] for r in rows]); w = issuer_weights(rows)
    metrics = {k: dict(mse=float(w @ (y-p)**2), mae=float(w @ np.abs(y-p))) for k,p in predictions.items()}
    matrix = np.load(EVENTS / (phase+'_bootstrap_draws.npy'), allow_pickle=False)
    q = np.array([quarter(r['target_available_date'])-years[0]*4 for r in rows])
    if matrix.shape != (5000, (years[1]-years[0]+1)*4):
        raise ValueError('Changed bootstrap calendar')
    denominator = np.bincount(q, weights=w, minlength=matrix.shape[1])[matrix].sum(1)
    comparisons = {}
    for mode in ('mean_ensemble', 'augmented', 'zero', 'persistence', 'industry'):
        delta = (y-predictions[mode])**2-(y-predictions['graph_ensemble'])**2
        qdelta = np.bincount(q, weights=w*delta, minlength=matrix.shape[1])
        comparisons[mode] = dict(mse_gain=float(w@delta), relative_mse_improvement=float(w@delta)/metrics[mode]['mse'],
                                 lower_one_sided_99=float(np.sort(qdelta[matrix].sum(1)/denominator)[49]))
    breadth = len(rows)>=5000 and len({r['cik'] for r in rows})>=200 and len(set(q))>=20
    primary_pass = breadth and all(comparisons[k]['relative_mse_improvement']>=.01 and
            metrics['graph_ensemble']['mae']<metrics[k]['mae'] for k in ('mean_ensemble','augmented')) and all(
            v['mse_gain']>0 and v['lower_one_sided_99']>0 for v in comparisons.values())
    stability_pass = all(metrics['graph_ensemble'][k]<metrics['mean_ensemble'][k] for k in ('mse','mae'))
    return dict(reports=len(rows), issuers=len({r['cik'] for r in rows}), quarters=len(set(q)), metrics=metrics,
                comparisons=comparisons,breadth_pass=breadth,primary_style_pass=bool(primary_pass),
                stability_pass=bool(stability_pass),bootstrap_sha256=sha(EVENTS/(phase+'_bootstrap_draws.npy')))


def main():
    verify_hashes(CONTROL/'implementation_pre_training_freeze.json')
    manifest=verify_hashes(OUT/'dataset_manifest.json')
    for name, expected in manifest['payload_sha256'].items():
        if sha(OUT/name)!=expected: raise ValueError('Changed dataset')
    if (OUT/'training_inputs_freeze.json').exists(): raise ValueError('Preserve first training run')
    (OUT/'training_inputs_freeze.json').write_text(json.dumps(dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        trained=False,hashes={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),OUT/'dataset_manifest.json',
        CONTROL/'implementation_pre_training_freeze.json']}),indent=2)+'\n')
    torch.set_num_threads(2); torch.set_default_dtype(torch.float64); torch.use_deterministic_algorithms(True)
    with np.load(OUT/'graph_inputs.npz',allow_pickle=False) as source: data={k:source[k] for k in source.files}
    with gzip.open(OUT/'events.jsonl.gz','rt') as stream: rows=list(map(json.loads,stream))
    if list(data['event_id']) != [r['event_id'] for r in rows]: raise ValueError('Event alignment')
    index={r['event_id']:i for i,r in enumerate(rows)}
    phases={}
    for phase, cutoff, end, years in [('stability','2012-12-31','2018-12-31',(2013,2018)),
                                     ('primary','2018-12-31','2025-12-31',(2019,2025))]:
        training,sample,excluded=phase_split(rows,cutoff,end)
        train=np.array([index[r['event_id']] for r in training]); evaluation=np.array([index[r['event_id']] for r in sample])
        inputs,recipe=normalize(data,train)
        (OUT/(phase+'_normalizer.json')).write_text(json.dumps(recipe,indent=2)+'\n')
        target=torch.tensor([r['target_growth'] for r in training]); weights=torch.from_numpy(issuer_weights(training)*len(training))
        predictions={}; logs={}
        for seed in (17,29,43):
            for mode in ('mean','graph'):
                torch.manual_seed(seed)
                model=Network(inputs['focal'].shape[1],inputs['customer'].shape[1])
                optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.001)
                rng=np.random.default_rng(seed); losses=[]
                for epoch in range(30):
                    permutation=rng.permutation(len(train)); total=0.
                    for start in range(0,len(train),256):
                        local=permutation[start:start+256]
                        optimizer.zero_grad(set_to_none=True)
                        p=model(*batch(inputs,data['offsets'],train[local]),mode=='graph')
                        loss=((p-target[local])**2*weights[local]).mean()
                        if not torch.isfinite(loss): raise ValueError('Nonfinite training loss')
                        loss.backward(); optimizer.step(); total+=float(loss.detach())*len(local)/len(train)
                    losses.append(total)
                key=f'{mode}_{seed}'
                np.savez_compressed(OUT/(phase+'_'+key+'_weights.npz'),**{k:v.detach().numpy() for k,v in model.state_dict().items()})
                predictions[key]=infer(model,inputs,data['offsets'],evaluation,mode=='graph')
                logs[key]=dict(epoch_losses=losses,parameters=sum(p.numel() for p in model.parameters()))
                print(json.dumps(dict(phase=phase,model=key,completed_epochs=30,training_loss=losses[-1])),flush=True)
        for mode in ('mean','graph'): predictions[mode+'_ensemble']=np.mean([predictions[f'{mode}_{s}'] for s in (17,29,43)],axis=0)
        with gzip.open(EVENTS/(phase+'_predictions.jsonl.gz'),'rt') as stream: prior=list(map(json.loads,stream))
        if [r['event_id'] for r in prior]!=[r['event_id'] for r in sample]: raise ValueError('Prior alignment')
        for key in ('augmented','zero','persistence','industry'): predictions[key]=np.array([r[key] for r in prior])
        with gzip.open(OUT/(phase+'_predictions.jsonl.gz'),'wt') as stream:
            for i,row in enumerate(sample): stream.write(json.dumps(dict(event_id=row['event_id'],target_growth=row['target_growth'],
                **{k:float(v[i]) for k,v in predictions.items()}),allow_nan=False)+'\n')
        phases[phase]=score(sample,predictions,phase,years)
        phases[phase].update(training_reports=len(train),excluded_decisions_before_fit=excluded,training_logs=logs)
    result=dict(at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),phases=phases,
                candidate_pass=phases['primary']['primary_style_pass'] and phases['stability']['stability_pass'],
                profitable_trading_edge_verified=False,analyst_consensus_compared=False,
                historical_holdout_pristine=False,independently_audited=False)
    (OUT/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:{x:v for x,v in p.items() if x!='training_logs'} for k,p in phases.items()},indent=2))


if __name__=='__main__': main()
