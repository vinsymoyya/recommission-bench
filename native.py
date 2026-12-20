"""Pack the scorer, prompts and four reproducible public probes into a Kaggle task."""
import json
import inspect
from pathlib import Path
from generate import make
from plant import FIELDS
from brief import brief
from district import assess, usage
from suite import read_rows

HEADER = '''# %% [markdown]
# # RecommissionBench · Four restart orders
#
# Choose equipment and dispatch for four synthetic plants. Replan after a recall.
# This direct-response track uses one fresh chat per project, with no supplied tools.
# Only two feasible, cost-optimal phases pass. We also record feasibility separately.
#
# [Full protocol, larger instances and exact optimizer](https://github.com/vinsymoyya/recommission-bench)

# %%
import kaggle_benchmarks as kbench
import pandas as pd

# %%
'''

TASK = '''
# %%
@kbench.task(name="recommissionbench-four-restart-orders",
             description="Optimize equipment and contingent dispatch twice per plant. A project passes only if both the original and the recall plan are feasible and optimal.")
def restart(llm, project: str) -> bool:
    plant, prompt, target = PROBES[project]
    with kbench.chats.new(project):
        raw = llm.prompt(prompt)
    report = grade(plant, parse(raw), target)
    print("REPLAY", project, json.dumps(report, separators=(",", ":")))
    return report["pass"]

# %%
results = restart.evaluate(llm=[kbench.llm],
                           evaluation_data=pd.DataFrame({"project": list(PROBES)}))
print(results.as_dataframe())
'''


def pack():
    probes = {}
    for kind in FIELDS:
        p, gold, _ = make(kind, "probe", 0, f"{kind}-probe-000")
        probes[p["id"]] = [p, brief(p), gold]
    core = Path("plant.py").read_text(encoding="utf-8")
    return HEADER + core + "\n# %%\nPROBES = " + repr(probes) + "\n" + TASK


def district_pack(vault):
    probes = {row["project"]["id"]: [row["project"], row["prompt"], row["target"]]
              for row in read_rows(vault) if row["project"]["id"] == "district-stress-000"}
    if len(probes) != 1:
        raise ValueError("Missing stress district")
    header = HEADER.replace("Four restart orders", "District stress test").replace(
        "four synthetic plants", "four plants sharing four crew budgets")
    core = Path("plant.py").read_text(encoding="utf-8")
    core += "\n" + inspect.getsource(usage) + "\n" + inspect.getsource(assess)
    task = TASK.replace("four-restart-orders", "district-stress").replace(
        "Optimize equipment and contingent dispatch twice per plant. A project passes only if both the original and the recall plan are feasible and optimal.",
        "Coordinate four plants sharing scarce crews. Both phases must achieve the exact district optimum across four scenarios and nine hours per plant."
    ).replace("report = grade(", "report = assess(")
    return header + core + "\n# %%\nPROBES = " + repr(probes) + "\n" + task


if __name__ == "__main__":
    Path("build").mkdir(exist_ok=True)
    Path("build/task.py").write_text(pack(), encoding="utf-8")
    vault = Path("build/dev/district_vault.jsonl")
    if vault.exists():
        Path("build/district_task.py").write_text(district_pack(vault), encoding="utf-8")
