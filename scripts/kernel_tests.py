#!/usr/bin/env python3
"""Compare power kernel shapes inside the TRUE pools (leaky, KvK 19 to 21).
Fit width on one KvK, score on the next."""
import json, glob
import numpy as np, pandas as pd
m=pd.read_csv("data/matchups.csv");P=json.load(open("data/pools_by_kvk.json"))
s=pd.read_csv(sorted(glob.glob("data/mightpulse/kingdoms_*.csv"))[0]).set_index("kid").gov_power
def data(v):
    x=m[m.kvk==v].set_index("kingdom").opponent
    for a,b in P[str(v)]:
        ks=[k for k in range(a,b+1) if k in x.index and k in s.index]
        ix={k:i for i,k in enumerate(ks)}; T=[(ix[k],ix[x[k]]) for k in ks if x[k] in ix]
        if len(T)<20: continue
        l=np.log(s[ks].values); yield l,np.array(T)
SH={"gauss":lambda d,w:np.exp(-.5*(d/w)**2),"laplace":lambda d,w:np.exp(-d/w),
    "cauchy":lambda d,w:1/(1+(d/w)**2),"t4":lambda d,w:(1+(d/w)**2/4)**-2.5}
SC={"abs":lambda l:l,"sd":lambda l:(l-l.mean())/l.std(),"rank":lambda l:l.argsort().argsort()/len(l)}
G=np.geomspace(.02,2,24)
def ev(v,sh,sc,w):
    L=[];H=[]
    for l,T in D[v]:
        z=SC[sc](l);K=.98*SH[sh](abs(z[:,None]-z),w)+.02;np.fill_diagonal(K,0);K/=K.sum(1,keepdims=True)
        p=K[T[:,0],T[:,1]];L+=list(np.log(p));H+=list((K[T[:,0]]>p[:,None]).sum(1)<10)
    return np.mean(L),np.mean(H)
D={v:list(data(v)) for v in(19,20,21)}
for sh in SH:
    for sc in SC:
        b={v:max(G,key=lambda w:ev(v,sh,sc,w)[0]) for v in D}
        print(sh,sc,"widths",{v:round(b[v],3) for v in b},"| 21 with w from 20: ll %.3f top10 %.3f"%ev(21,sh,sc,b[20]),"| own w: ll %.3f"%ev(21,sh,sc,b[21])[0],"| 20 own %.3f"%ev(20,sh,sc,b[20])[0])
