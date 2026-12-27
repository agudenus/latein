#!/usr/bin/env python3
"""Score the forecast locked before the KvK 22 draw. Arg: folder with the saved forecast.json."""
import json,sys
import numpy as np,pandas as pd
F=json.load(open(sys.argv[1]+"/forecast.json"))["kingdoms"];m=pd.read_csv("data/matchups.csv")
x=m[(m.kvk==22)&(m.opponent!=0)].set_index("kingdom").opponent;P=json.load(open("data/pools_by_kvk.json"))["22"]
size={k:b-a for a,b in P for k in range(a,b+1)};R=[]
for k,o in x.items():
    f=F.get(str(k))
    if not f: continue
    t=[q[0] for q in f["top"]];p=dict((q[0],q[1]) for q in f["top"])
    R.append((k,t.index(o)+1 if o in t else 99,o in f["short"],len(f["short"]),size[k],p.get(o,np.nan),f["top"][0][1]))
R=pd.DataFrame(R,columns="k rank short n size p ptop".split())
def show(n,q): print(f"{n:14s} n={len(q)} top1 {(q['rank']<=1).mean():.1%} (stated {q.ptop.mean():.1%}, random {(1/q['size']).mean():.1%}) top5 {(q['rank']<=5).mean():.1%} top10 {(q['rank']<=10).mean():.1%} (random {(10/q['size']).clip(upper=1).mean():.1%}) top25 {(q['rank']<=25).mean():.1%} list {q.short.mean():.1%} of median {q.n.median():.0f} names")
show("all",R);show("K1-115",R[R.k<=115]);show("K116-1558",R[(R.k>115)&(R.k<=1558)]);show("K1559+",R[R.k>1558])
print("no forecast for",len(x)-len(R));print(R[R.k==14].to_string(index=False))
h=m[(m.kvk<22)&(m.opponent!=0)];s={(a,b):v for a,b,v in zip(h.kingdom,h.opponent,h.kvk)}
g=[22-s[(a,b)] for a,b in x.items() if a<b and (a,b) in s];print("rematches",len(g),"min gap",min(g))
