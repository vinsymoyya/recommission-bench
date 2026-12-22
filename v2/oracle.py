"""Mixed integer lower bounds by outer approximation of convex engineering limits."""
from time import monotonic
from math import ceil
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix
from v2.simulator import simulate


def ancestry(parents):
    n=len(parents)
    a=np.eye(n,dtype=np.int64)
    for i,p in enumerate(parents):
        if p>=0:
            a[i]+=a[p]
    return a


def model(d):
    n=len(d["bids"])
    items=[r for menu in d["bids"] for r in menu]
    length=len(items)
    slots=np.repeat(np.arange(n),[len(m) for m in d["bids"]])
    belongs=np.eye(n,dtype=np.int64)[:,slots]
    price=np.array([r["buy"]+r["rework"] for r in items])
    power,water=[np.array([r[k] for r in items]).T for k in ("power","water")]
    booster=np.zeros((n,n),dtype=np.int64)
    for i,b in enumerate(d["booster"]):
        if b>=0:
            booster[b,i]=d["gain"][i]
    fields={k:np.array([r[k] for r in items]) for k in ("crew","head","outage")}
    lin={}
    for j in range(4):
        lin[f"crew/{j}"]=fields["crew"][:,j]
    for j,zone in enumerate(d["yards"]):
        lin[f"outage/{j}"]=fields["outage"]*belongs[zone].sum(axis=0)
    resources=[]
    rates=[]
    for s,scene in enumerate(d["scenes"]):
        prev=prev2=np.zeros_like(belongs)
        system=[]
        for t in range(d["periods"]):
            h=s*d["periods"]+t
            pa=ancestry(scene["feed"][t])
            wa=ancestry(scene["pipe"][t])
            q=wa.T[:,slots]*water[h]
            p=pa.T@(belongs*power[h]+booster@q)
            system.append(p[np.array(scene["feed"][t])<0].sum(axis=0))
            volts=(pa*d["ohm"])@p
            for i in range(n):
                key=f"{s}/{t}/{i}"
                lin["V/"+key]=volts[i]
                paths=wa[i].nonzero()[0]
                resources.append(("H/"+key,q[paths],np.array(d["friction"])[paths],
                                  belongs[i]*fields["head"]))
                resources.append(("T/"+key,np.array([p[i],prev[i],prev2[i]]),
                                  np.array([4,2,1]),0))
            prev2,prev=prev,p
        base=np.array(scene["tariff"])@system
        for a,b in zip(system,system[1:]):
            rates.append(base+d["demand_rate"]*(a+b))
    return price,belongs,lin,resources,rates


def solve(d,timeout=120,verbose=False):
    start=monotonic()
    price,blocks,lin,resources,rates=model(d)
    n,K=blocks.shape
    offsets=blocks.argmax(axis=1)
    idx=np.arange(K)
    obj=np.r_[price,1.]
    integrality=np.r_[np.ones(K),0]
    bounds=Bounds(np.zeros(K+1),np.r_[np.ones(K),np.inf])
    rows=[]
    low=[]
    high=[]
    def push(row,rhs,lhs=-np.inf):
        rows.append(row)
        low.append(lhs)
        high.append(rhs)
    for row in blocks:
        push(np.r_[row,0],1,1)
    for row in rates:
        push(np.r_[row,-1],0)
    for name,row in lin.items():
        push(np.r_[row,0],d["limits"][name])
    count=0
    def separate(x,first=False):
        nonlocal count
        added=0
        for name,A,w,b in resources:
            f=A@x
            squares=(f*f)@w
            cap=d["limits"][name]
            load=squares+np.sum(b*x)
            if (first and 100*load>=93*cap) or load>cap:
                push(np.r_[2*(f*w)@A+b,0],int(cap+squares))
                added+=1
        count+=added
        return added
    x=np.isin(idx,offsets+d["start"]).astype(np.int64)
    separate(x,first=True)
    upper=simulate(d,d["start"])["cost"]
    best=d["start"]
    lb=0
    for round_no in range(1,501):
        left=timeout-(monotonic()-start)
        if left<=0:
            break
        res=milp(obj,integrality=integrality,bounds=bounds,
                 constraints=LinearConstraint(csr_matrix(np.asarray(rows)),low,high),
                 options={"time_limit":left,"mip_rel_gap":0.0,"presolve":True})
        if res.x is None:
            if res.status==1:
                break
            raise RuntimeError(res.message)
        lb=max(lb,ceil(float(res.mip_dual_bound)-1e-4))
        x=np.rint(res.x[:K]).astype(np.int64)
        plan=(np.flatnonzero(x)-offsets).tolist()
        actual=simulate(d,plan,True)
        assert abs(actual["cost"]-res.fun)<1e-3, (actual["cost"],res.fun)
        added=separate(x)
        assert bool(added)!=actual["feasible"]
        if verbose:
            print("Round",round_no,lb,actual["cost"],added,round(monotonic()-start,2),flush=True)
        if not added and actual["cost"]<=upper:
            best,upper=plan,actual["cost"]
        if lb>=upper or res.status!=0:
            break
    assert lb<=upper
    return dict(plan=best,cost=upper,lower_bound=lb,exact=lb==upper,rounds=round_no,
                cuts=count,seconds=round(monotonic()-start,3))
