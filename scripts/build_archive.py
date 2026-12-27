#!/usr/bin/env python3
"""Archive for pattern spotting, written to data/archive/ (GITIGNORED, stored privately
as files of the Kingdom Draw artifact). Rerun after every snapshot or match pull.

power_history.csv  every kingdom in every MightPulse snapshot
matches.csv        every match of every kingdom, both sides, with results
pool_power.json    compact power table for the page
kvk<N>_pairs.csv   from KvK 22 on: each pair with pre-draw power, ranks, record, pool"""
import glob,json,os
import numpy as np,pandas as pd
O="data/archive";os.makedirs(O,exist_ok=True)
fs=sorted(glob.glob("data/mightpulse/kingdoms_*.csv"))
A=pd.concat([pd.read_csv(f) for f in fs]);A.to_csv(f"{O}/power_history.csv",index=False)
m=pd.read_csv("data/matchups.csv").sort_values(["kvk","kingdom"]);m.to_csv(f"{O}/matches.csv",index=False)
W=A.pivot(index="kid",columns="snapshot_utc",values="gov_power").sort_index()
g=m[(m.opponent!=0)&m.battle.isin(["W","L"])].groupby("kingdom");wins=g.battle.apply(lambda t:int((t=="W").sum()));games=g.size()
last=m[m.kvk==m.kvk.max()].set_index("kingdom").opponent
json.dump(dict(snapshots=list(W.columns),last_kvk=int(m.kvk.max()),rows=[[int(k)]+[None if np.isnan(v) else round(v/1e9,2) for v in r]+[int(wins.get(k,0)),int(games.get(k,0)-wins.get(k,0)),int(last.get(k,0))] for k,r in zip(W.index,W.values)]),open(f"{O}/pool_power.json","w"),separators=(",",":"))
P=json.load(open("data/pools_by_kvk.json"))
for v in sorted(m.kvk.unique()):
    if v<22: continue
    day=pd.Timestamp("2025-05-24")+pd.Timedelta(days=28*(int(v)-1)-6)
    pre=[c for c in W.columns if pd.Timestamp(c[:10])<=day]
    if not pre: print("no pre-draw snapshot for KvK",v);continue
    p=W[pre[-1]];x=m[(m.kvk==v)&(m.opponent!=0)&(m.kingdom<m.opponent)].copy();h=m[(m.kvk<v)&(m.opponent!=0)].groupby("kingdom").battle.agg(lambda t:(t=="W").mean())
    pool={k:f"K{a}-{b}" for a,b in P.get(str(v),[]) for k in range(a,b+1)};R=p.groupby(p.index.map(lambda k:pool.get(k,"?"))).rank(ascending=False)
    x["pool"]=x.kingdom.map(pool);x["snapshot"]=pre[-1]
    for s,c in(("a","kingdom"),("b","opponent")):
        x["power_"+s]=x[c].map(p);x["pool_rank_"+s]=x[c].map(R);x["winrate_"+s]=x[c].map(h).round(3)
    x["log_gap"]=(np.log(x.power_a)-np.log(x.power_b)).round(4);x["rank_gap"]=(x.pool_rank_a-x.pool_rank_b).abs()
    x.to_csv(f"{O}/kvk{v}_pairs.csv",index=False);print("KvK",v,len(x),"pairs saved, snapshot",pre[-1])
w=W.loc[1:587].dropna();n=W.columns[-1];r=w[n].rank(ascending=False)
q=pd.DataFrame({"kingdom":w.index,"unit":pd.cut(w.index,[0,115,235,417,587],labels=["K1-115","K116-235","K236-417","K418-587"]),**{f"top100_power_bn_{c}":(w[c]/1e9).round(2).values for c in w},"rank_K1_587":r.astype(int).values})
q["rank_in_unit"]=q.groupby("unit",observed=True)[f"top100_power_bn_{n}"].rank(ascending=False).astype(int)
q.sort_values("rank_K1_587").to_csv(f"{O}/k14_pool_power_{n[:10]}.csv",index=False)
print(len(A),"power rows,",len(m),"match rows,",len(q),"pool kingdoms; K14:",q[q.kingdom==14].iloc[0].to_dict())
