"""Reconstruct hosted decisions without running any model source.

Use the Kaggle CLI download directory and filtered 'kaggle b t logs' output.
Do not publish the raw run dumps. Only numeric decisions and metrics are exported.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

from audit_tools import CASE, cases, grade, save_csv
from execution import source_text
from suite import read_rows, write_rows
from tooltask import TOOL


def collect(logs):
    turns = {}
    for path in logs:
        current = None
        for text in path.read_text(encoding="utf-8-sig").splitlines():
            found = re.search(r"Logs for \S+ \(Run (\d+)\)",text)
            if found:
                current = found.group(1)
            if text.startswith("TOOL_AUDIT "):
                assert current
                x = json.loads(text.split(" ",1)[1])
                dest = turns.setdefault(current,{})
                assert dest.get(x["turn"],x) == x
                dest[x["turn"]] = x
    return turns


def diagnostic(rec):
    if not rec["executed"]:
        return "no_source"
    if rec["status"] == "plan":
        return "plan"
    if rec.get("exit") == -24:
        return "cpu_limit"
    if rec["status"] == "format":
        return "incomplete"
    for kind in ("SyntaxError","TypeError","KeyError","MemoryError","ValueError"):
        if kind in rec.get("issue",""):
            return kind
    return "runtime"


def report(root, logs, out):
    turns = collect(logs)
    _, project, gold = next(cases())
    prompt = TOOL + "\n" + next(r["prompt"] for r in read_rows("data/prompts.jsonl")
                                if r["id"] == CASE)
    rows, plans = [], []
    for path in sorted(root.rglob("*.run.json")):
        run = json.loads(path.read_text(encoding="utf8"))
        rid = path.parent.name
        model = path.parent.parent.name
        assert run["taskVersion"]["name"] == "recommissionbench-district-python"
        assert path.parent.parent.parent.name == "3"
        calls = [q for c in run["conversations"] for q in c.get("requests",[])]
        if calls:
            assert calls[0]["contents"][0]["parts"][0]["text"] == prompt
        programs = [source_text(q["contents"][-1]["parts"][0].get("text",""))
                    for q in calls if q["contents"][-1]["role"].endswith("ASSISTANT")]
        rec = turns.get(rid,{})
        ordered = [rec[i] for i in range(1,len(rec)+1)]
        for i, turn in enumerate(ordered):
            assert len(programs[i]) == turn["chars"], (model,i)
            assert bool(programs[i]) == turn["executed"]
        metrics = [q.get("metrics",{}) for q in calls]
        row = dict(model=model, run=rid, group="calibration" if model=="gemini-3.8-flash" else "main",
                   replies=len(ordered), executions=sum(t["executed"] for t in ordered),
                   outcome="", cost_A="", cost_B="", selected_turn="", source_sha256="",
                   reported_output_tokens=sum(q.get("outputTokens",0) for q in metrics),
                   turns="|".join(map(diagnostic,ordered)),
                   largest_reported_output=max((q.get("outputTokens",0) for q in metrics),default=0))
        if run["state"].endswith("ERRORED"):
            msg = run["errorMessage"].lower()
            row["outcome"] = ("quota" if "quota" in msg else
                              "model_unavailable" if "not found" in msg else "service_error")
        else:
            assert run["state"].endswith("COMPLETED") and len(ordered)==len(programs)>0
            official = dict(run["results"][0]["dictResult"])
            eligible = official.pop("eligible")
            selected = [t for t in ordered if t["status"]=="plan"]
            assert bool(selected) == eligible
            if not selected:
                row["outcome"]="no_complete_plan"
            else:
                turn = selected[-1]["turn"]
                decision = selected[-1]["decision"]
                cat, result, plan = grade({"plan":decision},project,gold)
                assert result == official and plan == decision
                row.update(outcome=cat,cost_A=result["A"].get("cost",""),
                           cost_B=result.get("B",{}).get("cost",""),selected_turn=turn,
                           source_sha256=hashlib.sha256(programs[turn-1].encode()).hexdigest())
                plans.append(dict(model=model,run=rid,plan=plan,report=result))
        rows.append(row)
    out.mkdir(exist_ok=True,parents=True)
    save_csv(out/"tools.csv",rows)
    write_rows(out/"plans.jsonl",plans)
    print(len(rows),"requested runs,",len(plans),"complete hosted decisions")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root",type=Path)
    ap.add_argument("logs",type=Path,nargs="+")
    ap.add_argument("--out",type=Path,default=Path("evaluation"))
    args = ap.parse_args()
    report(args.root,args.logs,args.out)
