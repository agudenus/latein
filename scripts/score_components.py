#!/usr/bin/env python3
"""If neighbours in a hidden score are paired, log power + sum(b*x) must be nearly
equal inside each pair. So a component x with a real bonus shows a NEGATIVE relation between
the pair's difference in x and its difference in log power. Each x is first made
independent of power within the pool (quadratic fit), else anything that tracks
power correlates trivially. 5-fold CV R2 = share of the hidden part explained."""
import json, glob
import numpy as np, pandas as pd
rng=np.random.default_rng(0)
m=pd.read_csv("data/matchups.csv");s=pd.read_csv(sorted(glob.glob("data/mightpulse/kingdoms_*.csv"))[0]).set_index("kid")
P=json.load(open("data/pools_by_kvk.json"))
lp=np.log(s.gov_power); m["w"]=(m.battle=="W")*1.; m["p"]=(m.prep=="W")*1.
m["opw"]=m.opponent.map(lp)-m.kingdom.map(lp)
def feats(v):
    h=m[(m.kvk<v)&(m.opponent!=0)].sort_values("kvk");g=h.groupby("kingdom");l=h[h.kvk==v-1].set_index("kingdom")
    F=pd.DataFrame({"winrate":g.w.mean(),"wins":g.w.sum(),"games":g.w.size(),"last3":g.w.apply(lambda t:t.tail(3).mean()),
      "preprate":g.p.mean(),"last_win":l.w,"last_prep":l.p,"last_opp_gap":l.opw})
    F["both_last"]=F.last_win*F.last_prep
    for c in ("troop_power","mystic_trial","kills","power","alliance_power","active_players","active_7d","power_gain_7d","tc_pushers_7d","player_count"):
        F[c]=np.log(s[c].clip(lower=1)).reindex(F.index)
    F["kid"]=F.index/1000.
    return F
def cv(X,y):
    f=rng.integers(0,5,len(y));p=np.zeros(len(y))
    for k in range(5):
        a=f!=k;A=X[a];b=np.linalg.solve(A.T@A+1.*np.eye(X.shape[1]),A.T@y[a]);p[~a]=X[~a]@b
    return 1-((y-p)**2).sum()/(y**2).sum()
for v in (19,20,21,22):
    F=feats(v);F=F[F.index.isin(lp.index)];G=[]
    for lo,hi in P[str(v)]:
        q=F[(F.index>=lo)&(F.index<=hi)].dropna()
        if len(q)<40: continue
        z=lp[q.index];z=((z-z.mean())/z.std()).values;A=np.c_[np.ones(len(z)),z,z**2,z**3]
        G.append(q-A@np.linalg.lstsq(A,q.values,rcond=None)[0])
    F=pd.concat(G)
    x=m[(m.kvk==v)&(m.kingdom<m.opponent)&m.kingdom.isin(F.index)&m.opponent.isin(F.index)]
    D=F.loc[x.kingdom].values-F.loc[x.opponent].values;y=lp[x.kingdom].values-lp[x.opponent].values
    ok=np.isfinite(D).all(1)&np.isfinite(y);D=D[ok];y=y[ok];D=D/D.std(0)
    one=sorted(((cv(D[:,[i]],y),np.corrcoef(D[:,i],y)[0,1],c) for i,c in enumerate(F)),key=lambda t:t[1])
    rec=[i for i,c in enumerate(F) if c in("winrate","wins","games","last3","preprate","last_win","last_prep","last_opp_gap","both_last")]
    act=[i for i,c in enumerate(F) if c in("active_players","active_7d","power_gain_7d","tc_pushers_7d","player_count")]
    print(f"KvK {v} (|r| above {2/len(y)**.5:.2f} is notable) pairs {len(y)} sd {y.std():.3f} | CV R2 record {cv(D[:,rec],y):.3f} activity {cv(D[:,act],y):.3f} all {cv(D,y):.3f}")
    print("   ",", ".join(f"{c} R2 {r:.3f} (r {q:+.2f})" for r,q,c in one[:6]+one[-2:]))
