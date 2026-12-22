"""Kaggle stage one. The only online metric is a public smoke test."""
import inspect
from pathlib import Path
import execution
from v2 import incidents

PRE = """# %% [markdown]
# # Incident repair · public Python workbench
#
# This notebook measures whether each repair handles one public example.
# The example score is for debugging only. The held-out engineering verdict
# is computed independently after the model stops. No hidden cases are in this notebook.
# [Incident cases, references, protocol and verified results](https://github.com/vinsymoyya/recommission-bench/tree/main/v2)
#
# %%
import kaggle_benchmarks as kbench
"""

WRAPPER = """
# %%
@kbench.task(name="recommissionbench-v2-repairs",
    description="Two incident repairs with Python execution. Public example checks only. See linked release for separately verified held-out results.")
def incident_lab(llm) -> dict:
    results = {}
    for task in PUBLIC:
        def ask(text):
            family = str(type(llm)).lower()
            field = "max_output_tokens" if "genai" in family else "max_tokens"
            return llm.prompt(text,reasoning=None,extra_api_params={field:8192})
        events = []
        def log(item):
            events.append(item)
            print("PATCH_TURN",task,json.dumps(item),flush=True)
        with kbench.chats.new(task):
            chosen = attempt(task,ask,execute,log)
        results[task+"_example"] = events[-1]["status"]=="matched"
        print("PATCH_FINAL",task,digest(chosen),flush=True)
    return results

# %%
incident_lab.run(kbench.llm)
"""

if __name__=="__main__":
    src = PRE+inspect.getsource(incidents)+"\n"+inspect.getsource(execution).split("def source_text")[0]+WRAPPER
    compile(src,"repairs.py","exec")
    Path("build").mkdir(exist_ok=True)
    Path("build/repairs.py").write_text(src,encoding="utf8")
