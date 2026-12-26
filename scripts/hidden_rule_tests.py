#!/usr/bin/env python3
"""Look for a hidden rule behind the slack in power pairing.
A. Brackets: a rank cut that (almost) no pair crosses, vs smooth simulated pairs.
B. Hidden score: does a kingdom's signed power offset to its opponent persist?
C. Does last result, streak or record shift that offset?"""
import glob, json
import numpy as np, pandas as pd
rng = np.random.default_rng(0)
m = pd.read_csv("data/matchups.csv"); P = json.load(open("data/pools_by_kvk.json"))
s = pd.read_csv(sorted(glob.glob("data/mightpulse/kingdoms_*.csv"))[0]).set_index("kid")
lp = np.log(s.gov_power)
def cuts(pairs, n):
    c = np.zeros(n + 1, int)
    for a, b in pairs: c[min(a, b) + 1:max(a, b) + 1] += 1
    return c
print("A. fewest crossings at any rank cut in the middle 80%: real vs smooth simulation (5/50%)")
for a, b in P["21"]:
    x = m[(m.kvk == 21) & (m.kingdom < m.opponent) & m.kingdom.between(a, b) & m.opponent.between(a, b)]
    x = x[x.kingdom.isin(s.index) & x.opponent.isin(s.index)]
    if len(x) < 45: continue
    ks = sorted(set(x.kingdom) | set(x.opponent)); n = len(ks)
    r = lp[ks].rank(method="first").astype(int) - 1
    pr = list(zip(r[x.kingdom], r[x.opponent])); lo, hi = int(n * .1), int(n * .9)
    sd = np.std([p - q for p, q in pr]) / np.sqrt(2) ; sim = []
    for _ in range(200):
        o = np.argsort(np.arange(n) + rng.normal(0, sd, n)); sim.append(cuts(list(zip(o[::2], o[1::2])), n)[lo:hi].min())
    print(f"  K{a}-{b}: real {cuts(pr, n)[lo:hi].min()}, sim {np.percentile(sim,5):.0f}/{np.median(sim):.0f}")
d = m[m.kingdom.isin(s.index) & m.opponent.isin(s.index)].copy()
d["off"] = lp.reindex(d.opponent).values - lp.reindex(d.kingdom).values
# own power causes regression to the mean: remove pool-wise linear dependence on own power
d["own"] = lp.reindex(d.kingdom).values; out = []
for v in (18, 19, 20, 21):
    for a, b in P[str(v)]:
        q = d[(d.kvk == v) & d.kingdom.between(a, b)]
        if len(q) > 30:
            f = np.polyfit(q.own, q.off, 1); out.append(pd.Series(q.off - np.polyval(f, q.own), index=q.index))
d["res"] = pd.concat(out); W = d.pivot_table(index="kingdom", columns="kvk", values="res")
print("B. correlation of residual offsets between KvKs\n", W.corr().round(3).to_string())
h = m.assign(w=(m.battle == "W") * 1., p=(m.prep == "W") * 1.)
q = d[d.kvk == 21].set_index("kingdom").res; g = h[h.kvk < 21].sort_values("kvk").groupby("kingdom")
z = pd.DataFrame(dict(res=q, last=g.w.last(), last3=g.w.apply(lambda t: t.tail(3).mean()), wr=g.w.mean(), prep=g.p.mean(), wins=g.w.sum(), games=g.w.size())).dropna()
print("C. correlation with KvK 21 offset, n=%d\n" % len(z), z.corr().res.round(3).to_string())
