"""Rebuild the self-contained Kaggle task or private model pilot notebook."""
from pathlib import Path
import inspect
import argparse
import json
from v2 import hf_worker,tool

MODELS={
    "qwen2cpu":("unsloth/Qwen3.5-2B-GGUF","f6d5376be1edb4d416d56da11e5397a961aca8ae",
                "Qwen3.5-2B-Q4_K_M.gguf"),
    "qwen4cpu":("unsloth/Qwen3.5-4B-GGUF","e87f176479d0855a907a41277aca2f8ee7a09523",
                "Qwen3.5-4B-Q4_K_M.gguf"),
    "lfmcpu":("LiquidAI/LFM2.5-1.2B-Instruct-GGUF","8ed288026e23958ad9dfa92d53ed773a8eee7125",
              "LFM2.5-1.2B-Instruct-Q4_K_M.gguf"),
    "qwen8":("Qwen/Qwen3-8B","b968826d9c46dd6066d109eabc6255188de91218",None),
    "coder7":("Qwen/Qwen2.5-Coder-7B-Instruct","c03e6d358207e414f1eca0bb1891e29f1db0e242",None),
    "coder30":("unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF","b17cb02dd882d5b6ab62fc777ad2995f19668350",
               "Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf"),
    "qwen35":("unsloth/Qwen3.6-35B-A3B-GGUF","a483e9e6cbd595906af30beda3187c2663a1118c",
              "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf"),
    "oss20":("unsloth/gpt-oss-20b-GGUF","d449b42d93e1c2c7bda5312f5c25c8fb91dfa9b4",
             "gpt-oss-20b-Q4_K_M.gguf"),
}


def case(label="island-00"):
    path=Path("v2/data/projects.jsonl")
    if path.exists():
        d=next(json.loads(t) for t in path.read_text().splitlines() if json.loads(t)["id"]==label)
        ref=next(json.loads(t) for t in Path("v2/evidence/targets.jsonl").read_text().splitlines()
                 if json.loads(t)["id"]==label)
        return d,ref["cost"]
    row=json.loads(Path("build/v2",label+".json").read_text())
    assert row["certificate"]["exact"]
    return row["project"],row["certificate"]["cost"]


def engine(label="island-00"):
    d,cost=case(label)
    return tool.standalone()+"\nPROJECT="+repr(d)+"\nTARGET="+repr(cost)+"\n"


def pack(name,stress=False):
    slug=("stress-" if stress else "")+name
    result=Path("build")/("v2-"+slug)
    result.mkdir(exist_ok=True,parents=True)
    script=engine("island-03" if stress else "island-00")+inspect.getsource(hf_worker)+"\nREPO,REVISION,FILE="+repr(MODELS[name])+"\nkaggle_main()\n"
    compile(script,"pilot.py","exec")
    metadata=dict(id="vinsymoyya/recommissionbench-v2-"+slug,
            title="RecommissionBench v2 "+slug,code_file="pilot.py",
            language="python",kernel_type="script",is_private=True,
            enable_gpu=not name.endswith("cpu"),enable_internet=True,dataset_sources=[],kernel_sources=[],competition_sources=[])
    (result/"pilot.py").write_text(script,encoding="utf8")
    (result/"kernel-metadata.json").write_text(json.dumps(metadata,indent=2),encoding="utf8")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--stress",action="store_true")
    ap.add_argument("names",nargs="+",choices=list(MODELS))
    args=ap.parse_args()
    for name in args.names:
        pack(name,args.stress)
