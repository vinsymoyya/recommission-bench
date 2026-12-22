"""Verify public numerical witnesses and prepare a release from cached solves."""
import json
from pathlib import Path

from v2.audit import independent
from v2.incidents import digest
from v2.simulator import simulate
from v2.study import classify
from v2.tool import HELPERS

DATA = Path("v2/data")
OUT = Path("v2/evidence")


def dump(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(b"".join((json.dumps(r,separators=(",",":"),sort_keys=True)+"\n").encode() for r in rows))


def read(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def crosscheck(d,x):
    fee,bad,readings = independent(d,x)
    report = simulate(d,x,True)
    assert report["complete"] and fee==report["cost"]
    assert readings==report["readings"]
    assert bad=={key for kind,key,v,bound in report["failures"]}
    assert (not bad)==report["feasible"]
    return report


def control(d):
    from v2.simulator import vector
    scope = dict(D=d,check=lambda x:simulate(d,x),vector=vector)
    exec(HELPERS,scope)
    return scope["polish"](d["start"])


def package():
    projects,keys,holdout,controls = [],[],[],[]
    for folder,hidden in [("build/v2",False),("private/v2",True)]:
        for path in sorted(Path(folder).glob("*.json")):
            row = json.loads(path.read_bytes())
            d,c = row["project"],row["certificate"]
            report = crosscheck(d,c["plan"])
            assert report["feasible"] and c["exact"] and c["cost"]==report["cost"]==c["lower_bound"]
            assert crosscheck(d,d["start"])["feasible"]
            if hidden:
                holdout.append(dict(id=d["id"],project=digest(d),solution=digest([d,c["cost"]])))
                continue
            projects.append(d)
            keys.append(dict(id=d["id"],project=digest(d),**c))
            plan = control(d)
            assert crosscheck(d,plan)["feasible"]
            g = classify(d,plan,c["cost"])
            controls.append(dict(id=d["id"],initial=simulate(d,d["start"])["cost"],plan=plan,**g))
            print(d["id"],c["cost"],g["cost"],g["gap_percent"],flush=True)
    assert len(projects)==12 and len(holdout)==6
    dump(DATA/"projects.jsonl",projects)
    dump(DATA/"planning_commitments.jsonl",holdout)
    dump(OUT/"targets.jsonl",keys)
    dump(OUT/"controls.jsonl",controls)


if __name__=="__main__":
    package()
