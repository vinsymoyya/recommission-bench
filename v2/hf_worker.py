"""GPU/CPU test driver. Used after embedding the target-free interpreter and brief."""
import os
import time
import json
import subprocess
import sys
from pathlib import Path
import urllib.request as url


def ollama_chat(name,local=False):
    def invoke(body):
        req=url.Request("http://127.0.0.1:11434/api/chat",data=json.dumps(body).encode(),
                        headers={"Content-Type":"application/json"})
        with url.urlopen(req,timeout=1550) as res:
            return json.load(res)
    def predict(messages):
        body={"model":name,"messages":messages,"stream":False,
              "options":{"temperature":0,"seed":42,"num_ctx":24576 if not local else 8192,
                         "num_predict":TOKENS if not local else 3072}}
        if local:
            body["keep_alive"]=120
            body["options"]["num_thread"]=3
        response=invoke(body)
        return (response["message"]["content"],response.get("eval_count"),
                response.get("prompt_eval_count"),response.get("done_reason"))
    return predict


def setup_gguf(repo,revision,filename):
    from huggingface_hub import hf_hub_download
    import shutil
    root=Path("/tmp/rcb")
    root.mkdir(exist_ok=True)
    print("Preparing inference engine",flush=True)
    binary=root/"bin/ollama"
    if not binary.exists():
        if not shutil.which("zstd"):
            subprocess.run(["apt-get","update","-qq"],check=True,stdout=subprocess.DEVNULL)
            subprocess.run(["apt-get","install","-y","-qq","zstd"],check=True,stdout=subprocess.DEVNULL)
        subprocess.run(["bash","-o","pipefail","-c",
            "curl -fsSL --retry 3 https://ollama.com/download/ollama-linux-amd64.tar.zst | tar --zstd -xf - -C /tmp/rcb"],check=True)
    print(subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.free","--format=csv"]).decode(),flush=True)
    os.environ.update(OLLAMA_HOST="127.0.0.1:11434",OLLAMA_MODELS=str(root/"cache"),
                      OLLAMA_NO_CLOUD="1",OLLAMA_NUM_PARALLEL="1",OLLAMA_FLASH_ATTENTION="1",
                      OLLAMA_SCHED_SPREAD="1",HOME=str(root))
    proc=subprocess.Popen([str(binary),"serve"],stdout=subprocess.DEVNULL,
                          stderr=(root/"service.log").open("wb"))
    for _ in range(60):
        try:
            version=json.load(url.urlopen("http://127.0.0.1:11434/api/version",timeout=3))
            print("Ollama",version,flush=True)
            break
        except OSError:
            time.sleep(1)
    else:
        raise RuntimeError("engine unavailable")
    print("Downloading pinned GGUF",repo,filename,shutil.disk_usage(root).free,flush=True)
    path=hf_hub_download(repo,filename=filename,revision=revision,cache_dir=str(root/"weights"),token=False)
    model=root/"Modelfile"
    model.write_text("FROM "+str(path)+"\n",encoding="utf8")
    subprocess.run([str(binary),"create","district-solver","-f",str(model)],check=True,
                   stdout=subprocess.DEVNULL,stderr=(root/"import.log").open("wb"))
    print("Model ready",flush=True)
    return ollama_chat("district-solver"),str(version["version"])


def setup_transformers(repo,revision):
    import torch,transformers
    from transformers import AutoTokenizer,AutoModelForCausalLM
    cache="/tmp/rcb-hf"
    print("Inference runtime",transformers.__version__,torch.__version__,torch.cuda.device_count(),flush=True)
    assert torch.cuda.is_available()
    params=dict(cache_dir=cache,token=False,trust_remote_code=False,revision=revision)
    tokenizer=AutoTokenizer.from_pretrained(repo,**params)
    model=AutoModelForCausalLM.from_pretrained(repo,torch_dtype=torch.float16,
                  device_map="auto",use_safetensors=True,**params)
    model.eval()
    print("Loaded",repo,flush=True)
    def predict(messages):
        text=tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True,
                                           enable_thinking=False)
        x=tokenizer(text,return_tensors="pt",add_special_tokens=False).to(model.device)
        with torch.inference_mode():
            tokens=model.generate(**x,max_new_tokens=TOKENS,do_sample=False,
                                  pad_token_id=tokenizer.eos_token_id)[0,x.input_ids.shape[1]:]
        return tokenizer.decode(tokens,skip_special_tokens=True),len(tokens),x.input_ids.shape[1],(
                "length" if len(tokens)==TOKENS else "end")
    return predict,transformers.__version__


def trial(project,optimum,predict,run,libraries,meta,folder):
    history=[]
    events=[]
    usage=[]
    start=time.monotonic()
    def ask(question):
        history.append({"role":"user","content":question})
        print("Model call",len(usage)+1,flush=True)
        code,count,inputs,stop=predict(history)
        usage.append(dict(out=count,inputs=inputs,finish=stop))
        history.append({"role":"assistant","content":code})
        return code
    def log(rec):
        events.append(rec)
        print(json.dumps(rec),flush=True)
        persist()
    def persist():
        record=dict(**meta,project=project["id"],libraries=libraries,
             prompt_hash=hashlib.sha256(brief(project,optimum*1005//1000,libraries).encode()).hexdigest(),
             events=events,usage=usage,seconds=round(time.monotonic()-start,1))
        (folder/"trial.json").write_text(json.dumps(record,indent=2),encoding="utf8")
    persist()
    grade,plan=exercise(project,optimum,ask,run,log,libraries)
    meta.update(grade=grade,plan=plan)
    persist()
    print("Evaluation complete",grade,flush=True)


def kaggle_main():
    os.environ["HF_HUB_DISABLE_XET"]="1"
    os.environ["HF_HUB_DOWNLOAD_TIMEOUT"]="180"
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"]="1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"]="1"
    print("Starting",REPO,REVISION,flush=True)
    libraries=self_test(PROJECT)
    print(libraries,flush=True)
    predict,version=setup_gguf(REPO,REVISION,FILE) if FILE else setup_transformers(REPO,REVISION)
    meta=dict(model=REPO,revision=REVISION,file=FILE,
              backend="ollama" if FILE else "transformers",version=version)
    trial(PROJECT,TARGET,predict,run_code,libraries,meta,Path("/kaggle/working"))
