"""Recheck complete plans that miss an objective and quantify the gap by split.

Use only with local model exports and a matching version of tools.csv.
No per-project records or inputs from the holdout are exported.
"""
import argparse
import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from audit_tools import cases, worker, run, grade, save_csv
from execution import source_text


def one(arg):
    code, item = arg
    _, project, gold = item
    with worker() as proc:
        try:
            reply = run(proc, code, project)
        finally:
            proc.stdin.close()
    cat, result, _ = grade(reply,project,gold)
    if cat == "above_optimum":
        phase = "B" if result["A"]["optimal"] else "A"
        # Compare B only if the original kit is the specified optimum.
        gap = result[phase]["cost"]-gold[phase]
        assert gap > 0
        return cat, phase, gap
    return cat, "", 0


def recheck(entry, root, vault, split, workers, changed_only=False):
    file, = (root/entry["model"]/entry["run"]).glob("*.run.json")
    obj = json.loads(file.read_text(encoding="utf8"))
    chats = [x for c in obj["conversations"] for x in c.get("requests",[])]
    choice = chats[int(entry["selected_turn"])-1]
    source = source_text(choice["contents"][-1]["parts"][0]["text"])
    assert hashlib.sha256(source.encode()).hexdigest() == entry["source_sha256"]
    if changed_only:
        # Post-hoc diagnostic only. Never include it in any model score.
        assert entry["source_sha256"] == "87d30414122de3d5a8a499e7f024d2656ecacc6dc5317b50702da5dd2eed5ef3"
        term = 'for j in range(4)) + sum(o["labor"]'
        assert source.count(term) == 1
        source = source.replace(term,'for j in ch) + sum(o["labor"]')
    inputs = [(source,item) for item in cases(vault) if item[0]==split]
    assert inputs
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(one,inputs))
    row = dict(model=entry["model"],run=entry["run"],split=split,
               variant="diagnostic_changed_only" if changed_only else "original",n=len(inputs),
               exact=sum(c=="exact" for c,_,_ in results),
               other=sum(c not in ("exact","above_optimum") for c,_,_ in results))
    for phase in "AB":
        gaps = [gap for _,p,gap in results if p==phase]
        row["above_"+phase]=len(gaps)
        row["excess_"+phase]=sum(gaps)
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("runs",type=Path)
    ap.add_argument("models",nargs="+")
    ap.add_argument("--vault",type=Path)
    ap.add_argument("--split",choices=("public","held_out"),default="public")
    ap.add_argument("--workers",type=int,default=2)
    ap.add_argument("--changed-only",action="store_true")
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--scores",type=Path,default=Path("evaluation/tools.csv"))
    a = ap.parse_args()
    with a.scores.open(encoding="utf8") as f:
        index = {row["model"]:row for row in csv.DictReader(f)}
    rows = []
    for name in a.models:
        row = recheck(index[name],a.runs,a.vault,a.split,a.workers,a.changed_only)
        rows.append(row)
        print(row, flush=True)
    save_csv(a.out,rows)
