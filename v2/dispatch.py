"""Generate a new public notebook for the follow-up study."""
import inspect
from pathlib import Path

import execution
from v2 import incidents,restoration
from v2.dispatch_vault import verified
from v2.host_repair import WRAPPER

PRE = """# %% [markdown]
# # Wind restoration · policy pricing
#
# The notebook checks an example only. Eight independent, withheld trees
# are scored on the final program offline. [Protocol and results](https://github.com/vinsymoyya/recommission-bench/tree/main/v2)
#
# %%
import kaggle_benchmarks as kbench
"""

if __name__=="__main__":
    answer=verified(restoration.DEMO)
    src="\n".join([PRE,inspect.getsource(restoration),"import hashlib,json,re",
                    "PUBLIC={'dispatch':DEMO}\nEXPECTED={'dispatch':"+repr(answer)+"}",
                    "def prompt(task): return dispatch_prompt(EXPECTED[task])",
                    *(inspect.getsource(f) for f in (incidents.digest,incidents.extract,
                                                    incidents.normalize,incidents.attempt)),
                    inspect.getsource(execution).split("def source_text")[0],
                    WRAPPER.replace("v2-repairs","v2-dispatch").replace(
                    "Two incident repairs","Risk-sensitive wind restoration pricing")])
    compile(src,"dispatch.py","exec")
    Path("build").mkdir(exist_ok=True)
    Path("build/dispatch.py").write_text(src,encoding="utf8")
