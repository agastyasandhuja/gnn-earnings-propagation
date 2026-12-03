"""A small two-layer GraphSAGE-style GNN in numpy (no deep-learning library in this venv).

Per week t (all weeks processed at once as tensors):
  X  (T, N, F)  node features, P (T, N, N) row-normalized neighbor matrix (mean over neighbors),
  M  (T, N)     1 where the node has valid features and target
  H1 = relu(X W1s + (P X) W1n + b1)
  H2 = relu(H1 W2s + (P H1) W2n + b2)
  y_hat = H2 v + X u + c[firm] + c0       (linear skip so the GNN nests a linear model)
Loss: mean squared error over valid nodes (+ small L2 on weights). Trained full-batch with Adam.
"""
import numpy as np

PARAMS = ["W1s", "W1n", "b1", "W2s", "W2n", "b2", "v", "u", "c", "c0"]


def init(F, N, hidden=16, seed=0, y_mean=0.0):
    r = np.random.default_rng(seed)
    g = lambda a, b: r.normal(0, np.sqrt(2 / (a + b)), (a, b))
    return {"W1s": g(F, hidden), "W1n": g(F, hidden), "b1": np.zeros(hidden),
            "W2s": g(hidden, hidden), "W2n": g(hidden, hidden), "b2": np.zeros(hidden),
            "v": r.normal(0, 0.01, hidden), "u": np.zeros(F), "c": np.zeros(N), "c0": np.array(y_mean)}


def forward(p, X, P):
    PX = np.einsum("tij,tjf->tif", P, X)
    Z1 = X @ p["W1s"] + PX @ p["W1n"] + p["b1"]
    H1 = np.maximum(Z1, 0)
    PH1 = np.einsum("tij,tjh->tih", P, H1)
    Z2 = H1 @ p["W2s"] + PH1 @ p["W2n"] + p["b2"]
    H2 = np.maximum(Z2, 0)
    yh = H2 @ p["v"] + X @ p["u"] + p["c"][None, :] + p["c0"]
    return yh, (PX, Z1, H1, PH1, Z2, H2)


def loss_grad(p, X, P, Y, M, l2=1e-4):
    yh, (PX, Z1, H1, PH1, Z2, H2) = forward(p, X, P)
    n = M.sum()
    err = np.where(M > 0, yh - np.nan_to_num(Y), 0.0)
    loss = (err ** 2).sum() / n
    g = 2 * err / n                                         # (T, N)
    G = {"v": np.einsum("tnh,tn->h", H2, g), "u": np.einsum("tnf,tn->f", X, g),
         "c": g.sum(axis=0), "c0": np.array(g.sum())}
    dZ2 = g[..., None] * p["v"][None, None, :] * (Z2 > 0)
    G["W2s"] = np.einsum("tnh,tnk->hk", H1, dZ2)
    G["W2n"] = np.einsum("tnh,tnk->hk", PH1, dZ2)
    G["b2"] = dZ2.sum(axis=(0, 1))
    dH1 = dZ2 @ p["W2s"].T + np.einsum("tji,tjk->tik", P, dZ2 @ p["W2n"].T)
    dZ1 = dH1 * (Z1 > 0)
    G["W1s"] = np.einsum("tnf,tnh->fh", X, dZ1)
    G["W1n"] = np.einsum("tnf,tnh->fh", PX, dZ1)
    G["b1"] = dZ1.sum(axis=(0, 1))
    for k in ["W1s", "W1n", "W2s", "W2n"]:
        loss += l2 * (p[k] ** 2).sum()
        G[k] = G[k] + 2 * l2 * p[k]
    return loss, G


def train(X, P, Y, M, epochs, seed=0, lr=0.01, hidden=16, val=None):
    """Adam, full batch. If val=(X,P,Y,M) is given, returns the per-epoch validation MSE too."""
    p = init(X.shape[2], X.shape[1], hidden, seed, float(np.nanmean(np.where(M > 0, Y, np.nan))))
    m = {k: np.zeros_like(v) for k, v in p.items()}
    s = {k: np.zeros_like(v) for k, v in p.items()}
    curve = []
    for ep in range(1, epochs + 1):
        _, G = loss_grad(p, X, P, Y, M)
        for k in PARAMS:
            m[k] = 0.9 * m[k] + 0.1 * G[k]
            s[k] = 0.999 * s[k] + 0.001 * G[k] ** 2
            p[k] = p[k] - lr * (m[k] / (1 - 0.9 ** ep)) / (np.sqrt(s[k] / (1 - 0.999 ** ep)) + 1e-8)
        if val is not None:
            curve.append(mse(p, *val))
    return p, curve


def mse(p, X, P, Y, M):
    yh, _ = forward(p, X, P)
    return float(((yh - np.nan_to_num(Y)) ** 2 * M).sum() / M.sum())


def predict(p, X, P):
    return forward(p, X, P)[0]
