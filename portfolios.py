"""Freeze new, disjoint four-plant projects for a district evaluation."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from district import district_case, solve_district
from generate import make, SIZES
from plant import FIELDS
from suite import digest, read_rows, write_rows


def build(spec):
    size, i, seed = spec
    name = f"district-{size}-{i:03d}"
    plants = [make(k, size, seed, f"{name}-{k}")[0] for k in FIELDS]
    return district_case(name, plants, seed)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path, help="existing suite directory")
    ap.add_argument("--count", type=int, default=4, help="per level")
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()
    dest = args.out
    secret = dest / "nonce.txt"
    salt = secret.read_text(encoding="utf-8") if secret.exists() else "open"
    specs = [(z, i, f"district/{salt}/{i}") for i in range(args.count) for z in SIZES]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        write_rows(dest / "district_vault.jsonl", pool.map(build, specs))
    rows = read_rows(dest / "district_vault.jsonl")
    write_rows(dest / "districts.jsonl", (x["project"] for x in rows))
    write_rows(dest / "district_prompts.jsonl", ({"id": x["project"]["id"], "prompt": x["prompt"]}
                                               for x in rows))
    write_rows(dest / "district_commitments.jsonl", ({"id": x["project"]["id"],
               "project_sha256": digest(x["project"]), "target_sha256": digest(
                   [x["project"], x["target"]])} for x in rows))
    print(f"Froze {len(rows)} district projects in {dest}")
