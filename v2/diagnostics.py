"""New, public counterexamples. Never part of the hidden score."""
from audit_tools import worker,run
from v2.verify import candidates
from v2.vault import gold
from v2.incidents import normalize,digest
from v2.export import OUT,dump

PROBES = {
    "impulse":{
        "correction":dict(bins=2,width=10,rows=[
            [41,1,1,"uNs",120,1],[41,2,12,"uNs",75,1]]),
        "signed_impulse":dict(bins=1,width=2,rows=[[42,0,0,"mNs",2,-1]]),
        "half_unit":dict(bins=1,width=5,rows=[[43,0,1,"ulbfs",10**12,1]])},
    "ride":{
        "distinct_dips":dict(farms=[[50,75,95,10,1,3]],
                             samples=[[0,100],[1,70],[2,96],[3,70],[4,100],[7,100]]),
        "expiry":dict(farms=[[50,75,95,10,1,3]],
                      samples=[[0,70],[2,96],[10,70],[11,101],[12,60]]),
        "two_farms":dict(farms=[[32,70,88,4,2,3],[48,70,90,4,1,3]],
                         samples=[[0,99],[1,62],[2,80],[3,97]])}
}


def probes():
    rows = []
    with worker() as proc:
        try:
            for trial in candidates():
                if not trial["provider"].startswith("HF") or trial["source"] is None:
                    continue
                task = trial["task"]
                for label,d in PROBES[task].items():
                    expected = gold(task,d)
                    actual = normalize(run(proc,trial["source"],d),len(expected))
                    r = dict(model=trial["model"],source_digest=digest(trial["source"]),task=task,
                             label=label,input=d,expected=expected,actual=actual)
                    rows.append(r)
                    print(trial["model"],label,expected,actual,flush=True)
        finally:
            proc.stdin.close()
    dump(OUT/"public_diagnostics.jsonl",rows)


if __name__=="__main__":
    probes()
