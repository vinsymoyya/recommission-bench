"""Offline evaluation. Only the scorer gets access to this package and the target file."""
import argparse
from collections import defaultdict
from pathlib import Path
from district import assess, solve_district
from oracle import solve
from plant import grade, parse
from suite import compact, digest, read_rows, write_rows


def reference(project):
    return (solve_district if project["kind"] == "district" else solve)(project)


def evaluate(project, raw, target):
    checker = assess if project["kind"] == "district" else grade
    return checker(project, parse(raw), target)


def summarize(reports):
    groups = defaultdict(list)
    for row in reports:
        area = "district" if row["kind"] == "district" else "single"
        for group in {area, row["kind"], area + "/" + row["level"]}:
            groups[group].append(row)
    summary = {}
    for group, rows in sorted(groups.items()):
        n = len(rows)
        wins = sum(r["pass"] for r in rows)
        summary[group] = {
            "scheduled": n, "missing": sum(bool(x.get("missing")) for x in rows),
            "a_feasible": sum(bool((r.get("A") or {}).get("feasible")) for r in rows),
            "a_optimal": sum(bool((r.get("A") or {}).get("optimal")) for r in rows),
            "both_feasible": sum(bool((r.get("B") or {}).get("feasible")) for r in rows),
            "both_optimal": wins, "rate": wins/n,
        }
    return summary


def run(projects, answers, targets):
    rows = []
    for p in projects:
        label = p["id"]
        if not label.replace("-", "").isalnum():
            raise ValueError("Unsafe project ID")
        file = answers / (label + ".json")
        if not file.is_file():
            result = {"pass": False, "missing": True}
        else:
            if targets is None:
                target, _ = reference(p)
            else:
                entry = targets[label]
                if digest(p) != entry["project_sha256"]:
                    raise ValueError("Project/target mismatch: " + label)
                target = entry["target"]
            with file.open("rb") as f:
                raw = f.read(65537)
            result = evaluate(p, raw.decode("utf-8", errors="replace"), target)
        rows.append({"id": label, "kind": p["kind"], "level": label.split("-")[1],
                     **result})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projects", type=Path, help="projects.jsonl or districts.jsonl")
    parser.add_argument("answers", type=Path, help="one <id>.json file per project")
    parser.add_argument("--targets", type=Path, help="optional trusted targets.jsonl")
    parser.add_argument("--out", type=Path, help="write project-level feedback")
    args = parser.parse_args()
    data = read_rows(args.projects)
    if not data or len(set(p["id"] for p in data)) != len(data):
        parser.error("Need one or more unique project IDs")
    if not args.answers.is_dir():
        parser.error("Missing answers folder")
    targets = {x["id"]: x for x in read_rows(args.targets)} if args.targets else None
    reports = run(data, args.answers, targets)
    if args.out:
        write_rows(args.out, reports)
    print(compact(summarize(reports)))
