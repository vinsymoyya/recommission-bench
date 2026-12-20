"""Validate the shipped development split and independently check short cases."""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from audit import audit
from brief import brief
from district import instructions
from score import evaluate, reference
from suite import compact, digest, read_rows


def verify(item):
    p, prompt, ref, full = item
    label = p["id"]
    if digest(p) != ref["project_sha256"]:
        raise ValueError("Project digest mismatch " + label)
    district = p["kind"] == "district"
    expected = (instructions if district else brief)(p)
    if not district:
        # The brief preserves creation order, the standalone JSONL sorts object keys.
        front, payload = prompt.rsplit("\n", 1)
        if compact(json.loads(payload)) != compact(p):
            raise ValueError("Embedded plant mismatch " + label)
        prompt = front + "\n" + expected.rsplit("\n", 1)[1]
    if prompt != expected:
        raise ValueError("Prompt mismatch " + label)
    if not district and "-probe-" in label:
        audit({"project": p, "target": ref["target"]})
    example = Path("evaluation/examples") / (label + ".json")
    if example.exists() and not evaluate(p, example.read_text(), ref["target"])["pass"]:
        raise ValueError("Example failed " + label)
    if full:
        target, solution = reference(p)
        if target != ref["target"] or not evaluate(p, compact(solution), target)["pass"]:
            raise ValueError("Reference mismatch " + label)
    return label


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    data = read_rows("data/projects.jsonl") + read_rows("data/districts.jsonl")
    prompts = {r["id"]: r["prompt"] for r in read_rows("data/prompts.jsonl")}
    targets = {r["id"]: r for r in read_rows("evaluation/targets.jsonl")}
    hidden = read_rows("data/holdout_commitments.jsonl")
    if len({r["project_sha256"] for r in hidden}) != 108:
        raise ValueError("Expected 108 hidden commitments")
    if {digest(p) for p in data} & {r["project_sha256"] for r in hidden}:
        raise ValueError("Split overlap")
    if not len(data) == len(prompts) == len(targets) == len({p["id"] for p in data}) == 156:
        raise ValueError("Expected 156 unique projects")
    work = [(p, prompts[p["id"]], targets[p["id"]], args.full) for p in data]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        ids = list(pool.map(verify, work))
    print(f"Verified {len(ids)} projects and audited 48 probes. Full solve = {args.full}")
