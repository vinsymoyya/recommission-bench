# RecommissionBench v1 results

**Update with code execution** — [Nine models solved the same district with Python](TOOLS.md). This page preserves the earlier direct-response experiment. Its zero passes cannot be used to describe performance with tools.

## Direct-response pilot · 20 December 2026

**No completed run solved the district stress project in this pilot.** This is one shared project with one completed attempt per model. Two outputs failed the JSON contract, one supplied an incorrect number of paths and three failed physical or economic checks. The pilot cannot establish universal failure, a stable model ranking or comparative difficulty against PLE.

Kaggle hosted these evaluations. Each project used an isolated chat with the same prompt across models, the platform's defaults, no supplied tools and no feedback. The exact reference costs for [district-stress-000](data/districts.jsonl) are **10,178** for A and **10,033** for B. B is evaluated against the canonical A kit. An alternative A may be replayed for diagnostic purposes but cannot earn a paired pass.

| Kaggle model slug | District run | A result | B or first reported failure |
|---|---:|---|---|
| gemini-3.8-flash | 10199196 | Feasible at 11,508 | Cooling deck overload, path 0 hour 7 |
| gpt-6.3-astra | 10199222 | Feasible at 10,244 | Water tank missed terminal inventory |
| claude-opus-5-5-default | 10199224 | Empty final answer | No plan scored |
| gemini-4-argon | 10199225 | Cooling deck overload, path 0 hour 0 | B skipped |
| grok-4.7 | 10199226 | No JSON object in final answer | No plan scored |
| gpt-oss-120b | 10199228 | Wrong number of paths at plant 0 | B skipped |

The grader stops on the first violation. The Claude record contains 64,005 reported output tokens and zero final-answer characters. The Grok record contains 329 characters with no JSON object. Neither establishes that the model made a specific engineering mistake. Even restricting attention to the three submissions that reached a physical or cost check, none passed. Kimi K3.1 Pro was unavailable at the model endpoint and is excluded. [Kaggle district task](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-district-stress/1)

### Four single-plant probes

| Model | Kaggle run | Cooling | Water | Solar | Gantry | Passed |
|---|---:|---|---|---|---|---:|
| Claude Opus 5.5 | 10199271 | Pass | Pass | Revised cost | Pass | 3/4 |
| Gemini 3.8 Flash | 10199183 | Pass | Head or flow | Cost | Pass | 2/4 |
| Gemini 4 Argon | 10199231 | Feeder | Head or flow | Roof | Cost | 0/4 |
| gpt-oss-120b | 10199234 | Storage | Recall | Storage | Ramp or stage | 0/4 |

These are project-level outcomes. The Kaggle collection aggregates two task entries, one containing four probes and one containing one district. Its displayed percentage of tasks passed can differ from the fraction of the five projects solved. [Kaggle probe task](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-four-restart-orders/1)

On the solar project Claude found the optimal initial cost of 1,243 and a feasible recall plan costing 1,344. The revised optimum is 1,322. Optimizing only the initial contract would have missed this error.

Provider errors are excluded from measured passes and misses. The first probe attempts on GPT-6.3 Astra, Claude Opus 5.5 and Grok 4.7 encountered quota restrictions. The GPT retry also hit the quota. Kimi K3.1 Pro returned a model-not-found error. No cost or token efficiency claims are made. See [Kaggle](https://www.kaggle.com/benchmarks/vinsymoyya/recommissionbench) for platform metrics and later runs.

## Algorithmic controls

The denominator is all 144 public single-plant projects, 48 per scale. The numbers below are **paired optimal passes**, counted from [baselines.csv](data/baselines.csv).

| Procedure | Probe | Field | Stress | Total |
|---|---:|---:|---:|---:|
| Exact search and policy replay | 48 | 48 | 48 | 144 |
| Minimize capital first | 14 | 10 | 5 | 29 |
| Give the solver perfect information | 14 | 8 | 6 | 28 |
| Copy the original plan after recall | 0 | 0 | 0 | 0 |

The capital-first control selects the lowest purchase bill that permits an optimal schedule for that kit in each phase. It returned feasible pairs on 132 projects. In 12 cases its initial choice had no valid revision. The perfect-information control sees the future at hour zero. Only 28 pairs survived replay because divergent early actions are disallowed. Copying the incumbent deliberately violates every recall and serves as a negative control. None of these procedures represents a language model.

All 12 public district problems have a positive [crew constraint cost](evaluation/crew_limits.csv) in each phase. The increment over uncoupled optimization ranges from 29 to 596 cost units in A and 32 to 307 in B. These are generation checks because the sampler deliberately retains only projects with an active trade-off. Independent enumeration of all 48 public and 32 private single-plant probes agreed on both optimal costs and the initial kit. The direct-response pilot used public projects only.

### Recheck the evidence

[pilot.csv](evaluation/pilot.csv) contains the platform model slugs, run IDs, replay results, final-answer lengths and reported token, cost and latency fields. Costs are in nanodollars as reported by Kaggle, not invoices. A blank field is unobserved or inapplicable. The audit script compares each downloaded request with a published prompt and replays the final answer against the public scorer. It exports no model text. Failed API requests are excluded even if a platform error record carries a default false result.

```sh
kaggle b t status recommissionbench-district-stress
kaggle b t logs recommissionbench-district-stress -m gpt-6.3-astra
kaggle b t logs recommissionbench-four-restart-orders -m gemini-3.8-flash
kaggle b t download recommissionbench-district-stress -o runs
kaggle b t download recommissionbench-four-restart-orders -o runs
python pilot.py runs --out runs/replay.csv
python verify_release.py --full
```

CLI access to run logs may require the task owner's credentials. No credentials are distributed here. Arithmetic, equipment selection and dispatch can be checked offline from the public files.
