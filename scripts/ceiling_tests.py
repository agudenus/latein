#!/usr/bin/env python3
"""How accurate could an opponent model get? (KvK 21, true pools given)

1. Drift: how far kingdoms move in pool rank between two power snapshots.
2. Slack: how far apart real partners are, in ranks and in log power.
3. Learned kernel: conditional logit on many features, trained on KvK 19+20,
   tested on 21, plus an in-sample fit on 21 as an optimistic upper bound.
All use a post-hoc snapshot, so every number here is flattering.
"""
import glob, json
import numpy as np, pandas as pd
m = pd.read_csv("data/matchups.csv")
P = json.load(open("data/pools_by_kvk.json"))
S = [pd.read_csv(f).set_index("kid") for f in sorted(glob.glob("data/mightpulse/kingdoms_*.csv"))]
s = S[0]

def groups(v, lo=20):
    x = m[(m.kvk == v)].set_index("kingdom").opponent
    for a, b in P[str(v)]:
        ks = [k for k in range(a, b + 1) if k in s.index and k in x.index and x[k] in s.index and a <= x[k] <= b]
        if len(ks) >= lo: yield (a, b), ks, x

print("pool, n | partner rank gap 25/50/75/90% | |dlog power| 50% | 13-day drift in ranks 50/90%")
for (a, b), ks, x in groups(21):
    r = s.loc[ks, "gov_power"].rank(); lp = np.log(s.loc[ks, "gov_power"])
    g = np.array([abs(r[k] - r[x[k]]) for k in ks if x[k] in r.index])
    d = np.array([abs(lp[k] - lp[x[k]]) for k in ks if x[k] in r.index])
    r2 = S[-1].reindex(ks).gov_power.rank(); dr = (r - r2).abs()
    print(f"K{a}-{b} n={len(ks)} | {np.percentile(g,[25,50,75,90]).round(0)} | {np.median(d):.3f} | {dr.quantile(.5):.0f}/{dr.quantile(.9):.0f}")

wr = {v: m[m.kvk < v].assign(w=lambda d: (d.battle == "W") * 1.).groupby("kingdom").w.mean() for v in (19, 20, 21)}
L = ["gov_power", "troop_power", "mystic_trial", "kills", "power", "alliance_power", "active_players"]
def build(v):
    prev = {}
    for u in (v - 1, v - 2):
        for k, o in m[m.kvk == u][["kingdom", "opponent"]].values: prev.setdefault(k, set()).add(o)
    out = []
    for _, ks, x in groups(v):
        X = np.column_stack([np.log(s.loc[ks, f].clip(lower=1)) for f in L] + [wr[v].reindex(ks).fillna(.5)])
        X = (X - X.mean(0)) / (X.std(0) + 1e-9)
        D = np.abs(X[:, None] - X[None])
        F = np.concatenate([D, np.minimum(D, .3)], 2)
        ix = {k: i for i, k in enumerate(ks)}
        ok = ~np.eye(len(ks), dtype=bool)
        for k in ks:
            for o in prev.get(k, ()):
                if o in ix: ok[ix[k], ix[o]] = False
        out.append((F, ok, np.array([ix.get(x[k], -1) for k in ks])))
    return out
def fit(data, it=600, lr=.03, l2=1e-3):
    w = np.zeros(data[0][0].shape[2]); mo = w.copy(); ve = w.copy()
    for t in range(1, it + 1):
        g = -l2 * w; n = 0; G = np.zeros_like(w)
        for F, ok, y in data:
            z = np.where(ok, F @ w, -1e9); p = np.exp(z - z.max(1, keepdims=True)); p /= p.sum(1, keepdims=True)
            i = np.where(y >= 0)[0]
            G += F[i, y[i]].sum(0) - np.einsum("ij,ijk->k", p[i], F[i]); n += len(i)
        g += G / n; mo = .9 * mo + .1 * g; ve = .99 * ve + .01 * g * g
        w += lr * (mo / (1 - .9 ** t)) / (np.sqrt(ve / (1 - .99 ** t)) + 1e-8)
    return w
def score(data, w):
    rk = []; size = []
    for F, ok, y in data:
        z = np.where(ok, F @ w, -1e9) + np.random.default_rng(0).normal(0, 1e-9, ok.shape)
        i = np.where(y >= 0)[0]; rk += list((z[i] > z[i, y[i]][:, None]).sum(1)); size += [len(ok)] * len(i)
    rk = np.array(rk); return " ".join(f"top{k} {np.mean(rk < k):.1%}" for k in (1, 5, 10, 25)) + f" (random top1 {np.mean(1/np.array(size)):.1%}, n={len(rk)})"
T = {v: build(v) for v in (19, 20, 21)}
only = np.zeros(2 * (len(L) + 1)); only[0] = -1
print("KvK21 power only      ", score(T[21], only))
print("KvK21 learned on 19+20", score(T[21], fit(T[19] + T[20])))
w = fit(T[21]); print("KvK21 fitted on itself", score(T[21], w))
print("weights", dict(zip(L + ["winrate"], (w[:8] + w[8:]).round(2))))
