"""Private price verification. Keep all model-proposed code in offline Docker."""
from collections import Counter
from audit_tools import worker,run
from v2.dispatch_vault import load,verified,profile
from v2.restoration import DEMO
from v2.incidents import normalize,digest
from v2.verify import native,csvfile
from v2.export import OUT,dump


def compare(trial,cases,execute):
    code=trial.pop("source")
    trial["selected"]=digest(code)
    checks=[]
    if code:
        match=[e for e in trial["events"] if e["status"] in ("matched","mismatch")][-1]
        assert match["source"]==digest(code)
        assert normalize(execute(code,DEMO),len(DEMO["stock"]))==match["public"]
        for group,d in cases:
            key=verified(d)
            reply=execute(code,d)
            output=normalize(reply,len(key))
            kind="runtime" if "runtime" in reply else "incomplete"
            if output is not None:
                kind="pass" if key==output else "wrong_value"
            checks.append(dict(group=group,verdict=kind,receipt=digest([d,key,output])))
    kinds={r["verdict"] for r in checks}
    trial["checks"]=checks
    trial["status"]=("no_complete_public_result" if not code else
                     "unscored" if kinds-{"pass","wrong_value"} else
                     "pass" if kinds=={"pass"} else "engineering_miss")
    return trial


def main():
    cases=load()
    rows,stats=[],[]
    with worker() as proc:
        try:
            def execute(code,d):
                return run(proc,code,d)
            assert execute("def solve(D):return [1]",{})["plan"]==[1]
            for trial in native("dispatch"):
                verified_trial=compare(trial,cases,execute)
                rows.append(verified_trial)
                kinds=Counter(c["verdict"] for c in trial["checks"])
                stats.append(dict(model=trial["model"],run=trial["run"],calls=len(trial["events"]),
                             executed=sum(e["executed"] for e in trial["events"]),
                             example=trial["events"][-1]["status"]=="matched",
                             correct=kinds["pass"],wrong=kinds["wrong_value"],
                             invalid=kinds["runtime"]+kinds["incomplete"],checked=len(trial["checks"]),
                             outcome=trial["status"]))
                print(stats[-1],flush=True)
        finally:
            proc.stdin.close()
    assert stats
    dump(OUT/"dispatch.jsonl",rows)
    csvfile(OUT/"dispatch.csv",stats)
    print("Greedy pricing differences",sum(profile(d,True)!=verified(d) for _,d in cases))


if __name__=="__main__":
    main()
