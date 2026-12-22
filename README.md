# RecommissionBench

## Version 2.0 · 22 December 2026

Repair a spacecraft telemetry importer and a wind fleet monitor. Then choose equipment for a district where a water transfer can overload a different electrical feeder. Python execution is enabled. Two independent calculations check each incident answer. Incomplete outputs are counted separately.

[Verified results](v2/RESULTS.md) · [Incident sources and practice grader](v2/README.md) · [Protocol](v2/PROTOCOL.md) · [Kaggle data](https://www.kaggle.com/datasets/vinsymoyya/recommissionbench)

Run a [public incident repair](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-v2-repairs/1), [restoration pricing](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-v2-dispatch/1), the [island pilot](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-v2-island/1) or the [larger stress test](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-v2-stress/1). The public repair and pricing notebooks grade examples only. The [48 incident checks](v2/evidence/repairs.csv) and [eight restoration trees](v2/evidence/dispatch.csv) were evaluated offline. The original leaderboard below covers version 1.

## Version 1 · supplier recall

**A supplier recalls one item. A second item cannot move. Demand has risen. Can an agent keep four plants running at the minimum possible cost?**

[Python task](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-district-python/3) · [Code execution results and PLE comparison](TOOLS.md) · [Dataset](https://www.kaggle.com/datasets/vinsymoyya/recommissionbench) · [Direct-response leaderboard](https://www.kaggle.com/benchmarks/vinsymoyya/recommissionbench) · [Methods](METHODS.md)

**20 December 2026 · Python changed the result.** Nine models returned complete designs for the public stress district. All nine hit both exact cost targets. Three more completed the trial without a usable design and three encountered service errors. A separate calibration run is excluded. [See the replay and cost analysis](TOOLS.md) before interpreting the original [direct-response pilot](RESULTS.md).

![Exact results on additional public and held-out districts for each of the nine unchanged programs](evaluation/transfer.svg)

[Read the counts as a table](evaluation/transfer.csv). Each model saw one public prompt. The figure shows the same programs running on seven additional inputs without further model calls.

RecommissionBench tests whether an agent can choose equipment and plan hourly operations under uncertainty, then revise both after a change order. A forward simulator checks each decision. An exact solver establishes the cost floor. No judge model is involved.

| Version 1 | Public | Held out |
|---|---:|---:|
| Single plants | 144 | 96 |
| Districts with four plants and four shared crew budgets | 12 | 12 |
| Total paired projects | **156** | **108** |

These are synthetic instances from four plant templates and one district composition. Each project has an original contract and a recall contract. The two direct-response tasks sample five public projects. The Python task revisits one of them. The held-out projects use independent randomness and remain with the maintainer.

## Try a project

Use Python 3.11 or later. The local solver, checker and tests use only the standard library.

```sh
python -m unittest -v
python verify_release.py
python audit_tools.py --check
python audit_district.py
python -c "from suite import read_rows; print(read_rows('data/prompts.jsonl')[0]['prompt'])"
```

Give the last command's **output alone** to an agent in a clean session. Save its JSON response as `answers/cooling-probe-000.json`. To grade just this answer, run the following in Python from the repository root.

```python
from pathlib import Path
from score import evaluate
from suite import read_rows

project = read_rows("data/projects.jsonl")[0]
target = read_rows("evaluation/targets.jsonl")[0]["target"]
raw = Path("answers/cooling-probe-000.json").read_text(encoding="utf-8")
print(evaluate(project, raw, target))
```

For a smoke test, replace `answers` with [evaluation/examples](evaluation/examples). The example reports both costs and inventory trajectories. The scorer accepts alternate optimal schedules.

## Run a full evaluation

1. Select [single plants](data/projects.jsonl) or [districts](data/districts.jsonl). Match IDs to [self-contained prompts](data/prompts.jsonl). Give the agent one prompt at a time. Keep the solver, examples and targets outside the agent environment.
2. Store one answer per project as `answers/<id>.json`. Each response has keys `A` and `B`. Each plan contains a four-item kit and a dispatch matrix. District phases contain four such plans in site order.
3. Score the selected track with the commands below. Missing submissions stay in the scheduled denominator. The output separates initial feasibility, initial optimality, paired feasibility and paired optimality.

```sh
python score.py data/projects.jsonl answers --targets evaluation/targets.jsonl --out singles.jsonl
python score.py data/districts.jsonl answers --targets evaluation/targets.jsonl --out districts.jsonl
```

Omit `--targets` to recompute optima for submitted cases. Use `python verify_release.py --full` to solve and replay all 156 projects. See [the protocol](METHODS.md) for how to distinguish model errors from service failures and how to generate fresh tests.

## Why the district changes the problem

A stress district has 16 equipment slots with five choices per slot. The first purchase alone has **152,587,890,625** possible combinations before constraints. A brute-force search over those combinations is unnecessary. The key is knowing which local schedules can be optimized separately and which crew decisions must be coordinated. In all 12 public districts, enforcing crew limits raises the optimal cost in **both** phases.

| Plant | Main physical constraints |
|---|---|
| Cold storage | Heat-dependent chiller load, feeder capacity and deck load |
| Water pumping | Storage-dependent head, quadratic friction, flow and pad load |
| Solar microgrid | Non-spill energy balance, battery rate, service power and roof load |
| Loading gantry | Queue balance, moving point load, bending moment and reactions |

These are stylized equations in benchmark units. No professional engineer has validated them for field use. The suite was developed with AI assistance. [Physical-Engineering's Last Exam](https://ple-bench.com/) evaluates a broader set of professional artifacts. Direct-response results here cannot establish a difficulty ranking against that benchmark.

## Release files

* [Project index](data/index.csv) and [baseline results](data/baselines.csv)
* [Frozen holdout commitments](data/holdout_commitments.jsonl)
* [Reference optimization](oracle.py), [crew allocation](district.py) and [independent enumeration](audit.py)
* [Kaggle task builder](native.py), [verification](verify_release.py) and [unit tests](test_benchmark.py)
* [Python task builder](tooltask.py), [submitted plans](evaluation/plans.jsonl), [held-out results](evaluation/transfer.csv) and [independent district solver](audit_district.py)

## License

The code, original prompts and synthetic data are released under [Apache 2.0](LICENSE). No PLE project files, private model conversations or service credentials are included.
