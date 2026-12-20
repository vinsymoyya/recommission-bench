"""Make reproducible public projects or freeze a fresh, blinded evaluation batch."""
import argparse
import hashlib
import json
import secrets
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from brief import brief
from generate import SIZES, make
from oracle import solve
from plant import FIELDS, grade


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(compact(obj).encode()).hexdigest()


def build_one(spec):
    kind, size, i, nonce = spec
    label = f"{kind}-{size}-{i:03d}"
    seed = i if nonce is None else f"{nonce}/{i}"
    p, gold, solution = make(kind, size, seed, label)
    return {"project": p, "prompt": brief(p), "target": gold, "solution": solution}


def check_one(row):
    p, gold, solution = (row[k] for k in ("project", "target", "solution"))
    out = {"id": p["id"], "kind": p["kind"], "level": p["id"].split("-")[1]}
    for label, mode in (("exact", {}), ("low_capital", {"cheapest": True}),
                        ("perfect_information", {"clairvoyant": True})):
        result = solve(p, **mode) if mode else (gold, solution)
        check = grade(p, result[1] if result else None, gold)
        out[label] = check["pass"]
        out[label + "_feasible"] = bool(check.get("B") and check["B"]["feasible"])
        out[label + "_a_opt"] = bool(check.get("A", {}).get("optimal"))
        out[label + "_completed"] = result is not None
    out["copy_incumbent"] = grade(p, {"A": solution["A"], "B": solution["A"]}, gold)["pass"]
    return out


def write_rows(file, data):
    with Path(file).open("w", encoding="utf-8", newline="\n") as f:
        for x in data:
            f.write(compact(x) + "\n")
            f.flush()


def read_rows(file):
    with Path(file).open(encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path)
    ap.add_argument("--count", type=int, default=12, help="per family and scale")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--blind", action="store_true")
    ap.add_argument("--baselines", action="store_true")
    args = ap.parse_args()
    if args.count < 1 or args.workers < 1:
        ap.error("count and workers must be positive")
    dest = args.out
    dest.mkdir(parents=True, exist_ok=False)
    nonce = secrets.token_hex(24) if args.blind else None
    if nonce:
        (dest / "nonce.txt").write_text(nonce, encoding="utf-8")
    specs = [(k, z, i, nonce) for i in range(args.count) for z in SIZES for k in FIELDS]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        write_rows(dest / "vault.jsonl", pool.map(build_one, specs))
        rows = read_rows(dest / "vault.jsonl")
        if len({digest(x["project"]["paths"]) for x in rows}) != len(specs):
            raise ValueError("repeated project paths")
        write_rows(dest / "projects.jsonl", (x["project"] for x in rows))
        write_rows(dest / "prompts.jsonl", ({"id": x["project"]["id"], "prompt": x["prompt"]}
                                          for x in rows))
        write_rows(dest / "commitments.jsonl", ({"id": x["project"]["id"],
                    "project_sha256": digest(x["project"]), "target_sha256": digest(
                        [x["project"], x["target"]])} for x in rows))
        print(f"Froze {len(rows)} projects in {dest}", flush=True)
        if args.baselines:
            write_rows(dest / "baselines.jsonl", pool.map(check_one, rows))
            print("Baseline replay finished.")


if __name__ == "__main__":
    main()
