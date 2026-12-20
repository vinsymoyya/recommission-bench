"""Assemble public data. Private projects and labels never enter this export."""
import argparse
import csv
import shutil
from pathlib import Path
from district import assess
from plant import grade
from suite import compact, digest, read_rows, write_rows


def table(path, records):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def verify(folder):
    rows = read_rows(folder / "vault.jsonl") + read_rows(folder / "district_vault.jsonl")
    commitments = (read_rows(folder / "commitments.jsonl") +
                   read_rows(folder / "district_commitments.jsonl"))
    if len(rows) != len(set(r["project"]["id"] for r in rows)):
        raise ValueError("duplicate ID")
    for x, c in zip(rows, commitments, strict=True):
        p, target = x["project"], x["target"]
        checker = grade
        if p["kind"] == "district":
            checker = assess
            if any(x["uncoupled"][s] >= target[s] for s in "AB"):
                raise ValueError("inactive resource limits")
        if not checker(p, x["solution"], target)["pass"]:
            raise ValueError(p["id"])
        if c != {"id": p["id"], "project_sha256": digest(p), "target_sha256": digest([p, target])}:
            raise ValueError("commitment mismatch")
    return rows, commitments


def plants(p):
    return p["plants"] if p["kind"] == "district" else [p]


def manifest(p):
    sites = plants(p)
    first = sites[0]
    return {"id": p["id"], "family": p["kind"], "level": p["id"].split("-")[1],
            "plants": len(sites), "hours": len(first["paths"][0]),
            "scenarios_per_plant": len(first["paths"]), "shared_hours": first["reveal"],
            "options_per_slot": len(first["catalog"][0]),
            "project_sha256": digest(p)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dev", type=Path)
    ap.add_argument("blind", type=Path)
    ap.add_argument("destination", type=Path)
    args = ap.parse_args()
    if (args.dev / "nonce.txt").exists() or not (args.blind / "nonce.txt").is_file():
        raise ValueError("Verify the public and private paths")
    demo, _ = verify(args.dev)
    blind, commitments = verify(args.blind)
    signatures = [digest(s["paths"]) for r in demo+blind for s in plants(r["project"])]
    if len(set(signatures)) != len(signatures):
        raise ValueError("duplicate scenarios")
    dest = args.destination
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("projects.jsonl", "districts.jsonl"):
        shutil.copyfile(args.dev / name, dest / name)
    write_rows(dest / "prompts.jsonl", ({"id": r["project"]["id"], "prompt": r["prompt"]}
                                       for r in demo))
    write_rows(dest / "holdout_commitments.jsonl", commitments)
    table(dest / "index.csv", [manifest(row["project"]) for row in demo])
    table(dest / "baselines.csv", read_rows(args.dev / "baselines.jsonl"))
    # These files are kept separate from prompts to simplify blind agent runs.
    evaluator = Path("evaluation")
    evaluator.mkdir(exist_ok=True)
    write_rows(evaluator / "targets.jsonl", ({"id": r["project"]["id"],
               "project_sha256": digest(r["project"]), "target": r["target"]} for r in demo))
    table(evaluator / "crew_limits.csv", [
        {"project": r["project"]["id"], "phase": phase,
         "relaxed_cost": r["uncoupled"][phase], "district_cost": r["target"][phase],
         "increase": r["target"][phase] - r["uncoupled"][phase]}
        for r in demo if r["project"]["kind"] == "district" for phase in "AB"
    ])
    example = evaluator / "examples"
    example.mkdir(exist_ok=True)
    for r in [demo[0], next(x for x in demo if x["project"]["kind"] == "district")]:
        (example / (r["project"]["id"] + ".json")).write_text(
            compact(r["solution"]) + "\n", encoding="utf-8")
    print(f"Verified and exported {len(demo)} public projects and {len(blind)} commitments")
