#!/usr/bin/env python3
"""
Opponent probability model with a walk-forward backtest.

For KvK v, every kingdom i gets a probability for every possible opponent j,
built only from what was knowable before KvK v's matchmaking:

  P(j | i) proportional to  P(i and j share a pool) * K(i, j)

Pool part (shift rule). Unit edges are tracked walk forward: published merges
are removed on their effective date. Unpublished merges among young kingdoms
are not inferred, since guessing them made the backtest worse. An
edge's chance to be open at v depends on whether the edge one unit below was
open at v-1. Rates come from the 3 previous KvKs only, separately for old
kingdoms (published groups) and young ones. The bottom edge has a base rate.
P(same pool) is the product of open chances over the edges between i and j.

Within pool part K(i, j), three variants scored side by side:
  uniform : K = 1
  record  : Gaussian kernel on prior battle win rate difference
  power   : Gaussian kernel on log top 100 power difference (MightPulse)
Each of the three previous KvKs gets its own fitted width, and the prediction
blends them (weights 4:2:1, newest first), because tightness varies by KvK. Rematch
cooldown removes opponents met in the 2 previous KvKs. A small uniform floor
keeps every candidate possible.

LEAKAGE, stated plainly: power comes from a single current snapshot, so for
past KvKs it includes growth that happened after them. The power variant
therefore flatters itself on old KvKs; the uniform and record variants are
leak free. The roster of kingdoms taking part in KvK v is taken as known
(the game knows it at matchmaking).

Outputs (gitignored, data/model/):
  backtest.json   per KvK metrics, calibration bins, false positive rates
  history.json    per kingdom top candidates and the real opponent, KvK 16+
  forecast.json   next KvK forecast for every kingdom

Usage: python3 scripts/model.py [first_kvk_to_score]
"""
import glob
import json
import os
import sys
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache

import numpy as np
import pandas as pd

FIRST = int(sys.argv[1]) if len(sys.argv) > 1 else 8
TINY = 5
FLOOR = 0.02  # share of within pool weight spread uniformly
OUT = os.environ.get("MODEL_OUT", "data/model")
os.makedirs(OUT, exist_ok=True)

m = pd.read_csv("data/matchups.csv")
P = {int(k): v for k, v in json.load(open("data/pools_by_kvk.json")).items()}
AL = json.load(open("data/groups.json"))["alignments"]
snaps = sorted(glob.glob("data/mightpulse/kingdoms_*.csv"))
POW = pd.read_csv(snaps[-1]).set_index("kid").gov_power if snaps else pd.Series(dtype=float)
LAST = max(P)


def kdate(v):
    return (date(2025, 5, 24) + timedelta(days=28 * (v - 1))).isoformat()


def cuts(v):
    """Walls between real pools. A few neighbours pairing among themselves (tiny
    pool) are skipped, so the wall next to them still counts."""
    big = [q for q in P[v] if q[1] - q[0] + 1 >= TINY]
    return {b for (_, b), _ in zip(big[:-1], big[1:])}


def merged_by(v):
    out = set()
    for a in AL:
        if a["effective"] <= kdate(v):
            out |= {blk[1] for blk in a["merged"][:-1]}
    return out


def frontier(v):
    """Highest kingdom covered by a published group in force at KvK v."""
    return max([x["merged"][-1][1] for x in AL if x["effective"] <= kdate(v)], default=0)


def unit_edges(v):
    """Unit edges in force for KvK v, from cuts of v-1..v-3 (known before v)."""
    seen = set()
    for w in range(max(min(P), v - 3), v):
        seen |= cuts(w)
    return sorted(seen - merged_by(v))


EDGES = {v: unit_edges(v) for v in range(min(P) + 1, LAST + 2)}


# ---- learn shift transition rates walk-forward -------------------------------
def key(v, E, k):
    if k == 0:
        return "bottom"
    return ("old" if E[k] <= frontier(v) else "young",
            "open" if E[k - 1] not in cuts(v - 1) else "cut")


TRANS = {v: [(key(v, EDGES[v], k), e not in cuts(v)) for k, e in enumerate(EDGES[v])]
         for v in range(min(P) + 3, LAST + 1)}
KEYS = ["bottom"] + [(a, b) for a in ("old", "young") for b in ("open", "cut")]


def rates(v):
    c = {k: [.5, 1.] for k in KEYS}  # Beta(1/2, 1/2) prior
    for w in range(min(P) + 3, v):
        for k, opened in TRANS[w]:
            if k == "bottom" or w >= v - 3:
                c[k][0] += opened
                c[k][1] += 1
    return {k: float(n / d) for k, (n, d) in c.items()}


def edge_probs(v):
    """Open probability for each unit edge at KvK v, from earlier KvKs only."""
    r, E = rates(v), EDGES[v]
    return {e: r[key(v, E, k)] for k, e in enumerate(E)}, r


# ---- within pool features -----------------------------------------------------
wins, games, WR = defaultdict(int), defaultdict(int), {}
OPP = defaultdict(dict)
for v in sorted(m.kvk.unique()):
    x = m[m.kvk == v]
    for k in x.kingdom:
        WR[(v, k)] = (wins[k] + 1) / (games[k] + 2)
    for r in x.itertuples():
        OPP[r.kingdom][v] = r.opponent
        if r.opponent and r.battle in ("W", "L"):  # unplayed battles do not count
            games[r.kingdom] += 1
            wins[r.kingdom] += r.battle == "W"


def roster(v):
    return np.array(sorted(m[m.kvk == v].kingdom)) if v <= LAST else \
        np.array(sorted(set(m[m.kvk == LAST].kingdom)))


@lru_cache(maxsize=4)
def pool_matrix(v):
    """P(i and j share a pool) for the sorted roster."""
    ks = roster(v)
    probs, r = edge_probs(v)
    # gap n lies between ks[n] and ks[n+1]; open chance of every edge inside it
    logp = np.zeros(len(ks) - 1)
    E = np.array(sorted(probs))
    for n in range(len(ks) - 1):
        inside = E[(E >= ks[n]) & (E < ks[n + 1])]
        for e in inside:
            logp[n] += np.log(max(probs[e], 1e-6))
        if ks[n] < (E.max() if len(E) else 0) and len(inside) == 0:
            pass  # interior gap, always shared
    top_prev = max(b for a, b in P[v - 1])
    # kingdoms above last KvK's roster arrive as one batch: a single possible
    # split where the batch meets the roster, none between the newcomers
    for n in range(len(ks) - 1):
        if ks[n] <= top_prev < ks[n + 1]:
            logp[n] += np.log(r[("young", "cut")])
    C = np.r_[0, np.cumsum(logp)]
    return np.exp(-np.abs(C[:, None] - C[None, :])), r


def kernel(feat, sigma):
    d = feat[:, None] - feat[None, :]
    return np.exp(-0.5 * (d / sigma) ** 2)


def features(v, ks, kind):
    if kind == "record":
        return np.array([WR.get((v, k), WR.get((v - 1, k), 0.5)) for k in ks])
    if kind == "power":
        f = np.log(POW.reindex(ks).to_numpy(dtype=float))
        return np.where(np.isnan(f), np.nanmedian(f), f)
    return None


def predict(v, kind, widths):
    """widths: list of (weight, sigma), or None for the uniform model."""
    ks = roster(v)
    S, r = pool_matrix(v)
    idx = {k: n for n, k in enumerate(ks)}
    S = S.copy()
    np.fill_diagonal(S, 0)
    for n, k in enumerate(ks):  # rematch cooldown, 2 previous KvKs
        for w in (v - 1, v - 2):
            o = OPP[k].get(w)
            if o in idx:
                S[n, idx[o]] = 0
    if kind == "uniform":
        return ks, S / S.sum(1, keepdims=True), r
    f, M = features(v, ks, kind), 0
    for weight, sigma in widths:
        W = S * ((1 - FLOOR) * kernel(f, sigma) + FLOOR)
        M = M + weight * W / W.sum(1, keepdims=True)
    return ks, M, r


def truth(v, ks):
    idx = {k: n for n, k in enumerate(ks)}
    x = m[(m.kvk == v) & (m.opponent != 0)]
    return [(idx[a], idx[b]) for a, b in zip(x.kingdom, x.opponent) if a in idx and b in idx]


SIGMAS = {"record": [0.05, 0.1, 0.2, 0.4], "power": [0.05, 0.075, 0.1, 0.13, 0.18, 0.25, 0.35, 0.6, 1.0]}


@lru_cache(maxsize=None)
def best_sigma(w, kind):
    """Width that fits KvK w best, given its walk forward pool forecast."""
    def ll(s):
        ks, M, _ = predict(w, kind, [(1, s)])
        i, j = np.array(truth(w, ks)).T
        return np.log(np.maximum(M[i, j], 1e-12)).sum()
    return max(SIGMAS[kind], key=ll)


def fit_widths(v, kind):
    if kind == "uniform":
        return None
    past = [w for w in (v - 1, v - 2, v - 3) if w >= min(P) + 3]
    ww = np.array([4., 2., 1.][:len(past)])
    return [(float(a), best_sigma(w, kind)) for a, w in zip(ww / ww.sum(), past)]


def shortlist(row, share=.5):
    """Smallest set of candidates holding `share` of the probability."""
    o = np.argsort(-row)
    return o[:int(np.searchsorted(np.cumsum(row[o]), share)) + 1]


BINS = [0, .001, .002, .004, .006, .008, .01, .0125, .015, .02, .03, 1.0001]
results, history = {}, {}
for v in range(FIRST, LAST + 1):
    results[v] = {}
    for kind in ("uniform", "record", "power"):
        if kind == "power" and POW.empty:
            continue
        s = fit_widths(v, kind)
        ks, M, r = predict(v, kind, s)
        T = truth(v, ks)
        rows = np.array([i for i, _ in T])
        cols = np.array([j for _, j in T])
        p_true = M[rows, cols]
        # ties: many candidates can share a probability (uniform kernel), so count
        # strictly greater ones and spread the tie group evenly (expected top-k hit)
        greater = (M[rows] > p_true[:, None] * (1 + 1e-9)).sum(1)
        equal = (np.abs(M[rows] - p_true[:, None]) <= p_true[:, None] * 1e-9).sum(1)
        ranks = greater + (equal + 1) / 2
        topk = {k: float(np.clip((k - greater) / equal, 0, 1).mean()) for k in (1, 5, 10)}
        sl = [shortlist(M[i]) for i in rows]
        short = dict(size=float(np.median([len(x) for x in sl])),
                     hit=float(np.mean([j in x for x, j in zip(sl, cols)])))
        # calibration and false positives over every (i, j) candidate pair
        hit = np.zeros_like(M, dtype=bool)
        hit[rows, cols] = True
        cal = []
        for lo, hi in zip(BINS[:-1], BINS[1:]):
            sel = (M[rows] >= lo) & (M[rows] < hi)
            n = int(sel.sum())
            cal.append(dict(lo=lo, hi=min(hi, 1), n=n,
                            mean_p=float(M[rows][sel].mean()) if n else None,
                            hit_rate=float(hit[rows][sel].mean()) if n else None))
        fp = {}
        for th in (0.005, 0.0075, 0.01, 0.015, 0.02):
            sel = M[rows] >= th
            n = int(sel.sum())
            fp[str(th)] = dict(flagged=n, false_pos=int(n - hit[rows][sel].sum()),
                               fp_rate=float(1 - hit[rows][sel].mean()) if n else None)
        results[v][kind] = dict(
            sigma=s, n=len(T), rates={str(k): x for k, x in r.items()}, shortlist50=short,
            logloss=float(-np.log(np.maximum(p_true, 1e-12)).mean()),
            mean_p_true=float(p_true.mean()),
            top1=topk[1], top5=topk[5], top10=topk[10],
            uniform_top5=float(np.mean([min(1, 5 / max(1, (M[i] > 0).sum())) for i in rows])),
            calibration=cal, false_positives=fp)
        if kind == "power" and v >= 16:
            hv = {}
            for (i, j), pt, rk in zip(T, p_true, ranks):
                top = np.argsort(-M[i])[:10]
                hv[int(ks[i])] = dict(actual=int(ks[j]), p_actual=round(float(pt), 4),
                                      rank=float(rk),
                                      top=[[int(ks[t]), round(float(M[i, t]), 4)] for t in top])
            history[v] = hv
    line = " | ".join(f"{k}: ll {d['logloss']:.2f} top1 {d['top1']:.1%} top5 {d['top5']:.1%} "
                      f"top10 {d['top10']:.1%} list50 {d['shortlist50']['size']:.0f}/{d['shortlist50']['hit']:.0%}"
                      for k, d in results[v].items())
    print(f"KvK {v:2d} n={results[v]['uniform']['n']}: {line}", flush=True)

# ---- forecast for the next KvK --------------------------------------------
v = LAST + 1
forecast = {}
kind = "power" if not POW.empty else "record"
s = fit_widths(v, kind)
ks, M, r = predict(v, kind, s)
S, _ = pool_matrix(v)
for n, k in enumerate(ks):
    top = np.argsort(-M[n])[:25]
    forecast[int(k)] = dict(
        top=[[int(ks[t]), round(float(M[n, t]), 4), round(float(S[n, t]), 3)] for t in top],
        short=[int(x) for x in ks[shortlist(M[n])]],
        cooldown=[int(OPP[k][w]) for w in (v - 1, v - 2) if OPP[k].get(w)],
        power=None if np.isnan(POW.get(k, np.nan)) else float(POW.get(k)))
json.dump(dict(kvk=v, model=kind, sigma=s, rates={str(k): x for k, x in r.items()}, snapshot=snaps[-1] if snaps else None,
               kingdoms=forecast), open(f"{OUT}/forecast.json", "w"))
json.dump({str(k): v for k, v in results.items()}, open(f"{OUT}/backtest.json", "w"), indent=1)
json.dump({str(k): v for k, v in history.items()}, open(f"{OUT}/history.json", "w"))
print(f"forecast KvK {v}: {len(forecast)} kingdoms, model {kind}, sigma {s}, rates {r}")
