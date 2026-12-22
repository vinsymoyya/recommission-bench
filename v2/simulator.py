"""Public, target-free integer simulator. No solver dependency."""
import math


def vector(x, d):
    """Resolve equivalent native containers. Do not invent missing selections."""
    if hasattr(x, "tolist"):
        x = x.tolist()
    if isinstance(x, dict):
        for key in ("plan","answer","design","choices","x","bids","selection"):
            if key in x:
                return vector(x[key], d)
        if set(map(str,x)) == set(map(str,range(len(d["bids"])))) and len(x)==len(d["bids"]):
            x = [x.get(i,x.get(str(i))) for i in range(len(x))]
    if not isinstance(x,(list,tuple)) or len(x)!=len(d["bids"]):
        return None
    v=[]
    for i,(value,menu) in enumerate(zip(x,d["bids"])):
        if hasattr(value,"item"):
            value=value.item()
        if isinstance(value,str) and value.isascii() and value.isdigit() and len(value)<5:
            value=int(value)
        if type(value) is float and value.is_integer():
            value=int(value)
        if type(value) is not int or not 0<=value<len(menu):
            return None
        v.append(value)
    return v


def rollup(load, parents):
    flows=load[:]
    for i in range(len(load)-1,-1,-1):
        if parents[i]>=0:
            flows[parents[i]]+=flows[i]
    return flows


def simulate(d, x, full=False):
    v=vector(x,d)
    if v is None:
        return {"complete":False,"reason":"Supply one valid bid index per block."}
    rows=[m[k] for m,k in zip(d["bids"],v)]
    n=len(v)
    failures=[]
    readings={}
    counts={}
    def require(kind,key,value):
        if full:
            readings[key]=value
        bound=d["limits"].get(key)
        if bound is not None and value>bound:
            failures.append((kind,key,value,bound))
            counts[kind]=counts.get(kind,0)+1
    for j in range(4):
        require("crew",f"crew/{j}",sum(r["crew"][j] for r in rows))
    for w,zone in enumerate(d["yards"]):
        require("outage",f"outage/{w}",sum(rows[i]["outage"] for i in zone))
    fixed=sum(b["buy"]+b["rework"] for b in rows)
    operating=[]
    for s,scene in enumerate(d["scenes"]):
        energy=0
        prior=[0]*n
        earlier=[0]*n
        system=[]
        for t,tariff in enumerate(scene["tariff"]):
            h=s*d["periods"]+t
            ep,wp=scene["feed"][t],scene["pipe"][t]
            q=rollup([r["water"][h] for r in rows],wp)
            draw=[r["power"][h] for r in rows]
            for i,f in enumerate(q):
                if d["booster"][i]>=0:
                    draw[d["booster"][i]]+=d["gain"][i]*f
            p=rollup(draw,ep)
            system.append(sum(draw))
            energy+=tariff*system[-1]
            drop,loss=[0]*n,[0]*n
            for i in range(n):
                drop[i]=d["ohm"][i]*p[i]+(drop[ep[i]] if ep[i]>=0 else 0)
                loss[i]=d["friction"][i]*q[i]**2+(loss[wp[i]] if wp[i]>=0 else 0)
                prefix=f"{s}/{t}/{i}"
                require("voltage","V/"+prefix,drop[i])
                require("head","H/"+prefix,loss[i]+rows[i]["head"])
                require("thermal","T/"+prefix,4*p[i]**2+2*prior[i]**2+earlier[i]**2)
            earlier,prior=prior,p
        peak=max(a+b for a,b in zip(system,system[1:]))
        operating.append(energy+d["demand_rate"]*peak)
    total=fixed+max(operating)
    result={"complete":True,"feasible":not failures,"cost":total,"fixed":fixed,
            "scenario_costs":operating,"violations":len(failures),"by_kind":counts,
            "examples":failures[:5]}
    if full:
        result.update(readings=readings,failures=failures)
    return result


def check(x):
    """Used in the model workspace, with D loaded by the runner."""
    return simulate(D,x)
