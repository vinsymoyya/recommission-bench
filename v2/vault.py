"""Offline grading. Only commitments leave the vault. Use --practice for a fresh split."""
import argparse
import json
import random
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from v2.incidents import PUBLIC, EXPECTED, digest, normalize, prompt

ROOT = Path("private/v2-incidents")
MANIFEST = Path("v2/data/incident_commitments.json")
FAMILIES = {"impulse":["scales","revisions","round_once","mixed"],
            "ride":["window","latch","restart","fleet"]}


def importer(d):
    scale = {"uNs":10**13,"mNs":10**16,"ulbfs":44482216152605}
    accum = [0]*d["bins"]
    seen = set()
    for p,r,t,u,a,s in sorted(d["rows"],key=lambda x:-x[1]):
        if p not in seen:
            accum[t//d["width"]] += a*s*scale[u]
            seen.add(p)
    return [(-1 if x<0 else 1)*((abs(x)+5*10**12)//10**13) for x in accum]


def ledger(d):
    rows = d["rows"]
    unique = [max((x for x in rows if x[0]==p), key=lambda x:x[1]) for p in {x[0] for x in rows}]
    scale = dict(uNs=1,mNs=1000,ulbfs=Decimal("4.4482216152605"))
    ans = []
    for b in range(d["bins"]):
        subtotal = Decimal(0)
        for _,_,t,u,a,s in unique:
            if b*d["width"]<=t<(b+1)*d["width"]:
                subtotal += scale[u]*a*s
        ans.append(int(subtotal.to_integral_value(rounding=ROUND_HALF_UP)))
    return ans


def monitor(d):
    out = [0]*len(d["samples"])
    for mw,lo,hi,w,n,r in d["farms"]:
        armed,online,recover,events = True,True,None,[]
        for k,(t,v) in enumerate(d["samples"]):
            if not online:
                if v<hi:
                    recover = None
                elif recover is None:
                    recover = t
                if recover is not None and t-recover>=r:
                    online,armed,recover,events = True,True,None,[]
            elif v>=hi:
                armed = True
            elif v<=lo and armed:
                armed = False
                events = [e for e in events if e>t-w]+[t]
                online = len(events)<=n
            out[k] += mw*online
    return out


def intervals(d):
    # Walk independent online epochs, find trip and restart from raw sample slices.
    samples = d["samples"]
    size = len(samples)
    out = [sum(f[0] for f in d["farms"])]*size
    for mw,lo,hi,w,n,r in d["farms"]:
        first = 0
        while first<size:
            dips = []
            for i in range(first,size):
                t,v = samples[i]
                if v>lo:
                    continue
                if dips and max(y for _,y in samples[dips[-1]:i])<hi:
                    continue
                dips.append(i)
                if len(dips)>n and t-samples[dips[-n-1]][0]<w:
                    break
            else:
                break
            first = size
            for j in range(i+1,size):
                if samples[j][1]<hi:
                    continue
                k = j
                while k>i+1 and samples[k-1][1]>=hi:
                    k -= 1
                if samples[j][0]-samples[k][0]>=r:
                    first = j
                    break
            for j in range(i,first):
                out[j] -= mw
    return out


def gold(task,d):
    a,b = (importer,ledger) if task=="impulse" else (monitor,intervals)
    expected = a(d)
    if expected!=b(d):
        raise ValueError("Independent check disagreed")
    return expected


def generate(task,kind,rng):
    pick = rng.randint
    if task=="impulse":
        w = pick(6,30)
        bins = pick(6,15)
        rows = []
        for i in range(3*bins):
            unit = "uNs" if kind=="revisions" else rng.choice(["uNs","mNs","ulbfs"])
            if kind=="round_once":
                unit = "ulbfs"
            row = [100+i,pick(2,7),pick(0,w*bins-1),unit,pick(-800,900),rng.choice([-1,1])]
            rows.append(row)
            if kind in ("revisions","mixed") and i%2==0:
                rows.extend([row[:],[100+i,1,(row[2]+w)%(w*bins),"uNs",pick(1,300),1]])
        if kind in ("round_once","mixed"):
            # Exact .5 in both directions, plus a near-cancellation in a third bin.
            for a,b in [(10**12,0),(-10**12,1),(10**12,2),(-10**12+5,2)]:
                rows.append([1000+len(rows),0,(bins+b)*w,"ulbfs",a,1])
            bins += 3
        rng.shuffle(rows)
        return dict(width=w,bins=bins,rows=rows)
    lo,hi = pick(60,74),pick(90,98)
    w,r = pick(9,14),pick(3,6)
    farms = [[pick(10,90),lo,hi,w,1,r]]
    if kind=="fleet":
        farms.extend([[pick(5,99),pick(55,85),pick(88,100),pick(8,24),pick(1,4),pick(2,8)]
                      for _ in range(pick(2,6))])
    pattern = {"window":[(0,lo),(1,hi),(w,lo),(w+1,hi),(w+2,lo)],
               "latch":[(0,lo),(1,lo-1),(2,hi-1),(3,lo),(4,hi),(5,lo)],
               "restart":[(0,lo),(1,hi),(2,lo),(3,hi),(4,hi-1),(5,hi),(5+r,hi),
                          (6+r,lo),(7+r,hi),(8+r,lo)],
               "fleet":[(0,50),(1,102),(2,48)]}[kind]
    t = pattern[-1][0]
    for _ in range(pick(32,60)):
        t += pick(1,4)
        pattern.append((t,rng.choice([lo,hi,lo-2,hi+2,hi-1,lo+1,50,105])))
    return dict(farms=farms,samples=[list(x) for x in pattern])


def manifest(rows):
    return {task:dict(brief=digest(prompt(task)),checks=[
        dict(group=k,commitment=digest([task,k,d,gold(task,d)])) for k,d in group])
        for task,group in rows.items()}


def freeze(practice=False):
    for t,d in PUBLIC.items():
        assert gold(t,d)==EXPECTED[t]
    rng = random.SystemRandom()
    rows = {t:[[k,generate(t,k,rng)] for k in groups for _ in range(6)]
            for t,groups in FAMILIES.items()}
    for group in rows.values():
        assert len({digest(d) for k,d in group})==24
    path = Path("build/practice") if practice else ROOT
    dest = path/"manifest.json" if practice else MANIFEST
    path.mkdir(exist_ok=True,parents=True)
    dest.parent.mkdir(exist_ok=True,parents=True)
    commits = manifest(rows)
    if not practice and (dest.exists() or (path/"cases.json").exists()):
        raise FileExistsError("Cannot replace frozen split")
    (path/"cases.json").write_text(json.dumps(rows))
    dest.write_text(json.dumps(commits,indent=2)+"\n")
    print("Split",digest(commits))


def load():
    rows = json.loads((ROOT/"cases.json").read_text())
    if manifest(rows)!=json.loads(MANIFEST.read_text()):
        raise ValueError("Frozen verifier or prompt mismatch")
    return rows


def grade(task,code,checks,execute):
    if code is None:
        return {"status":"no_complete_public_result","checks":[]}
    outcomes = []
    for family,d in checks:
        expected = gold(task,d)
        reply = execute(code,d)
        actual = normalize(reply,len(expected))
        verdict = "runtime" if "runtime" in reply else "incomplete"
        if actual is not None:
            verdict = "pass" if actual==expected else "wrong_value"
        outcomes.append(dict(group=family,verdict=verdict,receipt=digest([d,expected,actual])))
    kinds = {x["verdict"] for x in outcomes}
    status = ("unscored" if kinds-{"pass","wrong_value"} else
              "pass" if kinds=={"pass"} else "engineering_miss")
    return dict(status=status,checks=outcomes)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--practice",action="store_true")
    freeze(parser.parse_args().practice)
