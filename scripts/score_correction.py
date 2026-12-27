#!/usr/bin/env python3
"""KvK 21: is the slack real, or blur from power lost and rebuilt after the battle?
Correct log power by components fitted on half the pairs, rank opponents for the other half
(true pools given). Post = known only after the battle, pre = knowable before the draw."""
import json,glob,re,sys
import numpy as np,pandas as pd
src=open("scripts/score_components.py").read().split("def cv(")[0];exec(src)
S=[pd.read_csv(f).set_index("kid") for f in sorted(glob.glob("data/mightpulse/kingdoms_*.csv"))]
def run(v,sn):
    lp=np.log(S[sn].gov_power);F=feats(v)
    F["gain7"]=S[0].power_gain_7d/S[0].power;F["gain7_late"]=S[-1].power_gain_7d/S[-1].power
    F["growth_13d"]=np.log(S[-1].gov_power/S[0].gov_power);F["troopshare"]=np.log(S[sn].troop_power/S[sn].gov_power)
    r=m[m.kvk==v].set_index("kingdom");F["won_this"]=r.w
    c0=F.columns;x=r.opponent;pools=[]
    for a,b in P[str(v)]:
        ks=[k for k in range(a,b+1) if k in F.index and k in lp.index and x.get(k,0) in F.index and x.get(k,0) in lp.index]
        q=F.loc[ks].fillna(F.loc[ks].median())
        if len(ks)<40: continue
        z=lp[ks].values;t=(z-z.mean())/z.std();A=np.c_[np.ones(len(z)),t,t**2,t**3]
        X=q.values;X=X-A@np.linalg.lstsq(A,X,rcond=None)[0];ix={k:i for i,k in enumerate(ks)}
        T=[(ix[k],ix[x[k]]) for k in ks if k<x[k] and x[k] in ix];pools.append((z,X,T))
    dy=np.concatenate([[z[i]-z[j] for i,j in T] for z,X,T in pools]);DX=np.concatenate([[X[i]-X[j] for i,j in T] for z,X,T in pools])
    sd=DX.std(0)+1e-12
    print(f"KvK {v} snapshot {sn}: r with pair power gap:",", ".join(f"{c} {np.corrcoef(DX[:,list(c0).index(c)],dy)[0,1]:+.2f}" for c in("won_this","gain7","gain7_late","growth_13d","troopshare","wins")))
    sets={"power only":[],"pre: record":["wins","winrate","last3","last_win","last_prep","last_opp_gap","preprate"],
      "pre: record+mystic":["wins","winrate","last3","last_win","last_prep","last_opp_gap","preprate","mystic_trial"],
      "post: battle+rebuild":["won_this","gain7","growth_13d","troopshare"],"everything":list(c0)}
    rg=np.random.default_rng(3);folds=[rg.integers(0,2,len(dy)) for _ in range(5)]
    for nm,cs in sets.items():
        I=[list(c0).index(c) for c in cs];rk=[];gp=[]
        for f in folds:
            for h in (0,1):
                b=np.zeros(0)
                if I:
                    A=DX[f!=h][:,I]/sd[I];b=np.linalg.solve(A.T@A+3*np.eye(len(I)),A.T@dy[f!=h])
                n=0
                for z,X,T in pools:
                    q=z-(X[:,I]/sd[I])@b if I else z
                    for i,j in T:
                        if f[n]==h:
                            for a,c in((i,j),(j,i)):
                                d=abs(q-q[a]);d[a]=9e9;rk.append((d<d[c]).sum());gp.append(d[c])
                        n+=1
        rk=np.array(rk);print(f"   {nm:22s} top1 {np.mean(rk<1):.1%} top5 {np.mean(rk<5):.1%} top10 {np.mean(rk<10):.1%} median rank {np.median(rk)+1:.0f} gap {np.median(gp):.3f}")
for v,sn in [tuple(map(int,a.split(','))) for a in sys.argv[1:]] or [(22,-1),(21,0)]: run(v,sn)
