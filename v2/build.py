"""Build a fresh v2 split. Staged work stays in ignored directories."""
import argparse
import hashlib
import json
import secrets
from pathlib import Path
from v2.audit import independent
from v2.generate import project
from v2.oracle import solve
from v2.simulator import simulate


def encode(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True).encode()


def digest(x):
    return hashlib.sha256(encode(x)).hexdigest()


def specs():
    yield "island-00","demo",(20,10,4,5,2)
    for i in range(4):
        for label,dims in [("yard",(8,8,3,4,3)),("district",(14,10,4,5,2)),
                           ("island",(22,12,5,6,1))]:
            if label=="island" and i==0:
                continue
            yield f"{label}-{i:02d}",f"rb2/{label}/{i}",dims


def generate(args):
    dest=Path("private/v2" if args.private else "build/v2")
    dest.mkdir(exist_ok=True,parents=True)
    salt=""
    if args.private:
        key=dest/"nonce.txt"
        if not key.exists():
            key.write_text(secrets.token_hex(24))
        salt=key.read_text()
    for label,seed,dims in specs():
        if args.private and int(label[-2:])>=2:
            continue
        if args.only and label not in args.only:
            continue
        name=("blind-" if args.private else "")+label
        d=project(seed+salt,*dims)
        d["id"]=name
        file=dest/(name+".json")
        if file.exists():
            old=json.loads(file.read_bytes())
            assert d==old["project"]
            if old["certificate"]["exact"]:
                print(name,"cached",flush=True)
                continue
        cert=solve(d,args.timeout)
        amount,bad,values=independent(d,cert["plan"])
        rep=simulate(d,cert["plan"],True)
        assert not bad and amount==cert["cost"] and values==rep["readings"]
        row={"project":d,"certificate":cert}
        file.write_bytes(encode(row))
        print(name,cert["cost"],cert["lower_bound"],cert["rounds"],cert["seconds"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--private",action="store_true")
    p.add_argument("--only",nargs="+")
    p.add_argument("--timeout",type=int,default=150)
    generate(p.parse_args())
