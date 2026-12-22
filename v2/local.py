"""Two independent HF models, public Python feedback and deferred hidden grading."""
import argparse
import json
import time
import urllib.request
from pathlib import Path

from audit_tools import worker,run
from v2.incidents import PUBLIC, attempt, digest, prompt

MODELS = {"lfm":"rcb-lfm25-instruct:latest","qwen":"hf.co/unsloth/Qwen3.5-2B-GGUF:UD-Q4_K_XL"}
BASE = "http://127.0.0.1:11434/api/"


def api(route,body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE+route,data=data,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=900) as response:
        return json.load(response)


def trial(name,task,execute,path):
    model = MODELS[name]
    installed = next(m for m in api("tags")["models"] if m["name"]==model)
    usage,events,history = [],[],[]
    settings = dict(model=model,stream=False,keep_alive=120,
                    options=dict(temperature=0,seed=42,num_ctx=8192,num_thread=3,num_predict=1536))
    if name=="qwen":
        settings["think"] = False
    start = time.monotonic()

    def ask(q):
        history.append(dict(role="user",content=q))
        reply = api("chat",dict(settings,messages=history))
        content = reply["message"]["content"]
        usage.append(dict(out=reply.get("eval_count"),inputs=reply.get("prompt_eval_count"),
                          finish=reply.get("done_reason")))
        history.append(dict(role="assistant",content=content))
        return content

    def log(item):
        events.append(item)
        print(name,task,item["turn"],item["status"],usage[-1],flush=True)

    source = attempt(task,ask,execute,log)
    result = dict(task=task,model=model,settings=settings,engine=api("version")["version"],
                  digest=installed["digest"],usage=usage,events=events,prompt=digest(prompt(task)),
                  seconds=round(time.monotonic()-start,1),source=source)
    with path.open("x",encoding="utf8") as f:
        json.dump(result,f,indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names",nargs="+",choices=list(MODELS))
    args = ap.parse_args()
    folder = Path("runs/repairs")
    folder.mkdir(parents=True,exist_ok=True)
    with worker() as proc:
        try:
            def execute(code,d):
                return run(proc,code,d)
            assert execute("def solve(D): return [1+1]",{})["plan"]==[2]
            for name in args.names:
                for task in PUBLIC:
                    path = folder/f"{name}-{task}.json"
                    if not path.exists():
                        trial(name,task,execute,path)
        finally:
            proc.stdin.close()


if __name__=="__main__":
    main()
