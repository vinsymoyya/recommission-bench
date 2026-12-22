"""Compile a standalone tool by reusing the tested v1 Linux interpreter boundary."""
import inspect
import json
import subprocess
import sys
import tempfile
import execution
from v2 import simulator, study

HELPERS = '''
def polish(x):
    x=vector(x,D)
    if x is None:
        raise ValueError("one bid index per block required")
    changed=True
    def rank(x):
        r=check(x)
        return r["violations"],r["cost"]
    while changed:
        changed=False
        for i,menu in enumerate(D["bids"]):
            old=rank(x)
            bestmove=x
            for j in range(len(menu)):
                if x[i]==j:
                    continue
                new=x[:i]+[j]+x[i+1:]
                score=rank(new)
                if score<old:
                    old,bestmove=score,new
            if x!=bestmove:
                changed=True
                x=bestmove
    return x

def submit(x):
    cand=vector(x,D)
    if cand is None:
        raise ValueError("one valid bid index per block required")
    submitted[:]=[prefer(D,submitted[0] if submitted else None,cand)]
    return check(cand)
'''


def build_child():
    # Imports precede sandbox activation. Model code is executed only afterwards.
    src=execution.CHILD
    src=src.replace("resource.setrlimit(resource.RLIMIT_CORE", """
try:
    import numpy as np
    import scipy.optimize as opt
    import scipy.sparse as sparse
    from scipy.optimize import Bounds, LinearConstraint, milp
    import scipy.optimize._highspy
except ImportError:
    pass
resource.setrlimit(resource.RLIMIT_CORE""")
    src=src.replace("90, 92","180, 182").replace("768 << 20","3072 << 20")
    src=src[:src.index("def submit(")] + inspect.getsource(simulator) + "\n" + \
        inspect.getsource(study.prefer) + HELPERS + "\n" + src[src.index("ns = {"):]
    src=src.replace('ns["__name__"]', '''ns.update({k:globals()[k] for k in
    ("np","opt","milp","Bounds","LinearConstraint","sparse","check","polish","simulate",
     "random","time","re","statistics","deque","bisect") if k in globals()})
ns["best"]=settings["best"]
ns["__name__"]''')
    src=src.replace('if result is None and "A" in ns and "B" in ns:', '''if result is None and "plan" in ns:
            result=ns["plan"]
        if hasattr(result,"tolist"):
            result=result.tolist()
        if result is None and "A" in ns and "B" in ns:''')
    return src


CHILD=build_child()


def run_code(source,project,best):
    with tempfile.TemporaryDirectory() as work, tempfile.TemporaryFile() as out:
        try:
            proc=subprocess.run([sys.executable,"-I","-B","-c",CHILD],
                 input=json.dumps(dict(source=source,project=project,best=best)).encode(),
                 env={"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1",
                      "HIGHS_THREADS":"1"},cwd=work,close_fds=True,timeout=205,
                 stdout=out,stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return {"runtime":"execution time limit"}
        out.seek(0)
        data=out.read(524288).decode("utf8","replace").splitlines()
        if not data or data[0]!="READY":
            raise RuntimeError("Isolated Python unavailable")
        if proc.returncode or len(data)!=2:
            return {"runtime":"No usable program result","exit":proc.returncode}
        try:
            reply=json.loads(data[1])
            return reply if type(reply) is dict else {"runtime":"invalid result"}
        except (ValueError,RecursionError):
            return {"runtime":"invalid result"}


def self_test(project):
    x=project["start"]
    smoke="""print('check',check(best)['cost'])
try:
    open('no-access.txt','w')
    raise RuntimeError('filesystem enabled')
except PermissionError:
    pass
submit(best)
"""
    r=run_code(smoke,project,x)
    if r.get("plan")!=x:
        raise RuntimeError("Sandbox self-test failed")
    extra=run_code("answer=int(milp([1.],integrality=[1],bounds=Bounds([1],[2])).fun)",project,x)
    base="Python standard library including math, itertools, functools, collections, random and time"
    return base+(", numpy as np, scipy.optimize as opt, scipy.sparse as sparse, milp, Bounds, LinearConstraint" if extra.get("plan")==1 else "")


def standalone():
    return "\n".join(["import json, re, hashlib, subprocess, tempfile, sys",
                      inspect.getsource(simulator),
                      inspect.getsource(study).replace("from v2.simulator import simulate, vector",""),
                      "CHILD="+repr(CHILD),inspect.getsource(run_code),inspect.getsource(self_test)])
