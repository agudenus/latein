#!/usr/bin/env python3
"""
Does power sort pairings inside a pool?

Uses a MightPulse snapshot (data/mightpulse/kingdoms_*.csv, latest by default)
against the actual pairings. CAVEAT: the snapshot is current, so for older
KvKs today's power partly reflects results since then. The most recent KvK is
the fairest test, and the next KvK after the snapshot is the clean one.

1. Correlation of log(stat) between paired kingdoms vs a within pool shuffle.
2. Backtest: rank pool candidates (cooldown applied) by closeness in the
   stat, compare top 1/5/10 accuracy with uniform and with battle record.
"""
import glob
import json
import sys
from collections import defaultdict
import numpy as np
import pandas as pd

snap = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob("data/mightpulse/kingdoms_*.csv"))[-1]
K = pd.read_csv(snap).set_index("kid")
m = pd.read_csv("data/matchups.csv")
P = {int(k): v for k, v in json.load(open("data/pools_by_kvk.json")).items()}
rng = np.random.default_rng(0)
STATS = ["gov_power", "troop_power", "power", "avg_power", "active_7d", "active_30d"]
print(f"snapshot {snap}, {len(K)} kingdoms")


def pool_of(v, k):
    return next((a, b) for a, b in P[v] if a <= k <= b)


# battle win rate before each KvK, smoothed
wins, games, wr_at = defaultdict(int), defaultdict(int), {}
for v in sorted(m.kvk.unique()):
    x = m[m.kvk == v]
    for k in x.kingdom:
        wr_at[(v, k)] = (wins[k] + 1) / (games[k] + 2)
    for r in x[x.opponent != 0].itertuples():
        games[r.kingdom] += 1
        wins[r.kingdom] += r.battle == "W"

print("\n1. Pair correlation of log(stat), observed vs within pool shuffle")
for v in (19, 20, 21):
    x = m[(m.kvk == v) & (m.opponent != 0) & (m.kingdom < m.opponent)]
    line = []
    for s in STATS + ["record"]:
        if s == "record":
            f = lambda k: wr_at[(v, k)]
        else:
            col = np.log1p(K[s].clip(lower=0))
            f = lambda k, col=col: col.get(k, np.nan)
        a = np.array([f(k) for k in x.kingdom]); b = np.array([f(k) for k in x.opponent])
        ok = ~(np.isnan(a) | np.isnan(b)); a, b = a[ok], b[ok]
        r = np.corrcoef(np.r_[a, b], np.r_[b, a])[0, 1]
        # within pool shuffle null
        pools = np.array([str(pool_of(v, k)) for k in x.kingdom])[ok]
        null = []
        for _ in range(200):
            aa, bb = [], []
            for p in set(pools):
                vals = np.r_[a[pools == p], b[pools == p]]
                rng.shuffle(vals); h = len(vals) // 2
                aa.append(vals[:h]); bb.append(vals[h:2 * h])
            aa, bb = np.concatenate(aa), np.concatenate(bb)
            null.append(np.corrcoef(np.r_[aa, bb], np.r_[bb, aa])[0, 1])
        line.append(f"{s} {r:+.2f} (null {np.mean(null):+.2f})")
    print(f"  KvK {v}: " + ", ".join(line))

print("\n2. Backtest, actual pool given, cooldown applied")
hist = defaultdict(dict)
for r in m.itertuples():
    hist[r.kingdom][r.kvk] = r.opponent
for v in (19, 20, 21):
    x = m[m.kvk == v]
    res = defaultdict(list)
    for a, b in P[v]:
        px = x[x.kingdom.between(a, b)]
        ks = px.kingdom.to_numpy()
        for r in px[px.opponent != 0].itertuples():
            ban = {hist[r.kingdom].get(v - 1), hist[r.kingdom].get(v - 2), r.kingdom}
            cand = [k for k in ks if k not in ban]
            if r.opponent not in cand or len(cand) < 5:
                continue
            j = cand.index(r.opponent)
            noise = rng.random(len(cand)) * 1e-9
            for s in ("gov_power", "troop_power", "record"):
                if s == "record":
                    d = np.array([abs(wr_at[(v, k)] - wr_at[(v, r.kingdom)]) for k in cand])
                else:
                    col = np.log1p(K[s].clip(lower=0))
                    me = col.get(r.kingdom, np.nan)
                    d = np.array([abs(col.get(k, np.nan) - me) for k in cand])
                    d = np.nan_to_num(d, nan=99)
                d = d + noise
                res[s].append((1 + (d < d[j]).sum(), len(cand)))
    out = []
    for s, L in res.items():
        R = np.array(L)
        out.append(f"{s}: top1 {(R[:,0]==1).mean():.1%} top5 {(R[:,0]<=5).mean():.1%} "
                   f"top10 {(R[:,0]<=10).mean():.1%}")
    R = np.array(res["gov_power"])
    print(f"  KvK {v} (n={len(R)}, uniform top5 {(5/R[:,1]).clip(max=1).mean():.1%}): " + " | ".join(out))
