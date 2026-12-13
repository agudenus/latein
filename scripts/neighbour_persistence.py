#!/usr/bin/env python3
"""
Do kingdoms keep drawing opponents from the same small set of strength
neighbours?

If matchmaking sorts by a slowly changing score (power, Matchmaking Points),
a kingdom's opponent this KvK should be "close" to its opponent last KvK in
that hidden score. Without the score, proxy closeness by the two opponents
having met each other recently, or by both having faced the same third
kingdoms. Here: share of kingdom-KvKs where this opponent and last opponent
met each other within the previous 4 KvKs, against a within pool shuffle.
This uses no kingdom number distance, so it cannot revive the decay kernel.
"""
from collections import defaultdict
import json
import numpy as np
import pandas as pd

rng = np.random.default_rng(1)
m = pd.read_csv("data/matchups.csv")
m = m[m.opponent != 0]
pools = {int(k): v for k, v in json.load(open("data/pools_by_kvk.json")).items()}
opp = {(r.kvk, r.kingdom): r.opponent for r in m.itertuples()}
met = defaultdict(set)  # kingdom -> set of (kvk, opponent)
for r in m.itertuples():
    met[r.kingdom].add((r.kvk, r.opponent))


def met_recently(a, b, v):
    return any(o == b and v - 4 <= t < v for t, o in met[a])


hits = tests = 0
null = np.zeros(200)
for v in range(14, int(m.kvk.max()) + 1):
    x = m[m.kvk == v]
    for a, b in pools[v]:
        ks = x[x.kingdom.between(a, b)].kingdom.to_numpy()
        for k in ks:
            prev = opp.get((v - 1, k))
            if prev is None or prev not in set(ks):
                continue
            tests += 1
            hits += met_recently(opp[(v, k)], prev, v)
            cand = ks[(ks != k) & (ks != prev)]
            draws = rng.choice(cand, 200)
            null += [met_recently(d, prev, v) for d in draws]
print(f"kingdom-KvKs tested: {tests}")
print(f"this opponent met last opponent in previous 4 KvKs: {hits/tests:.1%}")
print(f"within pool random opponent: {null.mean()/tests:.1%} "
      f"(sd over shuffles {null.std()/tests:.2%})")
