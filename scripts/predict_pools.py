#!/usr/bin/env python3
"""
Pool rotation rule on the old units, and the KvK 22 pool prediction.

Units K1 to K1558 as they stand since 2026-09-23: the published groups plus
the unpublished ranges 116-235, 418-587, 928-1086. Edges sit after each
unit. Each KvK's state string shows o = open (pooled with the next unit),
| = cut. Rule: next KvK's string = this KvK's string shifted up one edge,
with an unknown new state entering at the bottom edge (after K115).

Writes predictions/kvk22_pools.json.
"""
import json
from datetime import date

P = {int(k): v for k, v in json.load(open("data/pools_by_kvk.json")).items()}
UNITS = [(1, 115), (116, 235), (236, 417), (418, 587), (588, 758), (759, 927),
         (928, 1086), (1087, 1221), (1222, 1331), (1332, 1426), (1427, 1558)]
EDGES = [b for a, b in UNITS]          # last edge 1558 = border to the young region


def state(v):
    cut = {b for a, b in P[v]}
    return [e not in cut for e in EDGES]


s = lambda st: "".join("o" if x else "|" for x in st)
print("edge after:", " ".join(str(e) for e in EDGES))
for v in range(15, max(P) + 1):
    print(f"KvK {v}: {s(state(v))}")

hits = n = 0
misses = []
for v in range(16, max(P) + 1):
    prev, cur = state(v - 1), state(v)
    for k in range(1, len(EDGES)):
        n += 1
        if prev[k - 1] == cur[k]:
            hits += 1
        else:
            misses.append(f"KvK {v} edge {EDGES[k]}")
print(f"\nshift rule, KvK 16 to {max(P)}: {hits}/{n} edges correct, misses: {misses}")
print("(KvK 17 edge 927: the 2026-07-29 merge of 759-846 with 847-927 removed the")
print(" finer edge 846 the open state had shifted onto, so 927 inherited a cut)")

last = state(max(P))
nxt = [None] + last[:-1]
bottom = [state(v)[0] for v in range(15, max(P) + 1)]


def pools(st):
    out, start = [], UNITS[0][0]
    for (a, b), open_ in zip(UNITS, st):
        if not open_:
            out.append([start, b])
            start = b + 1
    return out


case_open = pools([True] + nxt[1:])
case_cut = pools([False] + nxt[1:])
v = max(P) + 1
print(f"\nKvK {v} prediction (bottom edge after K115 unknown, open {sum(bottom)}/{len(bottom)} since KvK 15):")
print("  if open:", case_open)
print("  if cut :", case_cut)
print("  last edge (1558) predicted", "open" if nxt[-1] else "cut",
      "so K1427 to K1558 does not join the young region" if not nxt[-1] else "")
json.dump({"kvk": v, "registered": date.today().isoformat(), "units": UNITS,
           "bottom_edge_open_rate": f"{sum(bottom)}/{len(bottom)}",
           "pools_if_bottom_open": case_open, "pools_if_bottom_cut": case_cut,
           "certain_cuts_after": [e for e, o in zip(EDGES[1:], nxt[1:]) if not o],
           "certain_open_after": [e for e, o in zip(EDGES[1:], nxt[1:]) if o]},
          open(f"predictions/kvk{v}_pools.json", "w"), indent=1)
