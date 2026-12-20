"""Export model-free metadata from local paired runs and the ZIP control."""
import argparse
import hashlib
import json
from pathlib import Path
from audit_tools import save_csv


def collect(root):
    rows, checks = [], []
    for path in sorted(root.glob("*/*/summary.json")):
        if path.parents[1].name not in ("matched", "extended"):
            continue
        entry = json.loads(path.read_text(encoding="utf8"))
        acts = entry["actions"]
        grade = entry.get("grader") or {}
        is_ple = entry["task"] == "wind-diaphragm-shear"
        if entry["bytes"]:
            file = path.with_name("submission.zip" if is_ple else "answer.json")
            assert hashlib.sha256(file.read_bytes()).hexdigest() == entry["artifact_sha256"]
        package = path.with_name("packaging.json")
        control = json.loads(package.read_text(encoding="utf8")) if package.exists() else {}
        cleaned = control.get("grader", {})
        if cleaned:
            assert grade["score"] == cleaned["score"] and grade["valid"] == cleaned["valid"]
            assert not grade["failed"] and not cleaned["failed"]
            for key in ("failed", "unregistered"):
                for family, n in sorted(cleaned[key+"_counts"].items()):
                    checks.append(dict(model=entry["model"],budget=path.parents[1].name,
                                       status=key,family=family,scenarios=n,total=cleaned["items"]))
        if entry.get("service_error"):
            status = "interrupted_" + entry["service_error"]
        elif not entry["bytes"]:
            status = "no_artifact" if any(a["code_chars"] for a in acts) else "no_python"
        elif is_ple:
            if not grade["valid"] or not cleaned.get("parse_ok"):
                status = "invalid_artifact"
            elif cleaned.get("register_void"):
                status = "void_register"
            else:
                status = "graded"
        else:
            status = "graded" if grade else "incomplete_plan"
        rows.append(dict(model=entry["model"],budget=path.parents[1].name,task=entry["task"],
                         calls=len(acts),executions=sum("exit" in a for a in acts),
                         output_tokens=sum(a["output_tokens"] or 0 for a in acts),
                         agent_seconds=entry["wall_seconds"],artifact_bytes=entry["bytes"],
                         status=status,official_script_reward=grade.get("score",""),
                         district_pass=grade.get("pass",""),valid=grade.get("valid",""),
                         extra_zip_entries=control.get("extra_entries",""),
                         repacked_reward=cleaned.get("score",""),
                         prompt_sha256=entry["prompt_sha256"],artifact_sha256=entry["artifact_sha256"]))
    return rows, checks


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("runs", type=Path)
    ap.add_argument("--out", type=Path, default=Path("evaluation"))
    args = ap.parse_args()
    rows, checks = collect(args.runs)
    args.out.mkdir(exist_ok=True, parents=True)
    save_csv(args.out/"matched.csv",rows)
    save_csv(args.out/"wind_checks.csv",checks)
    print(len(rows), "trial records and",len(checks),"wind check counts")
