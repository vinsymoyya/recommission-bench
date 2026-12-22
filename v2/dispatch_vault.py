"""Restoration quotes checked with two different dynamic programs."""
from functools import lru_cache
from itertools import product
from pathlib import Path
import json
import random

from v2.incidents import digest
from v2.restoration import DEMO,dispatch_prompt

VAULT = Path("private/v2-incidents/dispatch.json")
LOCK = Path("v2/data/dispatch_commitments.json")


def profile(d,greedy=False):
    nodes=d["nodes"]
    @lru_cache(None)
    def dp(i,s,prev,lock,heat):
        load,price,children=nodes[i]
        count=1
        options=set()
        for g in range(max(0,prev-1),min(3,prev+1)+1):
            switch=bool(g)!=bool(prev)
            if switch and lock:
                continue
            for p in (-1,0,1,2):
                new=s-p
                h=max(p,0)
                if not 0<=new<=d["capacity"] or 2*h*h+heat>d["thermal"]:
                    continue
                cost=3*g*g+4*bool(g)+9*(switch and g>0)+2*abs(p)+price*max(0,load-g-p)
                if not children:
                    bill=cost+19*max(0,d["reserve"]-new)+6*bool(g)
                    options.add((bill,bill,0))
                    continue
                sub=[dp(k,new,g,switch,h*h) for k in children]
                count=sum(n for n,_ in sub)
                for combo in product(*(v for n,v in sub)):
                    highest=sorted((v for a in combo for v in a[1:]),reverse=True)
                    options.add((count*cost+sum(a[0] for a in combo),
                                 highest[0]+cost,highest[1]+cost))
        good=[]
        for a,b,c in sorted(options):
            if not any(y<=b and z<=c for _,y,z in good):
                good.append((a,b,c))
        if greedy:
            good=[min(good,key=lambda x:x[0]+5*x[1]+2*x[2])]
        return count,good
    return [min(a+5*b+2*c for a,b,c in dp(0,s,0,False,0)[1]) for s in d["stock"]]


def full_vectors(d):
    # Generate transitions independently by choosing next energy instead of bus power.
    @lru_cache(None)
    def actions(s,prev,frozen,last):
        result=[]
        for end in range(d["capacity"]+1):
            drop=s-end
            draw=max(0,drop)
            if drop>2 or drop < -1 or draw*draw*2>d["thermal"]-last*last:
                continue
            for output,fuel in enumerate([0,7,16,31]):
                if abs(prev-output)>1:
                    continue
                start=prev==0 and output>0
                stop=prev>0 and output==0
                if frozen and (start or stop):
                    continue
                amount=fuel+(9 if start else 0)+abs(s-end)*2
                result.append((end,output,start or stop,draw,amount,output+drop))
        return result

    @lru_cache(None)
    def solve(i,state):
        demand,price,branches=d["nodes"][i]
        bag=set()
        for end,g,locked,last,cost,supply in actions(*state):
            bill=cost+price*(demand-min(demand,supply))
            if not branches:
                bag.add((bill+(6 if g else 0)+max(0,19*(d["reserve"]-end)),))
                continue
            future=[solve(j,(end,g,locked,last)) for j in branches]
            for parts in product(*future):
                bag.add(tuple(sorted((x+bill for block in parts for x in block),reverse=True)))
        frontier=[]
        for row in sorted(bag):
            if not any(all(x<=y for x,y in zip(other,row)) for other in frontier):
                frontier.append(row)
        return frontier

    ans=[]
    for s in d["stock"]:
        values=solve(0,(s,0,False,0))
        ans.append(min(sum(x)+5*x[0]+2*x[1] for x in values))
    return ans


def verified(d):
    expected=profile(d)
    if expected!=full_vectors(d):
        raise ValueError("Dispatch verifier disagreement")
    return expected


def sample(r,h,levels):
    nodes=[]
    def node(depth):
        idx=len(nodes)
        children=[]
        nodes.append([r.randint(-2,7),r.randint(9,45),children])
        if depth+1<h:
            for _ in range(2 if depth in levels else 1):
                children.append(node(depth+1))
        return idx
    node(0)
    cap=r.randint(4,6)
    return dict(nodes=nodes,stock=[0,2,cap-1,cap],thermal=r.choice([8,9,10,11]),
                reserve=r.randint(1,cap),capacity=cap)


def manifest(rows):
    return dict(brief=digest(dispatch_prompt(verified(DEMO))),
                checks=[dict(group=k,commitment=digest(["dispatch",k,d,verified(d)])) for k,d in rows])


def freeze():
    if VAULT.exists() or LOCK.exists():
        raise FileExistsError("Locked")
    rng=random.SystemRandom()
    rows=[]
    for family,h,levels in [("shared_prefix",6,[2,4]),("early_split",7,[0,3,5]),
                            ("late_split",9,[3,6,7]),("long_horizon",10,[1,5,8])]:
        for _ in range(2):
            rows.append([family,sample(rng,h,levels)])
    key=manifest(rows)
    assert len({digest(d) for _,d in rows})==8
    VAULT.write_text(json.dumps(rows))
    LOCK.write_text(json.dumps(key,indent=2)+"\n")
    print("Frozen",digest(key),"locally scalarized policy differs",
          sum(profile(d,True)!=profile(d) for _,d in rows))


def load():
    rows=json.loads(VAULT.read_bytes())
    assert manifest(rows)==json.loads(LOCK.read_bytes())
    return rows


if __name__=="__main__":
    print("Example",verified(DEMO),flush=True)
    freeze()
