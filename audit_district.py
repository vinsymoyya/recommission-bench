"""Second implementation of the district objectives. Only shared input is JSON.

A single recursion branches at revelation. A sparse knapsack accumulates exact
hours already spent. It does not call plant, oracle, district, or the scorer.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from itertools import product
import json
from math import inf
from pathlib import Path


def dispatch(p, equipment, logs):
    motor, buffer, third, support = equipment
    start = p["initial"]
    w = p["weights"]
    kind = p["kind"]
    r = p["reveal"]
    assert all(path[:r] == logs[0][:r] for path in logs)

    @cache
    def cost(branch, t, old, last):
        if t == len(logs[0]):
            return 0 if old == start else inf
        if branch == -1 and t == r:
            return sum(cost(i,t,old,last) for i in range(len(w)))
        row = logs[max(branch,0)][t]
        demand, z, aux, outage, price = row
        multiplier = w[branch] if branch >= 0 else sum(w)
        best = inf
        for q in range(motor[1]+1-outage):
            if abs(last-q)>2:
                continue
            on = int(not last and q>0)
            level = old + q - demand
            if kind == "gantry":
                level = old + demand - q
                load = 3*q + on + 1
                if load * (10*z-z*z) > 10*third[1]:
                    continue
                slack = 10*(support[1]-buffer[2]-max(old,level))-5*third[2]
                if load*z > slack or load*(10-z) > slack:
                    continue
                power = 3*(q+on) + aux
                if power > motor[2]:
                    continue
            elif kind == "power":
                level += z*third[1]
                if (abs(level-old) > buffer[2] or aux+third[2] > support[1]):
                    continue
                power = 2*(on+2*q) + aux
                if power > motor[2]:
                    continue
            elif kind == "water":
                pressure = old + z + 5 + third[1]*q**2
                if q > third[2] or (q and pressure > motor[2]):
                    continue
                if max(old,level)*3 + buffer[2] + aux > support[1]:
                    continue
                power = aux + 2*on - (-pressure*q // 5)
            elif kind == "cooling":
                power = aux + q*(z+4) - q*motor[3] + 2*on
                if power > third[1] or 2*max(old, level) > support[1]-buffer[2]-motor[2]:
                    continue
            else:
                raise ValueError("unknown plant")
            if 0 <= level <= buffer[1]:
                now = multiplier*(price*power + q**2 + 7*on)
                best = min(best, now+cost(branch,t+1,level,q))
        return best

    result = cost(-1,0,start,0)
    cost.cache_clear()
    return result


def options(site, previous, limit):
    paths = [[row[:] for row in path] for path in site["paths"]]
    order = site["order"]
    if previous is not None:
        for i,t,c,x in order["edits"]:
            paths[i][t][c] = x
    choices = {}
    for ids in product(*(range(len(slot)) for slot in site["catalog"])):
        changed = [previous is None or ids[k]!=previous[k] for k in range(4)]
        if previous is not None and (sum(changed)>order["max_changes"]
                or changed[order["locked"]] or not changed[order["recall"]]):
            continue
        hours = tuple(site["hours"][k][ids[k]]*changed[k] for k in range(4))
        if any(a>b for a,b in zip(hours,limit)):
            continue
        gear = [site["catalog"][k][i] for k,i in enumerate(ids)]
        fixed = sum(slot[0] for slot,buy in zip(gear,changed) if buy)
        if previous is not None:
            fixed += sum(v for v,buy in zip(order["labor"],changed) if buy)
        fee = dispatch(site,gear,paths)
        if fee < inf:
            choices[hours] = min(choices.get(hours,(inf,())), (fixed+fee,ids))
    # Reduce site packages only if a cheaper or lexicographically earlier option
    # uses no more of any resource.
    keep = {}
    for hours in sorted(choices,key=choices.get):
        if not any(all(x<=y for x,y in zip(used,hours)) for used in keep):
            keep[hours] = choices[hours]
    return keep


def compute(project):
    winner = [None]*len(project["plants"])
    result = {}
    for phase in "AB":
        limits = project["limits"][phase]
        states = {(0,0,0,0):(0,())}
        for plant,prev in zip(project["plants"],winner):
            packs = options(plant,prev,limits)
            new = {}
            for used, (prior,ids) in states.items():
                for hrs,(price,kit) in packs.items():
                    total = tuple(i+j for i,j in zip(used,hrs))
                    if all(i<=cap for i,cap in zip(total,limits)):
                        new[total] = min(new.get(total,(inf,())),(prior+price,ids+(kit,)))
            states = new
        result[phase], winner = min(states.values())
        if phase=="A":
            result["kit"] = list(map(list,winner))
    return result


def verify(row):
    if compute(row["project"]) != row["target"]:
        raise ValueError("Independent district optimum mismatch")
    return True


def read(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines() if line]


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--vault",type=Path)
    ap.add_argument("--workers",type=int,default=2)
    args = ap.parse_args()
    truth = {x["id"]:x["target"] for x in read("evaluation/targets.jsonl")}
    public = [dict(project=x,target=truth[x["id"]]) for x in read("data/districts.jsonl")]
    hidden = read(args.vault) if args.vault else []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        print("Independent district confirmations",sum(pool.map(verify,public+hidden)))
