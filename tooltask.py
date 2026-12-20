"""Build the Kaggle Python-backed district task from v1 public files."""
import inspect
from pathlib import Path
from district import usage, assess
from suite import read_rows

NAME = "recommissionbench-district-python"
CAP = 16384
TURNS = 3

TOOL = """Use the Python execution tool to solve this engineering optimization problem.
Every reply is run as a complete Python 3 program in a fresh offline process.
Write Python code only, optionally in a Python fence. You have at most three calls.
Delegate all arithmetic and search to Python. Start emitting the program promptly.
Define solve(D) and return the two plans as Python data. D is already loaded and
contains the project in the brief, including D["plants"] and D["limits"]. Use
D directly. Do not retype the project or paste the schedules in chat.
The return value is automatically submitted to a simulator. The schema below
describes the returned object. It overrides instructions about chat formatting.
Alternatively assign answer = {"A": [...], "B": [...]} or call submit(A, B).
Regular lists and tuples, and site pairs (kit,dispatch), are accepted. No filesystem,
network, external libraries or pip. Standard math, itertools, functools, copy, heapq,
collections, dataclasses, typing and json are preloaded or importable. Each execution
has 90 CPU seconds and 768 MiB. Compute the exact minimum, including order restrictions.
If a program fails or violates a constraint, use the returned diagnostics to repair it.
The first complete plan feasible in both phases ends the trial. Minimize costs before
returning it. No answer key, optimum or reference program is available to your code.
"""


def exercise(prompt, project, target, ask, log):
    request = TOOL + "\n" + prompt
    last = None
    for turn in range(1, TURNS+1):
        raw = ask(request)
        code = source_text(raw)
        if code:
            execution = execute(code, project)
        else:
            execution = {"runtime":"no source returned"}
        response = normalize(execution.get("plan"), project)
        record = {"turn":turn, "chars":len(code), "executed":bool(code)}
        if response is None:
            feedback = {"reason":execution.get("runtime", "incomplete plan"),
                        "log":execution.get("log",""),
                        "expected":"Return dict(A=sitesA,B=sitesB) with four (kit,dispatch) pairs in each list. Each kit has four row IDs. Each dispatch has four lists of nine integers."}
            record["status"] = "runtime" if "runtime" in execution else "format"
            record["issue"] = feedback["reason"][:110]
            record["exit"] = execution.get("exit")
        else:
            report = assess(project, response, target)
            last = report
            # Keep the answer key and all optimality feedback out of the chat.
            feedback = {k:{n:v for n,v in report[k].items() if n!="optimal"}
                        for k in ("A","B") if k in report}
            record["status"] = "plan"
            record["replay"] = feedback
            record["decision"] = response
            if report.get("B",{}).get("feasible"):
                log(record)
                break
        log(record)
        request = ("Python tool result: " + json.dumps(feedback) +
                   "\nSend a complete corrected program. A new interpreter will run it. "
                   f"Remaining calls: {TURNS-turn}.")
    if last is None:
        return {"eligible":False, "status":"no_complete_executable_design"}
    last["eligible"] = True
    return last


WRAPPER = '''
# %%
@kbench.task(name="recommissionbench-district-python",
    description="Solve both contracts with Python and simulator feedback. Only complete executable plans are graded. Incomplete runs are excluded.")
def district_python(llm) -> dict:
    smoke = execute("answer=6*7", {})
    if smoke.get("plan") != 42:
        raise RuntimeError("Interpreter self-check failed")
    def ask(text):
        family = str(type(llm)).lower()
        key = "max_output_tokens" if "genai" in family else "max_tokens"
        # The creation run uses Flash, which consumed its entire first budget
        # without emitting code. Keep that calibration separate from the main panel.
        calibration = "gemini-3.8-flash" in str(getattr(llm, "model", llm))
        print("ADAPTER",family,key,"calibration",calibration,flush=True)
        return llm.prompt(text, reasoning="low" if calibration else None,
                          extra_api_params={key:6144 if calibration else CAP})
    def log(entry):
        print("TOOL_AUDIT", json.dumps(entry, separators=(",",":")),flush=True)
    with kbench.chats.new("district-python"):
        final = exercise(PROMPT, PROJECT, TARGET, ask, log)
    print("TOOL_FINAL",json.dumps(final,separators=(",",":")),flush=True)
    return final

# %%
district_python.run(kbench.llm)
'''


def build():
    label = "district-stress-000"
    def get(path):
        return next(x for x in read_rows(path) if x["id"]==label)
    header = """# %% [markdown]
# # RecommissionBench · District with Python
#
# A supply recall changes a four-plant planning problem. Each model writes its own solver.
# The tool runs Python, captures plans directly and gives feasibility feedback on failed attempts.
# An unscored run has no complete design. Inspect the run log before interpreting scores.
#
# [Methods, source and limitations](https://github.com/vinsymoyya/recommission-bench)

# %%
import kaggle_benchmarks as kbench
"""
    return "\n# %%\n".join([header, Path("plant.py").read_text(encoding="utf8"),
        inspect.getsource(usage) + "\n" + inspect.getsource(assess),
        Path("execution.py").read_text(encoding="utf8"),
        f"TURNS={TURNS}\nCAP={CAP}\nTOOL={TOOL!r}\n" + inspect.getsource(exercise),
        "PROJECT=" + repr(get("data/districts.jsonl")) +
        "\nPROMPT=" + repr(get("data/prompts.jsonl")["prompt"]) +
        "\nTARGET=" + repr(get("evaluation/targets.jsonl")["target"])]) + "\n" + WRAPPER


if __name__ == "__main__":
    Path("build").mkdir(exist_ok=True)
    Path("build/district_python.py").write_text(build(),encoding="utf8")
else:
    import json
    from execution import execute, normalize, source_text
