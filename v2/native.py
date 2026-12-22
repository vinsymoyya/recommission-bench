"""Kaggle native interface for island-00. No hidden incident fixtures are embedded."""
from pathlib import Path
from v2.pack import engine

HEADER="""# %% [markdown]
# # RecommissionBench v2 · Island transfer
#
# Pick one retrofit per block. Cross-fed boosters couple two radial networks.
# Thermal history survives a transfer. The most expensive scenario sets the bill.
# Four fresh offline Python calls are available, with simulator feedback.
# Check eligibility before comparing grades. A missing design is unscored.
#
# [Protocol and source](https://github.com/vinsymoyya/recommission-bench/tree/main/v2)
#
# %%
import kaggle_benchmarks as kbench
"""

WRAPPER="""
# %%
@kbench.task(name="recommissionbench-v2-island",
    description="Commission a power and water district through contingency transfers. Python and feasibility feedback enabled. Only complete bids receive engineering verdicts.")
def island_transfer(llm) -> dict:
    libraries=self_test(PROJECT)
    def ask(text):
        family=str(type(llm)).lower()
        field="max_output_tokens" if "genai" in family else "max_tokens"
        print("RCB2_ADAPTER",family,libraries,flush=True)
        return llm.prompt(text,reasoning=None,extra_api_params={field:TOKENS})
    def log(row):
        print("RCB2_TURN",json.dumps(row,separators=(",",":")),flush=True)
    with kbench.chats.new("island"):
        grade,plan=exercise(PROJECT,TARGET,ask,run_code,log,libraries)
    print("RCB2_FINAL",json.dumps(dict(grade=grade,plan=plan)),flush=True)
    return grade

# %%
island_transfer.run(kbench.llm)
"""

if __name__=="__main__":
    source=HEADER+engine()+WRAPPER
    compile(source,"island.py","exec")
    Path("build").mkdir(exist_ok=True)
    Path("build/island.py").write_text(source,encoding="utf8")
    stress=HEADER.replace("Island transfer","Island stress test")+engine("island-03")+WRAPPER.replace("v2-island","v2-stress")
    compile(stress,"stress.py","exec")
    Path("build/stress.py").write_text(stress,encoding="utf8")
