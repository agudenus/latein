#!/usr/bin/env python3
"""
Normalise data/kingshotnet/matches.json into data/matchups.csv, the same
kingdom-side format the analysis scripts read:

  kvk,date,kingdom,opponent,prep,battle     (opponent 0 = bye)

prep is W/L from prep_winner, battle is W/L from castle_winner, B for a bye,
blank while a result is unknown. date is the season date (KvK n =
2025-05-24 + 28(n-1), checked). A kingdom listed twice in one season is
reported and its duplicate rows dropped.
"""
import json
from datetime import date, timedelta
import pandas as pd

rows = json.load(open("data/kingshotnet/matches.json"))
side = []
for r in rows:
    v, a, b = r["season_id"], r["kingdom_a"], r["kingdom_b"]
    d = (date(2025, 5, 24) + timedelta(days=28 * (v - 1))).isoformat()
    assert r["season_date"][:10] == d, r
    for k, o in ((a, b), (b, a)):
        if k == -1:
            continue
        o = 0 if o == -1 else o
        res = lambda w: "B" if o == 0 else ("" if w is None else "W" if w == k else "L")
        side.append(dict(kvk=v, date=d, kingdom=k, opponent=o,
                         prep=res(r["prep_winner"]), battle=res(r["castle_winner"]),
                         kvk_id=r["kvk_id"]))
m = pd.DataFrame(side)
dup = m[m.duplicated(["kvk", "kingdom"], keep=False)].sort_values(["kvk", "kingdom"])
print(f"{len(rows)} matches -> {len(m)} kingdom rows, KvK {m.kvk.min()} to {m.kvk.max()}, "
      f"{m.kingdom.nunique()} kingdoms, {(m.opponent == 0).sum()} byes")
print(f"kingdoms listed twice in a season: {dup[['kvk','kingdom']].drop_duplicates().shape[0]}")
if len(dup):
    print(dup.head(12).to_string(index=False))
m = m.drop_duplicates(["kvk", "kingdom"]).drop(columns="kvk_id")
pairs = set(zip(m.kvk, m.kingdom, m.opponent))
one = sum((v, o, k) not in pairs for v, k, o in pairs if o)
print(f"one sided after dedupe: {one}, missing battle results: {(m.battle == '').sum()}")
print(m.groupby("kvk").size().to_string())
m.sort_values(["kvk", "kingdom"]).to_csv("data/matchups.csv", index=False)
