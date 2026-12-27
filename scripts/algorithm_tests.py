#!/usr/bin/env python3
"""Simulate simple matchmaking algorithms on the KvK 22 (or argv) pools and compare with the
real draw. KvK 22 power was saved before the draw. KvK 21 uses a later snapshot (13 Dec).

noise : sort by log power + noise, pair neighbours (hidden score or fuzzy power)
knear : take kingdoms in random order, draw at random among the K share nearest free ones
band  : random order, draw at random among free ones within +-w log power, else nearest
strong: like knear, but strongest first
block : cut the ranking into equal brackets, pair at random inside each
Each has one free parameter, fitted on the gap distribution. Fit error is the mean
absolute quantile difference (in % of pool). Then unfitted checks: gap by strength."""
import json, glob, sys
import numpy as np, pandas as pd
rng=np.random.default_rng(1)
V=int(sys.argv[1]) if len(sys.argv)>1 else 22; SN=-1 if V==22 else 0  # snapshot nearest the draw
m=pd.read_csv("data/matchups.csv");P=json.load(open("data/pools_by_kvk.json"))
s=pd.read_csv(sorted(glob.glob("data/mightpulse/kingdoms_*.csv"))[SN]).set_index("kid").gov_power
x=m[m.kvk==V].set_index("kingdom").opponent
pools=[]
for a,b in P[str(V)]:
    ks=[k for k in range(a,b+1) if k in x.index and x[k]!=0 and k in s.index and x[k] in s.index]
    if len(ks)<50: continue
    ks=sorted(ks,key=lambda k:s[k]); ix={k:i for i,k in enumerate(ks)}
    pools.append((np.log(s[ks].values),[(ix[k],ix[x[k]]) for k in ks if k<x[k]]))
def seq(l,order,pick):
    free=np.ones(len(l),bool);out=[]
    for i in order:
        if not free[i]: continue
        free[i]=False;c=np.where(free)[0]
        if len(c)==0: break
        j=pick(l,i,c);free[j]=False;out.append((i,j))
    return out
def noise(l,w):
    o=np.argsort(l+rng.normal(0,w,len(l)));return list(zip(o[::2],o[1::2]))
def near(l,i,c,w):
    k=max(1,int(round(w*len(l))));return rng.choice(c[np.argsort(abs(c-i))[:k]])
def bandp(l,i,c,w):
    d=abs(l[c]-l[i]);q=c[d<=w];return rng.choice(q) if len(q) else c[d.argmin()]
def block(l,w):
    k=max(2,int(w*len(l))//2*2);out=[]
    for a in range(0,len(l),k):
        o=rng.permutation(np.arange(a,min(a+k,len(l))));out+=list(zip(o[::2],o[1::2]))
    return out
A={"noise":(noise,[.01,.015,.02,.025,.03,.04,.05,.07,.1,.13,.17]),
 "knear":(lambda l,w:seq(l,rng.permutation(len(l)),lambda l,i,c:near(l,i,c,w)),[.03,.06,.1,.15,.2,.25,.3,.4]),
 "band":(lambda l,w:seq(l,rng.permutation(len(l)),lambda l,i,c:bandp(l,i,c,w)),[.03,.05,.08,.12,.16,.2,.25,.32]),
 "strong":(lambda l,w:seq(l,range(len(l)-1,-1,-1),lambda l,i,c:near(l,i,c,w)),[.05,.08,.1,.15,.2,.3]),
 "block":(block,[.03,.06,.1,.15,.2,.25,.33,.5])}
Q=np.arange(5,100,5)
def stats(draws):
    g=[];pos=[];dl=[]
    for (l,_),d in zip(pools,draws):
        n=len(l)
        for i,j in d: g.append(abs(i-j)/n);pos.append((i+j)/2/n);dl.append(abs(l[i]-l[j]))
    g,pos,dl=map(np.array,(g,pos,dl))
    return np.percentile(g,Q)*100,np.percentile(dl,Q),[np.median(g[(pos>=a)&(pos<a+.2)])*100 for a in np.arange(0,1,.2)],[np.median(dl[(pos>=a)&(pos<a+.2)]) for a in np.arange(0,1,.2)]
R=stats([d for _,d in pools]);f=lambda v,k=1:" ".join(f"{t:.{k}f}" for t in v)
print("pairs",sum(len(d) for _,d in pools)," columns: weakest fifth ... strongest fifth")
print(f"REAL    gap%% 10/50/90 {f(R[0][[1,9,17]])} | rank gap by strength {f(R[2])} | log gap by strength {f(R[3],3)}")
for nm,(fn,W) in A.items():
    best=None
    for w in W:
        S=[stats([fn(l,w) for l,_ in pools]) for _ in range(12)]
        S=[np.mean([q[i] for q in S],0) for i in range(4)]
        e=abs(S[0]-R[0]).mean()
        if best is None or e<best[0]: best=(e,w,S)
    e,w,S=best
    print(f"{nm:7s} w={w} err {e:.2f} | gap%% {f(S[0][[1,9,17]])} | {f(S[2])} | {f(S[3],3)}")
S=[stats([noise(l,A['noise'][1][3]) for l,_ in pools])[0] for _ in range(30)]
print("sampling error of one draw vs its own mean: %.2f"%np.mean([abs(q-np.mean(S,0)).mean() for q in S]))
