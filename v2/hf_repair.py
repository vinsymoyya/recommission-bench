"""Package a private HF GPU worker with only public examples. Grade offline."""
import inspect
import json
import sys
from pathlib import Path
import execution
from v2 import incidents,hf_worker
from v2.pack import MODELS

DRIVER = """
os.environ.update(HF_HUB_DISABLE_XET="1",HF_HUB_DOWNLOAD_TIMEOUT="180",
                  HF_HUB_DISABLE_PROGRESS_BARS="1",HF_HUB_DISABLE_IMPLICIT_TOKEN="1")
TOKENS = 8192
print("Boot",REPO,REVISION,flush=True)
assert execute("def solve(D): return [1+1]",{})["plan"]==[2]
predict,version = setup_gguf(REPO,REVISION,FILE) if FILE else setup_transformers(REPO,REVISION)
for task in PUBLIC:
    usage,events,history = [],[],[]
    t0 = time.monotonic()
    def ask(q):
        history.append(dict(role="user",content=q))
        msg,out,inputs,finish = predict(history)
        usage.append(dict(out=out,inputs=inputs,finish=finish))
        history.append(dict(role="assistant",content=msg))
        return msg
    def log(event):
        events.append(event)
        print(task,event,flush=True)
    src = attempt(task,ask,execute,log)
    row = dict(model=REPO,revision=REVISION,file=FILE,task=task,usage=usage,events=events,
               settings=dict(backend="ollama" if FILE else "transformers",max_tokens=TOKENS),
               engine=version,prompt=digest(prompt(task)),source=src,
               seconds=round(time.monotonic()-t0,1))
    Path("/kaggle/working/"+task+".json").write_text(json.dumps(row,indent=2))
"""


def pack(key):
    name = "repair-"+key
    folder = Path("build")/("v2-"+name)
    folder.mkdir(exist_ok=True,parents=True)
    src = "\n".join([inspect.getsource(incidents),inspect.getsource(execution).split("def source_text")[0],
                     inspect.getsource(hf_worker).split("def trial(")[0],
                     "REPO,REVISION,FILE="+repr(MODELS[key]),DRIVER])
    compile(src,"repairs.py","exec")
    meta = dict(id="vinsymoyya/recommissionbench-v2-"+name,title="RecommissionBench v2 "+name,
                code_file="repairs.py",language="python",kernel_type="script",is_private=True,
                enable_gpu=True,enable_internet=True,dataset_sources=[],kernel_sources=[],competition_sources=[])
    (folder/"repairs.py").write_text(src,encoding="utf8")
    (folder/"kernel-metadata.json").write_text(json.dumps(meta,indent=2))


if __name__=="__main__":
    for key in sys.argv[1:]:
        pack(key)
