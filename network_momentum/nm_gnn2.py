"""GNN v2 vs benchmarks (pre-registered in docs/gnn_v2_preregistration.md). Needs PyTorch (Python 3.12 env).

python nm_gnn2.py            full walk-forward 2010-2025 -> data_nm/gnn2_preds.csv, data_nm/gnn2.txt
python nm_gnn2.py --time     time a few training steps and exit
"""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parent / "data_nm"
V2 = (ROOT.parent / "data_nm_live" / "v2") if "--live" in sys.argv else ROOT / "v2"
torch.set_num_threads(8)
DEV = "mps" if "--cpu" not in sys.argv and torch.backends.mps.is_available() else "cpu"
RELS = ["learned", "customer", "supplier", "competitor"]
H, MAXEP, LR, SEEDS = 32, 60, 1e-3, 5

idx = pd.read_csv(V2 / "index.csv", dtype={"month": str})
MONTHS = list(idx.month)
ALPHA = "--target" in sys.argv and sys.argv[sys.argv.index("--target") + 1] == "alpha"
if ALPHA:   # factor- and industry-adjusted next-month returns (nm_alpha_target.py)
    _at = pd.read_csv(ROOT / "alpha_target.csv", dtype={"month": str})
    AT = {m: g.set_index("permno").alpha_next for m, g in _at.groupby("month")}


def load(m):
    z = np.load(V2 / f"m{m}.npz")
    d = {"X": torch.tensor(z["X"]), "y": torch.tensor(z["y"]), "permno": z["permno"],
         "sic": torch.tensor(z["sic"]), "agg": z["agg"]}
    for r in RELS:
        d[r] = (torch.tensor(z[f"rel_{r}_src"]), torch.tensor(z[f"rel_{r}_dst"]), torch.tensor(z[f"rel_{r}_w"]))
    codes, inv = torch.unique(d["sic"], return_inverse=True)
    d["ind_inv"], d["ind_cnt"] = inv, torch.bincount(inv).float()
    d["ind_ok"] = (d["ind_cnt"][inv] > 1) & (d["sic"] >= 0)
    y = d["y"].clone()
    if ALPHA:
        y = torch.tensor(AT[m].reindex(z["permno"]).values.astype(np.float32)) if m in AT else torch.full_like(y, float("nan"))
    ok = ~torch.isnan(y)
    rk = torch.zeros_like(y); rk[ok] = (torch.argsort(torch.argsort(y[ok])).float() + 1) / (ok.sum() + 1)
    d["target"] = torch.where(ok, torch.erfinv(2 * rk - 1) * 2 ** 0.5, torch.zeros_like(y))
    d["ok"] = ok
    # all typed edges in one list: segment id = dst * R + relation, so one softmax covers every relation
    R_ = len(RELS)
    d["e_src"] = torch.cat([d[r][0] for r in RELS]); d["e_dst"] = torch.cat([d[r][1] for r in RELS])
    d["e_rel"] = torch.cat([torch.full((len(d[r][0]),), i, dtype=torch.long) for i, r in enumerate(RELS)])
    d["e_logw"] = torch.log(torch.cat([d[r][2] for r in RELS]))
    d["e_seg"] = d["e_dst"] * R_ + d["e_rel"]
    d["e_sflat"] = d["e_src"] * R_ + d["e_rel"]
    d["rel_mask"] = (torch.bincount(d["e_seg"], minlength=len(y) * R_) > 0).view(len(y), R_)
    for k, v in list(d.items()):
        if torch.is_tensor(v):
            d[k] = v.to(DEV)
        elif isinstance(v, tuple):
            d[k] = tuple(t.to(DEV) for t in v)
    return d


DATA = {m: load(m) for m in MONTHS}
print(f"loaded {len(DATA)} months", flush=True)


def scatter_softmax(score, dst, n):
    mx = torch.full((n,), -1e9, device=score.device).scatter_reduce(0, dst, score, reduce="amax", include_self=True)
    ex = torch.exp(score - mx.index_select(0, dst).detach())
    den = torch.zeros(n, device=score.device).index_add(0, dst, ex)
    return ex / (den.index_select(0, dst) + 1e-12)


class RelLayer(nn.Module):
    def __init__(self, use_graph=True):
        super().__init__()
        self.use_graph = use_graph
        self.self_lin = nn.Linear(H, H)
        if use_graph:
            R_ = len(RELS)
            self.W_rel = nn.Linear(H, H * R_, bias=False)         # one transform per relation, computed at once
            self.W_ind = nn.Linear(H, H, bias=False)
            self.a_src = nn.Parameter(torch.randn(R_, H) * 0.1)
            self.a_dst = nn.Parameter(torch.randn(R_, H) * 0.1)
            self.rel_q = nn.Parameter(torch.randn(H) * 0.1)
            self.rel_V = nn.Linear(H, H)

    def forward(self, h, d):
        n = h.shape[0]
        dv = h.device
        own = self.self_lin(h)
        if not self.use_graph:
            return h + F.elu(own)
        R_ = len(RELS)
        Wh = self.W_rel(h).view(n, R_, H)
        src, dst, rel, seg = d["e_src"], d["e_dst"], d["e_rel"], d["e_seg"]
        Whf = Wh.reshape(n * R_, H)
        hs = Whf.index_select(0, d["e_sflat"])                    # E x H
        s_src = (Wh * self.a_src).sum(-1).reshape(-1)            # per (node, relation) attention terms
        s_dst = (Wh * self.a_dst).sum(-1).reshape(-1)
        score = F.leaky_relu(s_src.index_select(0, d["e_sflat"]) + s_dst.index_select(0, seg), 0.2) + d["e_logw"]
        att = scatter_softmax(score, seg, n * R_)
        rel_msgs = torch.zeros(n * R_, H, device=dv).index_add(0, seg, att[:, None] * hs).view(n, R_, H)
        Wi = self.W_ind(h)
        S = torch.zeros(int(d["ind_inv"].max()) + 1, H, device=dv).index_add(0, d["ind_inv"], Wi)
        ind = ((S.index_select(0, d["ind_inv"]) - Wi) / (d["ind_cnt"][d["ind_inv"]] - 1).clamp(min=1)[:, None]) * d["ind_ok"][:, None]
        M = torch.cat([own[:, None], rel_msgs, ind[:, None]], 1)   # n x (1 + R + 1) x H
        mask = torch.cat([torch.ones(n, 1, dtype=torch.bool, device=dv), d["rel_mask"], d["ind_ok"][:, None]], 1)
        sc = (torch.tanh(self.rel_V(M)) * self.rel_q).sum(-1).masked_fill(~mask, -1e9)
        out = (torch.softmax(sc, 1)[..., None] * M).sum(1)
        return h + F.elu(out)


class Net(nn.Module):
    def __init__(self, use_graph=True):
        super().__init__()
        self.enc = nn.Sequential(nn.Linear(9, H), nn.ReLU())
        self.l1, self.l2 = RelLayer(use_graph), RelLayer(use_graph)
        self.out = nn.Linear(H, 1)

    def forward(self, d):
        h = self.enc(d["X"]); h = self.l2(self.l1(h, d), d)
        return self.out(h).squeeze(1)


def ic_loss(p, d):
    w = d["ok"].float(); k = w.sum()
    a = (p - (p * w).sum() / k) * w; b = (d["target"] - (d["target"] * w).sum() / k) * w
    return -(a * b).sum() / (a.norm() * b.norm() + 1e-9)


def train(months, epochs, seed, use_graph, val=None):
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    net = Net(use_graph).to(DEV); opt = torch.optim.Adam(net.parameters(), lr=LR)
    curve = []
    for ep in range(epochs):
        net.train()
        for m in rng.permutation([m for m in months if DATA[m]["ok"].sum() >= 50]):
            opt.zero_grad(); loss = ic_loss(net(DATA[m]), DATA[m]); loss.backward(); opt.step()
        if val is not None:
            net.eval()
            with torch.no_grad():
                curve.append(np.mean([-ic_loss(net(DATA[m]), DATA[m]).item() for m in val if DATA[m]["ok"].sum() >= 50]))
            if len(curve) - 1 - int(np.argmax(curve)) >= 10:   # stop after 10 epochs without improvement
                break
    return net, curve


def predict(nets, m):
    with torch.no_grad():
        for n_ in nets:
            n_.eval()
        return np.mean([n_(DATA[m]).cpu().numpy() for n_ in nets], axis=0)


if "--live" in sys.argv:
    # Score the latest month for trading: train exactly as for a new test year (all months with a known
    # next-month return; epochs picked on the most recent 12 of them; 5 seeds averaged).
    latest = MONTHS[-1]
    tr = [m for m in MONTHS if DATA[m]["ok"].sum() >= 50]
    va = tr[-12:]; inner = [m for m in tr if m not in va]
    _, curve = train(inner, MAXEP, 0, True, val=va)
    ep = int(np.argmax(curve)) + 1
    nets = [train(tr, ep, s, True)[0] for s in range(SEEDS)]
    out = pd.DataFrame({"month": latest, "permno": DATA[latest]["permno"], "score": predict(nets, latest)})
    out.to_csv(ROOT.parent / "data_nm_live" / "live_scores.csv", index=False)
    print(f"live scores for {latest}: {len(out)} stocks, trained on {len(tr)} months, epochs {ep}")
    sys.exit()
if "--profile" in sys.argv:
    from torch.profiler import profile
    tr = [m for m in MONTHS if m < "2010-01"][:10]
    net = Net(True); opt = torch.optim.Adam(net.parameters(), lr=LR)
    with profile() as prof:
        for m in tr:
            opt.zero_grad(); ic_loss(net(DATA[m]), DATA[m]).backward(); opt.step()
    print(prof.key_averages().table(sort_by="self_cpu_time_total", row_limit=12))
    sys.exit()
if "--time" in sys.argv:
    tr = [m for m in MONTHS if m < "2010-01"]
    for g in (True, False):
        t0 = time.time(); train(tr[:30], 1, 0, g); print(f"graph={g}: {(time.time() - t0) / 30 * 1000:.1f} ms per month-step")
    sys.exit()

# ---------------- walk-forward ----------------
if __name__ != "__main__":
    raise SystemExit
PARTS = ROOT / ("gnn2a_parts" if ALPHA else "gnn2_parts"); PARTS.mkdir(exist_ok=True)
YEARS = [int(y) for y in sys.argv[sys.argv.index("--years") + 1].split(",")] if "--years" in sys.argv else \
        ([] if "--combine" in sys.argv else list(range(2010, 2026)))
if "--threads" in sys.argv:
    torch.set_num_threads(int(sys.argv[sys.argv.index("--threads") + 1]))
t0 = time.time()
for Y in YEARS:
    rows = []
    tr = [m for m in MONTHS if m < f"{Y}-01"]
    te = [m for m in MONTHS if m[:4] == str(Y)]
    va = [m for m in tr if m[:4] == str(Y - 1)]; inner = [m for m in tr if m not in va]
    preds = {}
    if ALPHA:
        preds["MLP no graph"] = {m: np.full(len(DATA[m]["y"]), np.nan) for m in te}
    for name, g in ([("GNN v2", True)] if ALPHA else [("GNN v2", True), ("MLP no graph", False)]):
        _, curve = train(inner, MAXEP, 0, g, val=va)
        ep = int(np.argmax(curve)) + 1
        nets = [train(tr, ep, s, g)[0] for s in range(SEEDS)]
        preds[name] = {m: predict(nets, m) for m in te}
        print(f"  {Y} {name}: epochs {ep}, validation IC {max(curve):.4f} on {Y - 1} ({time.time() - t0:.0f}s)", flush=True)
    # ridge on node features + neighbor averages (alpha 1, fixed)
    Xtr = np.vstack([np.hstack([DATA[m]["X"].numpy(), DATA[m]["agg"]])[DATA[m]["ok"].numpy()] for m in tr])
    ytr = np.concatenate([DATA[m]["target"].numpy()[DATA[m]["ok"].numpy()] for m in tr])
    A = np.column_stack([np.ones(len(Xtr)), Xtr])
    beta = np.linalg.solve(A.T @ A + np.eye(A.shape[1]), A.T @ ytr)
    for m in te:
        d = DATA[m]
        Xm = np.column_stack([np.ones(len(d["y"])), d["X"].numpy(), d["agg"]])
        rows.append(pd.DataFrame({"month": m, "permno": d["permno"], "ret_next": d["y"].numpy(),
                                  "GNN v2": preds["GNN v2"][m], "MLP no graph": preds["MLP no graph"][m],
                                  "Linear same features": Xm @ beta, "Momentum 12-2": d["X"][:, 1].numpy()}))
    pd.concat(rows, ignore_index=True).to_csv(PARTS / f"{Y}.csv", index=False)
if "--combine" not in sys.argv:
    sys.exit()
E = pd.concat([pd.read_csv(PARTS / f"{Y}.csv", dtype={"month": str}) for Y in range(2010, 2026)], ignore_index=True)
if ALPHA:
    E = E.merge(_at[["month", "permno", "alpha_next"]], on=["month", "permno"], how="left")
    E.to_csv(ROOT / "gnn2a_preds.csv", index=False)
    print("wrote gnn2a_preds.csv", len(E))
    sys.exit()
v1 = pd.read_csv(ROOT / "gnn_preds.csv", dtype={"month": str})[["month", "permno", "GNN", "L1 linear network"]] \
       .rename(columns={"GNN": "GNN v1", "L1 linear network": "Linear network (v1)"})
E = E.merge(v1, on=["month", "permno"], how="left")
E.to_csv(ROOT / "gnn2_preds.csv", index=False)


def nw_t(x, lags=6):
    x = np.asarray(x); mu = x.mean(); e = x - mu; n = len(x)
    v = (e @ e) / n + 2 * sum((1 - l / (lags + 1)) * (e[l:] @ e[:-l]) / n for l in range(1, lags + 1))
    return mu / np.sqrt(v / n)


MODELS = ["GNN v2", "MLP no graph", "Linear same features", "GNN v1", "Linear network (v1)", "Momentum 12-2"]
Ev = E.dropna(subset=["ret_next"])
ic = Ev.groupby("month").apply(lambda g: pd.Series({k: g[k].rank().corr(g.ret_next.rank()) for k in MODELS}))
out = []
for lab, I in [("2010-2025", ic), ("2015-2025", ic[ic.index >= "2015"])]:
    out.append(f"\n=== {lab}: {len(I)} months. Mean monthly rank IC (NW t)")
    for k in MODELS:
        out.append(f"  {k:24s} {I[k].mean():8.4f}  t {nw_t(I[k].dropna().values):6.2f}")
    for a, b in [("GNN v2", "Linear same features"), ("GNN v2", "MLP no graph"), ("GNN v2", "GNN v1"),
                 ("GNN v2", "Momentum 12-2")]:
        dd = (I[a] - I[b]).dropna().values
        out.append(f"  DM {a} vs {b:22s} IC diff {dd.mean():8.4f}  t {nw_t(dd):6.2f}")
p1 = nw_t((ic["GNN v2"] - ic["Linear same features"]).values); p2 = nw_t((ic["GNN v2"] - ic["MLP no graph"]).values)
txt = "\n".join(out) + (f"\n\nP1 (GNN v2 beats linear, t > 2): {'MET' if p1 > 2 else 'NOT MET'} (t {p1:.2f})"
                         f"\nP2 (GNN v2 beats MLP without graph, t > 2): {'MET' if p2 > 2 else 'NOT MET'} (t {p2:.2f})")
print(txt)
open(ROOT / "gnn2.txt", "w").write(txt + "\n")
