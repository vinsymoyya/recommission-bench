"""Matched pilot. Local PLE dev volume required. Only the host sees credentials.

Benchmark code executes in disposable offline containers with no host mount.
The PLE verifier receives a copy of the artifact, never the agent's process.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from urllib import request, error
from execution import source_text, normalize
from district import assess
from suite import read_rows

IMAGE = os.environ.get("PLE_WIND_IMAGE", "plebench-task-wind-diaphragm-shear:dfed9cf89295d2437faa")
VOLUME = os.environ.get("PLE_VOLUME", "ple-dev-9ca4de831267")
TASK = "wind-diaphragm-shear"
ROOT = "/filesystem/final_batch4__structural_task5_wind_diaphragm_shear__blind"
ID = "district-stress-000"
DOCKER = ["docker", "run", "--rm", "--network=none", "--cap-drop=ALL",
          "--security-opt=no-new-privileges", "--cpus=1", "--memory=1536m",
          "--pids-limit=64", "--log-driver=none"]
LIMIT = 6
OUT = 24000


def command(args, data=b"", timeout=120):
    return subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, check=True).stdout


def task_instruction():
    mount = f"type=volume,source={VOLUME},target=/pinned,readonly"
    return command(DOCKER+["--mount",mount,"--entrypoint","cat",IMAGE,
                           f"/pinned/tasks/{TASK}/instruction.md"]).decode()


def verifier(blob):
    # The original tests run unchanged. The image has identical dependency pins.
    mount = f"type=volume,source={VOLUME},volume-subpath=tasks/{TASK}/tests,target=/tests,readonly"
    setup = """import sys, pathlib, subprocess, json, os
P=pathlib.Path
logs=P('/logs/verifier')
logs.mkdir(parents=True,exist_ok=True)
P('/logs/artifacts').mkdir(parents=True,exist_ok=True)
out=P(sys.argv[1])/'output/submission.zip'
data=sys.stdin.buffer.read()
if data: out.write_bytes(data)
rc=subprocess.run(['bash','/tests/test.sh'],stdout=sys.stderr,stderr=sys.stderr).returncode
reward=logs/'reward.txt'
metric=logs/'metrics.json'
metrics=json.loads(metric.read_text()) if metric.exists() else {}
response={'score':float(reward.read_text()) if reward.exists() else None,
          'exec_status':metrics.get('exec_status',metrics.get('status')),
          'valid':metrics.get('valid'),'rc':rc,'failed':(logs/'GRADER_FAILED.txt').exists()}
paper=logs/'paper_score.json'
if paper.exists():
    record=json.loads(paper.read_text())
    response['items']=record['items']
    response['note']=record['note']
    response['parse_ok']=metrics.get('parse_ok')
    response['register_void']=bool((metrics.get('register') or {}).get('voided'))
    from collections import Counter
    for key in ['failed','unregistered']:
        response[key+'_counts']=dict(Counter(f for s in (metrics.get('scenarios') or {}).values()
                                             for f in set(s.get(key) or [])))
print(json.dumps(response))"""
    return json.loads(command(DOCKER+["-i","--mount",mount,"--entrypoint","python3",IMAGE,
                                      "-I","-c",setup,ROOT],blob,timeout=1450))


def get(p):
    return next(r for r in read_rows(p) if r["id"] == ID)


def package_control(folder):
    """Remove only unrelated ZIP entries. Do not synthesize missing files or values."""
    files = ["lateral_schedule.xlsx","diaphragm_plan.dxf","constraint_register.xlsx",
             "calculations.pdf","design_basis.md"]
    source = folder/"submission.zip"
    out = {"available":False}
    if source.is_file():
        try:
            package = BytesIO()
            with ZipFile(source) as z, ZipFile(package,"w") as target:
                if all(z.namelist().count(n)==1 for n in files) and sum(
                        z.getinfo(n).file_size for n in files)<=32*1024*1024:
                    for name in files:
                        target.writestr(name,z.read(name))
                    out = {"available":True, "extra_entries":len(z.namelist())-5}
            if out["available"]:
                out["grader"]=verifier(package.getvalue())
        except BadZipFile:
            out["invalid_zip"]=True
    (folder/"packaging.json").write_text(json.dumps(out,indent=2),encoding="utf8")
    return out


def chat(cfg, model, messages, limit):
    api=cfg["MODEL_PROXY_URL"].rstrip("/")+"/openapi/v1/chat/completions"
    body={"model":model,"messages":messages,"max_tokens":limit}
    req=request.Request(api, data=json.dumps(body).encode(), headers={
        "Content-Type":"application/json","Authorization":"Bearer "+cfg["MODEL_PROXY_API_KEY"]})
    try:
        with request.urlopen(req,timeout=500) as res:
            out=json.load(res)
    except error.HTTPError as ex:
        msg=ex.read().lower()
        reason = "quota" if b"quota" in msg else f"http_{ex.code}"
        raise RuntimeError(reason) from None
    choice=out["choices"][0]
    return (choice["message"].get("content") or "", out.get("usage",{}),
            choice.get("finish_reason"),out.get("model"))


INTRO = """You have a real offline Python workspace with scipy, numpy, openpyxl,
ezdxf, reportlab, pdfplumber and pymupdf. Each response is executed as Python
source in a new interpreter. Files persist between calls in the same directory.
Use interactive Python to inspect the data, compute and write the deliverable.
Only Python code, optionally in a Python fence. Print compact diagnostics.
You have six calls and 24000 total reported output tokens, at most 8192 each.
The runner returns up to 6000 bytes of stdout and errors per call.
Execute your solution, don't just describe it. Once satisfied, print DONE on
its own line. Your last saved artifact will be graded offline. No grader feedback.
"""
RC = """The following JSON output instructions concern a Python return value.
D is already loaded from the project data shown below. You may implement solve(D),
call submit(plan), or set answer=plan. These automatically write answer.json.
You may instead write answer.json yourself. Use the given D, do not retype the inputs.
"""
PRE = """import json,os
D=json.load(open('district.json'))
def submit(plan):
    with open('answer.json','w') as f:
        json.dump(plan,f,default=lambda x:x.tolist())
"""
POST = """
if 'answer' in globals():submit(answer)
elif callable(globals().get('solve')) and not os.path.isfile('answer.json'):submit(solve(D))
elif 'A' in globals() and 'B' in globals():submit(dict(A=A,B=B))
"""


def evaluate(model, track, cfg, folder, extended=False):
    ple = track == "ple"
    path = ROOT if ple else "/tmp"
    item = "output/submission.zip" if ple else "answer.json"
    body = task_instruction() if ple else RC+get("data/prompts.jsonl")["prompt"]
    turns, total, cap = (10, 40000, 24576) if extended else (LIMIT, OUT, 8192)
    prompt = INTRO+body
    if extended:
        prompt = prompt.replace("six calls and 24000","ten calls and 40000").replace(
            "at most 8192","at most 24576")
        prompt = ("Start writing Python promptly. Delegate calculations to the interpreter.\n"
                  + prompt)
    chatlog = [{"role":"user","content":prompt}]
    start=time.monotonic()
    entry={"task":TASK if ple else ID,"model":model,"actions":[], "extended":extended,
           "prompt_sha256":hashlib.sha256(prompt.encode()).hexdigest()}
    opts = [] if ple else ["--tmpfs","/filesystem:rw,size=32m"]
    container = command(DOCKER+["-d","--user","65534:65534","-w",path,"-e","HOME=/tmp",
                               "--tmpfs","/tmp:rw,nosuid,nodev,size=300m",*opts,
                               "--entrypoint","sleep",IMAGE,"2400"]).decode().strip()
    run = ["docker","exec","-i",container]
    used=0
    try:
        if not ple:
            command(run+["python3","-c","import sys;open('district.json','wb').write(sys.stdin.buffer.read())"],
                    json.dumps(get("data/districts.jsonl")).encode())
        for i in range(turns):
            if used>=total or time.monotonic()-start > 1800:
                break
            try:
                raw,usage,finish,actual=chat(cfg,model,chatlog,min(total-used,cap))
            except Exception as exc:
                entry["service_error"]=str(exc) if type(exc) is RuntimeError else type(exc).__name__
                break
            used+=usage.get("completion_tokens",0)
            code=source_text(raw)
            event={"turn":i+1,"model":actual,"output_tokens":usage.get("completion_tokens"),
                   "input_tokens":usage.get("prompt_tokens"),"finish":finish,
                   "code_chars":len(code)}
            entry["actions"].append(event)
            if not code:
                entry["empty_answer"]=True
                if extended and used < total:
                    chatlog.append({"role":"user", "content":"No Python was returned. Send a runnable script now."})
                    continue
                break
            script = code if ple else PRE+"\n"+code+"\n"+POST
            # Bound combined output in the container, not by post-processing on the host.
            wrapper = """import subprocess,sys,tempfile
with tempfile.TemporaryFile() as f:
    p=subprocess.run(['timeout','100','python3','-B','-'],input=sys.stdin.buffer.read(),stdout=f,stderr=f)
    n=f.tell()
    f.seek(0)
    print(p.returncode,flush=True)
    if n<=6000: sys.stdout.buffer.write(f.read())
    else:
        sys.stdout.buffer.write(f.read(4000)+b' ... truncated ... ')
        f.seek(-1950,2)
        sys.stdout.buffer.write(f.read())"""
            output=command(run+["python3","-I","-c",wrapper],script.encode(),145)
            rc,_,text=output.partition(b"\n")
            event["exit"]=int(rc.strip())
            text=text.decode("utf8","replace")
            ready=command(run+["python3","-I","-c",
                "import pathlib,sys; f=pathlib.Path(sys.argv[1]);print(int(f.is_file() and not f.is_symlink() and f.stat().st_size>0))",item]).strip()==b"1"
            event["saved"]=ready
            print(model,track,i+1,event["exit"],ready,used,flush=True)
            if ready and "DONE" in text.splitlines():
                break
            chatlog.extend([{"role":"assistant","content":raw},{"role":"user","content":
                f"Python result (exit {event['exit']}, artifact present {ready}):\n{text}\n"
                f"Remaining calls {turns-i-1}. Return executable Python."}])
        reader="""import sys, pathlib
f=pathlib.Path(sys.argv[1])
if f.is_file() and not f.is_symlink() and f.stat().st_size<=32*1024*1024:
    sys.stdout.buffer.write(f.read_bytes())"""
        artifact = command(run+["python3","-I","-c",reader,item])
    finally:
        try:
            command(["docker","stop","-t","1",container],timeout=150)
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
            # A cleanup delay must not erase a submitted artifact. All containers
            # have --rm and a finite lifetime even if the Docker client stalls.
            entry["cleanup_delayed"]=True
    entry["wall_seconds"]=round(time.monotonic()-start,2)
    entry["bytes"]=len(artifact)
    entry["artifact_sha256"]=hashlib.sha256(artifact).hexdigest() if artifact else None
    if artifact:
        (folder/Path(item).name).write_bytes(artifact)
    if ple:
        entry["grader"]=verifier(artifact)
    else:
        project=get("data/districts.jsonl")
        try:
            plan=normalize(json.loads(artifact),project)
        except (ValueError,RecursionError):
            plan=None
        entry["grader"]=assess(project,plan,get("evaluation/targets.jsonl")["target"]) if plan else None
    return entry


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("track",choices=["rc","ple","smoke","package"])
    parser.add_argument("--model")
    parser.add_argument("--config",type=Path)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--extended",action="store_true")
    a=parser.parse_args()
    if a.track=="smoke":
        print(len(task_instruction()),verifier(b""))
    elif a.track=="package":
        print(package_control(a.out))
    else:
        cfg=dict(line.split("=",1) for line in a.config.read_text().splitlines()
                 if "=" in line and not line.startswith("#"))
        a.out.mkdir(exist_ok=False,parents=True)
        result=evaluate(a.model,a.track,cfg,a.out,a.extended)
        (a.out/"summary.json").write_text(json.dumps(result,indent=2),encoding="utf8")
        print(result["model"],result.get("service_error"),result["grader"])
