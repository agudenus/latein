#!/usr/bin/env python3
"""
Pool rotation rule: the shift register.

Units are blocks of consecutive kingdom numbers (launch cohorts). Between two
adjacent units is an edge, OPEN (same pool this KvK) or CLOSED (a cut).

Rule under test: from one KvK to the next, the whole open/closed pattern
moves UP by one unit. Edge k in KvK v+1 takes the state edge k-1 had in KvK
v. A fresh state enters at the bottom edge. Published merges then delete
the merged edge (its two units are pooled for good).

Units at KvK v: every cut seen in KvK v-WIN..v+WIN, minus edges interior to
a published group in force at that date. Cuts that only bound pools of
fewer than 5 kingdoms (bye or inactive artefacts) are ignored.

Usage: python3 scripts/pool_shift.py [WIN] [MAX_KINGDOM]

Exploratory. Inferring units from a window of cuts is unreliable before
KvK 17 and in the young region, because unpublished merges change the units.
The clean result on the known old units is scripts/predict_pools.py.
"""
import json
import sys
import pandas as pd

P = {int(k): v for k, v in json.load(open("data/pools_by_kvk.json")).items()}
AL = json.load(open("data/groups.json"))["alignments"]
WIN = int(sys.argv[1]) if len(sys.argv) > 1 else 3
MAXK = int(sys.argv[2]) if len(sys.argv) > 2 else 1558
KVK1 = pd.Timestamp("2025-05-24")


def date(v):
    return (KVK1 + pd.Timedelta(days=28 * (v - 1))).strftime("%Y-%m-%d")


def cuts(v):
    p, out = P[v], set()
    for i, (a, b) in enumerate(p[:-1]):
        c, d = p[i + 1]
        if b - a + 1 >= 5 and d - c + 1 >= 5:
            out.add(b)
    return {c for c in out if c < MAXK}


def merged_interior(v):
    """Edges inside a published group already in force at KvK v."""
    out = set()
    for a in AL:
        if a["effective"] <= date(v):
            out |= {b[1] for b in a["merged"][:-1]}
    return out


def units(v):
    lo, hi = max(min(P), v - WIN), min(max(P), v + WIN)
    seen = set().union(*(cuts(w) for w in range(lo, hi + 1)))
    top = max(b for a, b in P[v])
    return sorted(e for e in seen - merged_interior(v) if e < top)


rows = []
for v in range(10, max(P)):
    E = units(v)
    c0, c1 = cuts(v), cuts(v + 1)
    gone = merged_interior(v + 1)
    state = {e: e not in c0 for e in E}           # True = open
    shifted = {E[k]: state[E[k - 1]] for k in range(1, len(E))}
    for e, pred in shifted.items():
        if e in gone:                             # merged away, no longer an edge
            continue
        rows.append(dict(kvk=v + 1, edge=e, pred=pred, real=e not in c1))
R = pd.DataFrame(rows)
R["hit"] = R.pred == R.real
print(f"WIN={WIN}, kingdoms <= {MAXK}: {len(R)} edges, shift rule {R.hit.mean():.1%}, "
      f"always closed {(~R.real).mean():.1%}")
print(R.groupby("kvk").hit.agg(lambda s: f"{s.sum()}/{len(s)}").to_string())
miss = R[~R.hit]
print("misses:", "; ".join(f"KvK{r.kvk}@{r.edge}" for r in miss.itertuples()))
