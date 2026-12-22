"""Check Kaggle transcripts, scores and logs, and grade frozen programs offline."""
from collections import Counter,defaultdict,deque
from pathlib import Path
import csv
import hashlib
import inspect
import json
import re

from audit_tools import worker, run
from v2.export import OUT, crosscheck, read, dump
from v2.incidents import PUBLIC, BROKEN, EXPECTED, extract, digest, prompt, normalize
from v2.pack import case
from v2.study import classify, source_text, prefer, brief
from v2.vault import grade, load, importer, monitor

RUNS = Path("runs")
HOST = RUNS/"hosted"
KEYS = {"island":"island-00","stress":"island-03"}


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def csvfile(path,rows):
    with path.open("w",encoding="utf8",newline="") as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def native(name):
    logs = "\n".join(p.read_text(encoding="utf-8-sig") for p in
                     (RUNS/f"ready-{name}.log",RUNS/f"v2-{name}.log",RUNS/f"last-{name}.log",
                      RUNS/f"end-{name}.log")
                     if p.exists())
    sections = re.split(r"Logs for (.*?) \(Run (\d+)\) \[(.*?)\]",logs)[1:]
    if not sections:
        raise RuntimeError(f"Missing logs for {name}")
    done = set()
    for model,num,state,section in zip(*[iter(sections)]*4):
        if num in done:
            continue
        if state!="COMPLETED":
            continue
        done.add(num)
        file, = HOST.glob(f"recommissionbench-v2-{name}/*/{model}/{num}/*.run.json")
        data = json.loads(file.read_bytes())
        result = data["results"][0]["dictResult"]
        sources = {}
        calls = defaultdict(deque)
        for chat in data["conversations"]:
            for q in chat.get("requests",[]):
                content = q["contents"][-1]
                if not content["role"].endswith("ASSISTANT"):
                    continue
                metrics = q.get("metrics",{})
                parts = [p["text"] for p in content["parts"] if "text" in p]
                seen = set()
                for raw in parts+["".join(parts),"\n".join(parts)]:
                    code = extract(raw) if name in ("repairs","dispatch") else source_text(raw)
                    key = digest(code) if name in ("repairs","dispatch") else sha(code)
                    sources[key] = (code,dict(inputs=metrics.get("inputTokens"),out=metrics.get("outputTokens")))
                    if key not in seen:
                        calls[key].append(sources[key][1])
                        seen.add(key)
        meta = dict(model=model,run=num,provider="Kaggle",task=name)
        if name in ("repairs","dispatch"):
            if name=="dispatch":
                from v2.restoration import DEMO,dispatch_prompt
                from v2.dispatch_vault import verified
                briefs={"dispatch":dispatch_prompt(verified(DEMO))}
            else:
                briefs={task:prompt(task) for task in PUBLIC}
            for task,text in briefs.items():
                events = [json.loads(m) for m in re.findall(r"PATCH_TURN "+task+r" (.*)",section)]
                assert events and (events[-1]["status"]=="matched")==result[task+"_example"]
                chosen = re.search(r"PATCH_FINAL "+task+r" (\w+)",section)[1]
                src = None if chosen==digest(None) else sources[chosen][0]
                usage = [calls[e["source"]].popleft() for e in events]
                yield dict(meta,task=task,prompt=digest(text),source=src,usage=usage,events=events)
        else:
            libraries = re.search(r"RCB2_ADAPTER .*?> (.*)",section)[1].strip()
            events = [json.loads(m) for m in re.findall(r"RCB2_TURN (.*)",section)]
            assert events
            usage = [calls[e["source_sha256"]].popleft() for e in events]
            final = json.loads(re.search(r"RCB2_FINAL (.*)",section)[1])
            assert result==final["grade"],(result,final["grade"])
            yield dict(meta,project=KEYS[name],events=events,libraries=libraries,usage=usage,**final)


def planning():
    out,table = [],[]
    controls = {x["id"]:x["plan"] for x in read(OUT/"controls.jsonl")}
    queue = []
    for name in KEYS:
        if (RUNS/f"v2-{name}.log").exists() or (RUNS/f"ready-{name}.log").exists():
            queue.extend(native(name))
    for path in sorted(RUNS.glob("hf-*/trial.json")):
        queue.append(dict(json.loads(path.read_bytes()),provider="HF GPU",run=path.parent.name[3:]))
    for record in queue:
        label = record["project"]
        d,cost = case(label)
        chosen = None
        prompt_hash = sha(brief(d,cost*1005//1000,record["libraries"]))
        assert record.get("prompt_hash",prompt_hash)==prompt_hash
        record["prompt_hash"] = prompt_hash
        for event in record["events"]:
            if "plan" in event:
                x = event["plan"]
                report = crosscheck(d,x)
                assert event["cost"]==report["cost"] and event["feasible"]==report["feasible"]
                chosen = prefer(d,chosen,x)
        assert chosen==record["plan"]
        g = classify(d,chosen,cost)
        assert g==record["grade"]
        table.append(dict(project=label,provider=record["provider"],model=record["model"],
                          run=record["run"],calls=len(record["events"]),
                          executed=sum(e["executed"] for e in record["events"]),
                          designs=sum("plan" in e for e in record["events"]),
                          outcome=g["outcome"],cost=g.get("cost"),gap_pct=g.get("gap_percent"),
                          equals_control=chosen==controls[label]))
        out.append(record)
        print(label,record["model"],g["outcome"],g.get("cost"))
    if out:
        dump(OUT/"planning.jsonl",out)
        csvfile(OUT/"planning.csv",table)


def candidates():
    if (RUNS/"v2-repairs.log").exists():
        yield from native("repairs")
    for path in sorted((RUNS/"repairs").glob("*.json")):
        yield dict(json.loads(path.read_bytes()),provider="HF local",run=path.stem)
    for folder in sorted(RUNS.glob("hf-repair-*")):
        for task in PUBLIC:
            path = folder/(task+".json")
            if path.exists():
                yield dict(json.loads(path.read_bytes()),provider="HF GPU",run=folder.name[3:])
    for task,fn in [("impulse",importer),("ride",monitor)]:
        reference = inspect.getsource(fn)+"\nsolve="+fn.__name__
        mutant = (reference.replace("44482216152605","44482000000000") if task=="impulse"
                  else reference.replace("if e>t-w","if e>=t-w"))
        for label,code in [("starter",BROKEN[task]),("subtle_mutant",mutant),("reference",reference)]:
            yield dict(provider="control",model=label,task=task,source=code,run=label,events=[],usage=[])


def repairs(precompute=()):
    rows = load()
    cache = RUNS/"verified"
    cache.mkdir(exist_ok=True)
    out,table = [],[]
    with worker() as proc:
        try:
            def execute(code,d):
                return run(proc,code,d)
            assert execute("def solve(D): return [42]",{})["plan"]==[42]
            for rec in candidates():
                if precompute and rec["model"] not in precompute:
                    continue
                task = rec["task"]
                code = rec.pop("source")
                rec["selected"] = digest(code)
                public = normalize(execute(code,PUBLIC[task]),len(EXPECTED[task])) if code else None
                if rec["provider"]!="control":
                    assert rec["prompt"]==digest(prompt(task)) and 1<=len(rec["events"])<=3
                    valid = [e for e in rec["events"] if e["status"] in ("matched","mismatch")]
                    assert bool(valid)==bool(code)
                    if valid:
                        assert digest(code)==valid[-1]["source"] and public==valid[-1]["public"]
                key = digest([task,code,rows[task],inspect.getsource(grade)])
                path = cache/(key+".json")
                if not path.exists():
                    result = grade(task,code,rows[task],execute)
                    path.write_text(json.dumps(result))
                result = json.loads(path.read_bytes())
                if rec["provider"]=="control":
                    assert result["status"]==("pass" if rec["model"]=="reference" else "engineering_miss")
                counts = Counter(c["verdict"] for c in result["checks"])
                table.append(dict(task=task,provider=rec["provider"],model=rec["model"],run=rec["run"],
                             calls=len(rec["events"]),executed=sum(e["executed"] for e in rec["events"]),
                             example=public==EXPECTED[task],correct=counts["pass"],wrong=counts["wrong_value"],
                             invalid=counts["runtime"]+counts["incomplete"],checked=len(result["checks"]),
                             outcome=result["status"]))
                out.append(dict(rec,public_output=public,**result))
                print(task,rec["model"],counts,result["status"],flush=True)
        finally:
            proc.stdin.close()
    if not precompute:
        dump(OUT/"repairs.jsonl",out)
        csvfile(OUT/"repairs.csv",table)


if __name__=="__main__":
    import sys
    if "planning" in sys.argv:
        planning()
    if "repairs" in sys.argv:
        repairs()
