"""Replay downloaded Kaggle v3 programs inside offline disposable Docker workers.

Only aggregate counts leave the hidden split. The answer keys stay on the host.
Use --check for a code-free replay of the published public decisions.
"""
import argparse
import csv
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

from district import assess
from execution import normalize, source_text
from suite import compact, digest, read_rows
from tooltask import TOOL

CASE = "district-stress-000"
KINDS = ("exact", "constraint", "above_optimum", "tie", "incomplete", "runtime")
WORKER = """
import sys, json
from execution import execute
for line in sys.stdin:
    x = json.loads(line)
    reply = execute(x["code"], x["project"])
    print(json.dumps(reply), flush=True)
"""


def save_csv(path, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def cases(vault=None):
    keys = {r["id"]: r for r in read_rows("evaluation/targets.jsonl")}
    for project in read_rows("data/districts.jsonl"):
        label = project["id"]
        ref = keys[label]
        assert ref["project_sha256"] == digest(project)
        if "-stress-" in label:
            yield ("original" if label == CASE else "public"), project, ref["target"]
    if vault:
        frozen = {r["id"]: r for r in read_rows("data/holdout_commitments.jsonl")}
        for row in read_rows(vault):
            project, gold = row["project"], row["target"]
            label = project["id"]
            if "-stress-" in label:
                assert frozen[label]["project_sha256"] == digest(project)
                assert frozen[label]["target_sha256"] == digest([project, gold])
                yield "held_out", project, gold


def grade(reply, project, gold):
    plan = normalize(reply.get("plan"), project)
    if plan is None:
        return ("runtime" if "runtime" in reply else "incomplete"), None, None
    report = assess(project, plan, gold)
    if report["pass"]:
        category = "exact"
    elif not report.get("B", {}).get("feasible"):
        category = "constraint"
    elif report["A"]["cost"] == gold["A"] and not report["A"]["optimal"]:
        category = "tie"
    else:
        assert report["A"]["cost"] > gold["A"] or report["B"]["cost"] > gold["B"]
        category = "above_optimum"
    return category, report, plan


def worker():
    path = Path("execution.py").resolve()
    opts = ["docker", "run", "--rm", "-i", "--network=none", "--read-only",
            "--memory=1024m", "--cpus=1", "--user=65534:65534", "--pids-limit=48",
            "--cap-drop=ALL", "--security-opt=no-new-privileges", "--log-driver=none",
            "--tmpfs", "/tmp:rw,nosuid,nodev,noexec,size=16m",
            "--mount", f"type=bind,source={path},target=/work/execution.py,readonly",
            "-w", "/work", "python:3.12-slim", "python", "-B", "-c", WORKER]
    return subprocess.Popen(opts, stdin=subprocess.PIPE, stdout=subprocess.PIPE)


def run(proc, code, project):
    proc.stdin.write((compact(dict(code=code, project=project)) + "\n").encode())
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())


def audit(root, vault, out):
    original, *tests = list(cases(vault))
    assert original[0] == "original" and len(tests) == (7 if vault else 3)
    prompt = TOOL + "\n" + next(row["prompt"] for row in read_rows("data/prompts.jsonl")
                                if row["id"] == CASE)
    rows, transfer, decisions = [], [], []
    with worker() as proc:
        try:
            for file in sorted(root.rglob("*.run.json")):
                d = json.loads(file.read_text(encoding="utf8"))
                # CLI download groups runs by the published URL version.
                assert file.parent.parent.parent.name == "3"
                slug, rid = file.parent.parent.name, file.parent.name
                calls = [q for c in d["conversations"] for q in c.get("requests", [])]
                finished = d["state"].endswith("COMPLETED")
                programs = []
                for q in calls:
                    parts = q["contents"]
                    if not programs:
                        assert parts[0]["parts"][0]["text"] == prompt, slug
                    if parts[-1]["role"].endswith("ASSISTANT"):
                        programs.append(source_text(parts[-1]["parts"][0].get("text","")))
                row = dict(model=slug, run=rid,
                           group="calibration" if slug=="gemini-3.8-flash" else "main",
                           replies=len(programs), executions=sum(map(bool, programs)),
                           outcome="service_error", cost_A="", cost_B="", selected_turn="",
                           source_sha256="", reported_output_tokens=sum(
                               q.get("metrics",{}).get("outputTokens",0) for q in calls))
                rows.append(row)
                if not finished:
                    print(slug, "service error", flush=True)
                    continue
                official = dict(d["results"][0]["dictResult"])
                eligible = official.pop("eligible")
                row["outcome"] = "no_complete_plan"
                if not eligible:
                    print(slug, "unscored", flush=True)
                    continue
                chosen = None
                # The hosted rule keeps the last complete plan.
                for i, code in reversed(list(enumerate(programs,1))):
                    if not code:
                        continue
                    reply = run(proc, code, original[1])
                    cat, result, plan = grade(reply, *original[1:])
                    if plan is not None:
                        chosen = code
                        assert result == official, (slug, result, official)
                        row.update(outcome=cat, selected_turn=i,
                                   source_sha256=hashlib.sha256(code.encode()).hexdigest(),
                                   cost_A=result["A"].get("cost",""),
                                   cost_B=result.get("B",{}).get("cost",""))
                        decisions.append(dict(model=slug, run=rid, plan=plan, report=result))
                        break
                assert eligible == bool(chosen), (slug, eligible)
                print(slug, row["outcome"], flush=True)
                if chosen:
                    for split in ("public", "held_out"):
                        counts = Counter()
                        for group, project, gold in tests:
                            if group == split:
                                cat, _, _ = grade(run(proc, chosen, project), project, gold)
                                counts[cat] += 1
                        if counts:
                            print(split, dict(counts), flush=True)
                            transfer.append(dict(model=slug,run=rid,split=split,n=sum(counts.values()),
                                                 **{k:counts[k] for k in KINDS}))
        finally:
            proc.stdin.close()
    if proc.returncode:
        raise RuntimeError("Worker failed")
    out.mkdir(exist_ok=True,parents=True)
    save_csv(out/"tools.csv", rows)
    save_csv(out/"transfer.csv", transfer)
    (out/"plans.jsonl").write_bytes("".join(compact(x)+"\n" for x in decisions).encode())


def check(folder):
    _, project, gold = next(cases())
    with (folder/"tools.csv").open(encoding="utf8") as f:
        index = {r["run"]:r for r in csv.DictReader(f)}
    expected = {r for r,v in index.items() if v["outcome"] in KINDS[:4]}
    for decision in read_rows(folder/"plans.jsonl"):
        rid = decision["run"]
        expected.remove(rid)
        row = index[rid]
        assert row["model"] == decision["model"]
        category, report, _ = grade(decision, project, gold)
        assert category == row["outcome"] and report == decision["report"]
        for phase in "AB":
            assert str(report.get(phase,{}).get("cost","")) == row["cost_"+phase]
    assert not expected
    print("Replayed all released decisions against the public cost and physics checks.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs", type=Path)
    p.add_argument("--vault", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if args.check:
        check(args.out or Path("evaluation"))
    elif args.runs:
        audit(args.runs, args.vault, args.out or Path("runs/replay"))
    else:
        p.error("Choose --check or --runs")
