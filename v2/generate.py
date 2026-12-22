"""Deterministic generator. Cases are generated before any model calls."""
from random import Random
from v2.simulator import simulate


def tree(r,n):
    # Two roots. Edges attach to an earlier block, with a bias toward trunks.
    return [-1,-1]+[r.randrange(min(i,max(2,n//2))) for i in range(2,n)]


def project(seed,n=12,m=10,scenes=4,periods=5,stress=2):
    r=Random(str(seed))
    def seq(lo,hi,size=n):
        return [r.randint(lo,hi) for _ in range(size)]
    feed,pipe=tree(r,n),tree(r,n)
    d=dict(periods=periods,scenes=[],ohm=seq(1,5),friction=seq(1,4),
           booster=[-1]*n,gain=seq(1,2),demand_rate=6,bids=[],limits={})
    for i in [0,1]+[j for j in range(2,n) if j%5==0]:
        d["booster"][i]=r.choice([x for x in range(n) if x!=i])
    order=list(range(n))
    r.shuffle(order)
    d["yards"]=[sorted(order[k:k+5]) for k in range(0,n,5)]
    tariffs=seq(1,4,periods)
    for s in range(scenes):
        fs,ws=feed[:],pipe[:]
        if s:
            for parents in (fs,ws):
                for i in r.sample(range(2,n),max(1,n//5)):
                    parents[i]=r.choice([a for a in range(i) if a!=parents[i]])
        d["scenes"].append(dict(tariff=tariffs[:2]+seq(2,6,periods-2),
             feed=[feed]*2+[fs]*(periods-2),pipe=[pipe]*2+[ws]*(periods-2)))
    for i in range(n):
        common_e,common_q=seq(6,12,2),seq(3,7,2)
        raw_e,raw_q=[],[]
        for s in range(scenes):
            raw_e+=common_e+seq(6,14,periods-2)
            raw_q+=common_q+seq(3,8,periods-2)
        menu=[]
        for k in range(m):
            # Certified offers trade pump demand for electrical load. Bids include
            # pre-cleared response traces to every named operating condition.
            a,b=(0,0) if not k else (r.randint(-3,3),r.randint(-2,3))
            inverse=r.choice([-1,0,1]) if k else 0
            e0=seq(-2,2,2) if k else [0,0]
            q0=seq(-1,1,2) if k else [0,0]
            e,q=[],[]
            for s in range(scenes):
                for t in range(periods):
                    h=s*periods+t
                    variation=(e0[t] if t<2 else r.randint(-2,2)) if k else 0
                    dq=(q0[t] if t<2 else r.randint(-1,1)) if k else 0
                    e.append(max(2,raw_e[h]+a+variation-inverse))
                    q.append(max(1,raw_q[h]+b+dq+inverse))
            crew=seq(1,6,4) if k else [3,3,3,3]
            price=920-49*a-71*b+r.randint(-170,120) if k else 1030
            menu.append(dict(power=e,water=q,crew=crew,buy=price,
                rework=r.randint(30,190) if k else 140,
                head=r.randint(8,50) if k else 28,outage=r.randint(1,5) if k else 3))
        r.shuffle(menu)
        d["bids"].append(menu)
    d["start"]=[next(i for i,bid in enumerate(menu) if bid["power"][:2] and
               bid["buy"]==1030 and bid["rework"]==140 and bid["crew"]==[3,3,3,3]
               and bid["head"]==28 and bid["outage"]==3) for menu in d["bids"]]
    readings=simulate(d,d["start"],True)["readings"]
    # Equipment ratings by physical block, taken across the incumbent envelope.
    for j in range(4):
        key=f"crew/{j}"
        d["limits"][key]=readings[key]+max(1,n//5)+stress
    for j,yard in enumerate(d["yards"]):
        key=f"outage/{j}"
        d["limits"][key]=readings[key]+1+stress//2
    for kind in "VHT":
        for i in range(n):
            keys=[f"{kind}/{s}/{t}/{i}" for s in range(scenes) for t in range(periods)]
            rating=max(readings[k] for k in keys)
            margin=r.randint(1,5)+stress
            for k in keys:
                d["limits"][k]=rating+max(1,rating*margin//100)
    assert simulate(d,d["start"])["feasible"]
    return d
