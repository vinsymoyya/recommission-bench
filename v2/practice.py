"""Print a participant brief or grade a local Python repair against a new practice split."""
import argparse
from collections import Counter
import json
from pathlib import Path

from audit_tools import worker,run
from v2.incidents import PUBLIC, EXPECTED, prompt, extract, normalize
from v2.vault import grade,manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task",choices=PUBLIC)
    parser.add_argument("submission",type=Path,nargs="?")
    args = parser.parse_args()
    if not args.submission:
        print(prompt(args.task))
        return
    folder = Path("build/practice")
    if not (folder/"cases.json").exists():
        parser.error("Generate fresh checks with python -m v2.vault --practice")
    cases = json.loads((folder/"cases.json").read_bytes())
    if manifest(cases)!=json.loads((folder/"manifest.json").read_bytes()):
        parser.error("Practice checks do not match the manifest")
    code = extract(args.submission.read_text(encoding="utf-8-sig"))
    with worker() as proc:
        try:
            def execute(src,d):
                return run(proc,src,d)
            if execute("def solve(D): return [2]",{}).get("plan")!=[2]:
                raise RuntimeError("Offline tool unavailable")
            actual = normalize(execute(code,PUBLIC[args.task]),len(EXPECTED[args.task]))
            result = grade(args.task,code if actual is not None else None,cases[args.task],execute)
        finally:
            proc.stdin.close()
    counts = Counter(c["verdict"] for c in result["checks"])
    print(json.dumps(dict(split="practice",task=args.task,example=actual==EXPECTED[args.task],
                          status=result["status"],counts=counts),indent=2))


if __name__=="__main__":
    main()
