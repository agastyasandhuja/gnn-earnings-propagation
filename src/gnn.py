"""Small deterministic one-hop typed message-passing network, standard library only."""
import math
import random


def inputs(row, messages=True):
    # Only the announcing node carries the observed shock. Direction-specific
    # neighbor means use the full graph, not the set of peers with labels.
    values = [row['history'], row['market'], row['reaction'],
            row['reaction'] * row['forward'] / max(1, row['peer_in_degree']) if messages else 0.0,
            row['reaction'] * row['backward'] / max(1, row['peer_out_degree']) if messages else 0.0]
    if row.get('group_momentum') is not None: values.append(row['group_momentum'])
    return values


def fit_predict(train, test, *, seed=17, epochs=80, learning_rate=0.03, hidden=4, messages=True):
    if not train:
        raise ValueError('GNN requires training examples')
    raw=[inputs(r,messages) for r in train]; width=len(raw[0]); n=len(train)
    means=[sum(x[j] for x in raw)/n for j in range(width)]
    scales=[max(1e-8, math.sqrt(sum((x[j]-means[j])**2 for x in raw)/n)) for j in range(width)]
    ym=sum(r['y'] for r in train)/n
    ys=max(1e-8, math.sqrt(sum((r['y']-ym)**2 for r in train)/n))
    def transform(r):
        v=inputs(r,messages)
        return [(v[j]-means[j])/scales[j] for j in range(width)]
    xs=[transform(r) for r in train]; targets=[(r['y']-ym)/ys for r in train]
    rng=random.Random(seed)
    w=[[rng.uniform(-0.15,0.15) for _ in range(width)] for _ in range(hidden)]
    bias=[0.0]*hidden; out=[rng.uniform(-0.15,0.15) for _ in range(hidden)]; intercept=0.0
    for _ in range(epochs):
        gw=[[0.0]*width for _ in range(hidden)]; gb=[0.0]*hidden; go=[0.0]*hidden; gi=0.0
        for x,y in zip(xs,targets):
            h=[math.tanh(bias[k]+sum(w[k][j]*x[j] for j in range(width))) for k in range(hidden)]
            error=intercept+sum(out[k]*h[k] for k in range(hidden))-y
            gi+=error
            for k in range(hidden):
                go[k]+=error*h[k]
                delta=error*out[k]*(1-h[k]*h[k]); gb[k]+=delta
                for j in range(width): gw[k][j]+=delta*x[j]
        intercept-=learning_rate*gi/n
        for k in range(hidden):
            out[k]-=learning_rate*go[k]/n; bias[k]-=learning_rate*gb[k]/n
            for j in range(width): w[k][j]-=learning_rate*gw[k][j]/n
    result=[]
    for r in test:
        x=transform(r)
        h=[math.tanh(bias[k]+sum(w[k][j]*x[j] for j in range(width))) for k in range(hidden)]
        result.append(ym+ys*(intercept+sum(out[k]*h[k] for k in range(hidden))))
    return result
