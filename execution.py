"""CPU-only Python execution adapter for the hosted district task.

Run only in an ephemeral offline Linux worker. The child receives the submitted
source and public inputs. It has no environment secrets, tests or targets.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

# Standard library modules preloaded before access to files is disabled.
CHILD = r'''
import contextlib, ctypes, io, json, math, os, resource, sys, traceback
import array, bisect, collections, copy, dataclasses, decimal, enum, fractions
import functools, heapq, itertools, operator, random, re, statistics, time, typing
import pprint, string, queue, inspect, numbers, types, platform, ast, textwrap
from collections import defaultdict, Counter, deque
from functools import lru_cache, cache
from itertools import product

if sys.platform != "linux" or platform.machine() != "x86_64":
    raise RuntimeError("Unsupported execution worker")
settings = json.load(sys.stdin)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_CPU, (90, 92))
resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (512 << 10, 512 << 10))

# Fail closed. Allow only basic I/O on inherited descriptors, memory, process
# identity, clocks, signals and termination. No filesystem opens or networking.
class Insn(ctypes.Structure):
    _fields_ = [("code",ctypes.c_ushort), ("yes",ctypes.c_ubyte),
                ("no",ctypes.c_ubyte), ("value",ctypes.c_uint)]
class Program(ctypes.Structure):
    _fields_ = [("size",ctypes.c_ushort), ("filter",ctypes.POINTER(Insn))]
allow = [0,1,3,5,8,9,10,11,12,13,14,15,16,24,25,28,35,39,60,63,96,98,99,
         102,104,107,108,158,186,202,228,229,230,231,318]
ops = [(32,0,0,4),(21,1,0,0xc000003e),(6,0,0,0x80000000),(32,0,0,0)]
for num in allow:
    ops += [(21,0,1,num),(6,0,0,0x7fff0000)]
ops += [(6,0,0,0x50001)]
buf = (Insn*len(ops))(*(Insn(*row) for row in ops))
program = Program(len(buf),buf)
lib = ctypes.CDLL(None, use_errno=True)
if lib.prctl(38,1,0,0,0) or lib.prctl(22,2,ctypes.byref(program),0,0):
    raise RuntimeError("Sandbox policy unavailable")
print("READY",flush=True)
D = d = project = data = settings["project"]
submitted = []
def submit(*args):
    submitted.append(args[0] if len(args)==1 else dict(A=args[0], B=args[1]))
    return submitted[-1]
ns = {k:v for k,v in globals().copy().items() if k in (
    "D","d","project","data","submit","math","collections","functools","json",
    "itertools","copy","heapq","Counter","defaultdict","cache","lru_cache","product")}
ns["__name__"]="__main__"
log = io.StringIO()
try:
    with contextlib.redirect_stdout(log):
        exec(compile(settings["source"],"solver.py","exec"),ns)
        result = ns.get("answer",ns.get("result"))
        if not submitted and callable(ns.get("solve")):
            result = ns["solve"](D)
        if submitted:
            result = submitted[-1]
        if result is None and "A" in ns and "B" in ns:
            result = dict(A=ns["A"],B=ns["B"])
        if not isinstance(result,(list,tuple,dict)) and log.getvalue().strip():
            try:
                result=json.loads(log.getvalue().strip().splitlines()[-1])
            except ValueError:
                pass
        payload = json.dumps({"plan":result, "log":log.getvalue()[-1000:]},allow_nan=False)
    print(payload)
except BaseException as error:
    where=traceback.extract_tb(error.__traceback__,limit=-3)
    print(json.dumps({"runtime":str([(f.name,f.lineno) for f in where])+" "+
        type(error).__name__+": "+str(error)[:500], "log":log.getvalue()[-700:]}))
'''


def execute(source, project):
    with tempfile.TemporaryDirectory() as work, tempfile.TemporaryFile() as out:
        try:
            proc = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", CHILD],
                                  input=json.dumps({"source": source, "project": project}).encode(),
                                  env={}, cwd=work, close_fds=True, timeout=110,
                                  stdout=out, stderr=subprocess.PIPE)
        except subprocess.TimeoutExpired:
            return {"runtime": "execution time limit"}
        out.seek(0)
        report = out.read(524288).decode("utf8", "replace").splitlines()
        if not report or report[0] != "READY":
            raise RuntimeError("No isolated interpreter. " + proc.stderr.decode("utf8","replace")[-300:])
        if proc.returncode or len(report) != 2:
            return {"runtime": "program ended without a usable result", "exit": proc.returncode}
        try:
            return json.loads(report[1])
        except (ValueError, RecursionError):
            return {"runtime": "invalid interpreter output"}


def source_text(raw):
    raw = raw.strip()
    blocks = re.findall(r"```(?:py(?:thon)?[0-9]*|)\s*\n(.*?)```", raw, re.S | re.I)
    return "\n".join(blocks).strip() if blocks else raw


def normalize(plan, project):
    """Remove representation differences only. Never impute a physical decision."""
    if isinstance(plan, list) and len(plan) == 2:
        plan = dict(zip("AB", plan))
    if not isinstance(plan, dict):
        return None
    def numbers(obj):
        if type(obj) is float and obj.is_integer():
            return int(obj)
        if isinstance(obj, list):
            return [numbers(v) for v in obj]
        return obj
    try:
        answer = {}
        for phase in "AB":
            sites = plan.get(phase, plan.get(phase.lower()))
            if isinstance(sites, dict):
                sites = [sites[s["kind"]] for s in project["plants"]]
            if not isinstance(sites, list) or len(sites) != len(project["plants"]):
                return None
            answer[phase] = []
            for site, spec in zip(sites, project["plants"]):
                if isinstance(site, list) and len(site) == 2:
                    site = dict(zip(("kit", "dispatch"), site))
                if not isinstance(site, dict):
                    return None
                kit, paths = numbers(site["kit"]), numbers(site["dispatch"])
                if (not isinstance(kit, list) or len(kit)!=4 or
                        not all(type(i) is int and 0 <= i < len(cat)
                                for i, cat in zip(kit, spec["catalog"])) or
                        not isinstance(paths, list) or len(paths)!=len(spec["paths"]) or
                        not all(isinstance(q,list) and len(q)==len(rows)
                                and all(type(n) is int for n in q)
                                for q,rows in zip(paths,spec["paths"]))):
                    return None
                answer[phase].append({"kit":kit,"dispatch":paths})
        return answer
    except (KeyError, ValueError, TypeError, RecursionError):
        return None
