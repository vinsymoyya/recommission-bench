"""Slow independent check. Trace each load toward its source without rollup."""
from itertools import product


def path(i,parents):
    while i!=-1:
        yield i
        i=parents[i]


def independent(d,x):
    bids=[menu[k] for menu,k in zip(d["bids"],x,strict=True)]
    readings={}
    n=len(bids)
    for j,col in enumerate(zip(*(b["crew"] for b in bids))):
        readings["crew/"+str(j)]=sum(col)
    for j,zone in enumerate(d["yards"]):
        readings["outage/"+str(j)]=sum(bids[i]["outage"] for i in zone)
    invoice=[]
    for s,sc in enumerate(d["scenes"]):
        history=[[0,0] for _ in bids]
        grid=[]
        for t,(f,w) in enumerate(zip(sc["feed"],sc["pipe"],strict=True)):
            h=s*d["periods"]+t
            water=[0]*n
            amps=[0]*n
            for i,r in enumerate(bids):
                for j in path(i,w):
                    water[j]+=r["water"][h]
                for j in path(i,f):
                    amps[j]+=r["power"][h]
            for j,bus in enumerate(d["booster"]):
                for k in path(bus,f):
                    amps[k]+=water[j]*d["gain"][j]
            grid.append(sum(amps[j] for j,p in enumerate(f) if p==-1))
            for i,r in enumerate(bids):
                key="/".join(map(str,(s,t,i)))
                readings["H/"+key]=r["head"]+sum(d["friction"][j]*water[j]*water[j] for j in path(i,w))
                readings["V/"+key]=sum(d["ohm"][j]*amps[j] for j in path(i,f))
                history[i].append(amps[i])
                readings["T/"+key]=sum((1<<j)*v*v for j,v in enumerate(history[i][-3:]))
        top=max(sum(grid[k:k+2]) for k in range(len(grid)-1))
        invoice.append(sum(a*b for a,b in zip(grid,sc["tariff"]))+d["demand_rate"]*top)
    amount=max(invoice)+sum(b["buy"] for b in bids)+sum(b["rework"] for b in bids)
    assert readings.keys()==d["limits"].keys()
    violations={k for k,r in readings.items() if d["limits"][k]<r}
    return amount,violations,readings


def exhaustive(d):
    best=None
    for x in product(*(range(len(menu)) for menu in d["bids"])):
        fee,bad,_=independent(d,x)
        if not bad:
            best=min(best or (fee,x),(fee,x))
    return best
