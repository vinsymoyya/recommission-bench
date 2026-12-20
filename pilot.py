"""Audit downloaded Kaggle run files and export metrics without conversations."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from score import evaluate
from suite import read_rows

METRICS = ["inputTokens", "outputTokens", "inputTokensCostNanodollars",
           "outputTokensCostNanodollars", "totalBackendLatencyMs"]


def check(root):
    projects = {p["id"]: p for name in ("projects", "districts")
                for p in read_rows(f"data/{name}.jsonl")}
    targets = {r["id"]: r["target"] for r in read_rows("evaluation/targets.jsonl")}
    prompts = {r["prompt"]: r["id"] for r in read_rows("data/prompts.jsonl")}
    records = []
    for file in sorted(root.rglob("*.run.json")):
        d = json.loads(file.read_text(encoding="utf-8"))
        if not d["taskVersion"]["name"].startswith("recommissionbench-"):
            continue
        if d["state"] != "BENCHMARK_TASK_RUN_STATE_COMPLETED":
            continue  # provider error results may contain a placeholder false
        request, = [request for chat in d["conversations"] for request in chat.get("requests", [])]
        sent, returned = request["contents"]
        if sent["role"] != "CONTENT_ROLE_USER" or returned["role"] != "CONTENT_ROLE_ASSISTANT":
            raise ValueError("unexpected request layout")
        label = prompts[sent["parts"][0]["text"]]
        answer = returned["parts"][0]["text"]
        replay = evaluate(projects[label], answer, targets[label])
        recorded, = [r["booleanResult"] for r in d["results"] if r["type"] == "AGGREGATED"]
        if recorded != replay["pass"]:
            raise ValueError(f"Grade mismatch on {label}")
        first, second = replay.get("A") or {}, replay.get("B") or {}
        records.append({"run": file.parent.name, "version": d["taskVersion"]["versionNumber"],
                        "model": d["modelVersion"]["slug"], "project": label,
                        "pass": recorded, "answer_characters": len(answer),
                        "schema_error": replay.get("reason", ""),
                        "a_feasible": first.get("feasible"), "a_cost": first.get("cost"),
                        "a_violation": first.get("reason"), "a_optimal": first.get("optimal"),
                        "b_feasible": second.get("feasible"), "b_cost": second.get("cost"),
                        "b_violation": second.get("reason"),
                        **{key: request["metrics"].get(key) for key in METRICS}})
    return sorted(records, key=lambda x: (x["project"], x["model"], x["run"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="kaggle b t download output root")
    parser.add_argument("--out", type=Path, default=Path("evaluation/pilot.csv"))
    args = parser.parse_args()
    data = check(args.directory)
    if not data:
        parser.error("No completed task records found")
    with args.out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    print(f"Replayed {len(data)} records")
    print(Counter((x["model"], x["pass"]) for x in data))
