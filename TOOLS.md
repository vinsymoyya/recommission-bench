# RecommissionBench with Python

20 December 2026 · Release 1.1 · [Kaggle task](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-district-python/3) · [Dataset](https://www.kaggle.com/datasets/vinsymoyya/recommissionbench) · [Repository](https://github.com/vinsymoyya/recommission-bench)

**Nine models submitted complete plans on the public stress district. All nine achieved the exact minimum in both contracts.** Three more trials finished without a complete plan. Three service errors prevented a full attempt. That gives 9 successes from 15 scheduled main runs, 9 from 12 completed trials and 9 from 9 complete designs. The separate Flash calibration is outside all three denominators.

The [direct-response pilot](https://github.com/vinsymoyya/recommission-bench/blob/main/RESULTS.md) had zero passes in six completed trials on this case. GPT-6.3 Astra, Opus 5.5 and Grok 4.7 each solved it with Python after missing it in the earlier pilot. The prompts, feedback and budgets also changed. This comparison does not isolate the causal effect of Python.

## One case, two contracts

On `district-stress-000`, the lowest initial cost was **10,178**. After a recall and changed demand, the lowest revised cost was **10,033**. The revision starts from the required initial kit and charges only for components replaced. The two costs are separate objectives. Shared crew limits raised them by 596 and 103 respectively relative to independent site optimization with the same incumbent for the revision.

| Model | Kaggle run | Public trial | Other public districts | Held-out districts |
|---|---:|---|---:|---:|
| Claude Opus 5.5 | 10199447 | Exact on call 1 | 3/3 | 4/4 |
| Claude Sonnet 5.5 | 10199451 | Exact on call 1 | 3/3 | 2/4 |
| Gemini 4 Hydrogen | 10199453 | Exact on call 2 | 3/3 | 4/4 |
| Gemini 4 Neon | 10199445 | Exact on call 2 | 3/3 | 4/4 |
| GPT-6 Astra | 10199454 | Exact on call 1 | 3/3 | 4/4 |
| GPT-6.2 Astra | 10199480 | Exact on call 1 | 3/3 | 4/4 |
| GPT-6.2 Sol | 10199479 | Exact on call 1 | 3/3 | 4/4 |
| GPT-6.3 Astra | 10199446 | Exact on call 1 | 3/3 | 4/4 |
| Grok 4.7 | 10199448 | Exact on call 1 | 3/3 | 4/4 |

These are **solver replays**. Each model saw only the first public case. Its selected program ran unchanged in fresh offline interpreters on three additional public and four precommitted private stress districts. No further model calls, tuning, or simulator feedback occurred on these seven inputs. The held-out cases use the same templates. They test numerical transfer within a family. They do not establish generalization to different engineering disciplines.

The nine unchanged programs solved **27 of 27** additional public cases and **34 of 36** held-out cases. These counts combine the same inputs across programs, so they are correlated observations. All 63 replays yielded complete, feasible designs. The two cost misses occurred in the revised contract. The local reruns of the original case also matched all nine hosted plans exactly.

## A genuine cost error

Claude Sonnet 5.5's program computed revision costs using the purchase price of all four equipment slots at each plant. It correctly limited the labor bill to changed slots. Keeping hardware should incur neither cost. The wrong purchase calculation did not affect the winning plan on the first district. On two of four private inputs, the original solver found the required initial optimum and feasible revisions but spent **196 cost units too much in total**.

We repeated all four held-out runs with the original program and reproduced both misses. In a separate copy, changing the purchase sum to use the same changed-slot list as labor raised the result from **2/4 to 4/4**. This single change supports a cost-accounting diagnosis. It earned no model credit. The case also shows why testing a program only on the example it saw can overstate reliability.

## What stayed out of the engineering denominator

| Model | Run | Evidence |
|---|---:|---|
| Claude Opus 5 | 10199455 | Three replies with no Python source |
| Gemini 4 Argon | 10199452 | Three programs reached the CPU limit |
| GPT-OSS 120B | 10199449 | One key error and two type errors |
| Claude Sonnet 5 | 10199484 | Quota interrupted the trial after two empty replies |
| Gemma 4 31B | 10199482 | Quota interrupted the trial after two CPU limits |
| Kimi K3.1 Pro | 10199456 | Provider returned model unavailable |
| Gemini 3.8 Flash | 10199436 | Separate creation calibration, three empty replies |

The platform requested Flash during task creation. The published calibration used low reasoning and a 6,144-token request limit. Earlier task drafts were setup trials and produced no complete design. Gemini 4 Carbon and Claude Fable 5 and 5.1 were absent from the Kaggle model list. Coverage is limited to named versions. No global ranking is implied.

### Scoring and budget

* The hosted task gave models the same engineering brief and loaded the project into Python. It accepted a function return, an answer variable or a submission call. The adapter removed code fences, accepted equivalent containers and converted integral floats to integers. It never filled in missing decisions.
* Each call used a fresh offline Python process with preloaded standard-library modules, a 90 CPU-second limit and a 768 MiB address-space limit. An independent simulator replayed the decisions. A run could repair execution or feasibility errors in up to three total calls. Neither objective targets nor optimality feedback were given to the program. The first fully feasible pair ended the trial. If none was feasible, the last complete pair was graded.
* A complete pair contains eight site designs, each with four equipment choices and four nine-hour dispatches. Checks cover loads, capacity, hourly dynamics, shared actions before scenario revelation, terminal inventory, crew hours, recall compliance, cost and the stated initial tie rule. The only complete pairs observed on the prompted case passed. Missing output, timeout and API errors carry no engineering verdict.
* The main panel requested 16,384 output tokens per call and used provider-default reasoning. Providers account for reasoning differently. Grok reported 52,764 output tokens on one call. Interpret these as shared request settings with different realized budgets. The experiment cannot rank token efficiency. Seven solvers succeeded on the first call. Neon repaired a syntax error and Hydrogen replaced an incomplete plan on the second.
* An independently coded scenario-tree solver and crew allocation table reproduced both costs and the initial kit on all 24 public and private districts. The forward simulator checked each submitted plan. Private cases and answer keys stayed local. Public cases are visible online and cannot rule out prior exposure.

## Comparison with Physical-Engineering's Last Exam

[PLE's published benchmark](https://ple-bench.com/) covers 85 expert-reviewed projects across four disciplines. Its [hidden leaderboard](https://ple-bench.com/leaderboard) aggregates 56 projects, with three runs per model and harness, up to six hours per task and highest reasoning effort. Projects include drawings, spreadsheets and design reviews. Scoring uses automated checks, expert rubrics or both, with partial credit. RecommissionBench tests a narrower synthetic scheduling problem using exact cost and feasibility. Its hosted panel has one trial per model on one public district.

For context, PLE reported a native-harness mean of **0.507** for Gemini 4 Neon, **0.483** for Claude Opus 5.5 and **0.458** for GPT-6 Astra when checked on 20 December 2026. All three solved the public district. The PLE numbers are mean scores on a different scale. A calculation such as subtracting a district pass rate from a PLE mean would be misleading. The PLE entry for GPT-6 Astra cannot stand in for GPT-6.3 Astra.

### Same Python runner on a public task from each benchmark

We also attempted a smaller paired experiment using [PLE's public wind diaphragm shear task](https://ple-bench.com/tasks) and the public stress district. The three models below were reachable through Kaggle's local proxy. The hosted flagship endpoints were unavailable for this experiment. Both sides used the same model per pair, one offline CPU, 1.5 GiB, the same Python image, persistent files, a 100-second code limit per call, a 6,000-byte diagnostic window, no verifier feedback and a 30-minute cutoff for starting another call. The original briefs and deliverables differ. PLE required a five-file engineering package. Its task image and original verifier were used in separate containers, outside the full Harbor orchestration.

The first budget allowed six calls, 24,000 total reported output tokens and 8,192 per request. A second budget allowed ten calls, 40,000 total and 24,576 per request, with a reminder after an empty reply. Token totals were tracked from provider reports. All attempts with a saved record are listed below. A Docker shutdown timeout lost the first extended GPT-OSS wind record. Its replacement is identified here.

| Model | Budget | District | PLE wind |
|---|---|---|---|
| Gemini 3 Flash Preview | First | No Python | No Python |
| GPT-OSS 120B | First | No artifact | Parsed, score 0, void register |
| Claude Sonnet 5 | First | No Python | No artifact |
| Gemini 3 Flash Preview | Second | No Python | Parsed, score 0, void register |
| GPT-OSS 120B | Second | Empty dispatches | Replacement run, invalid package |
| Claude Sonnet 5 | Second | Quota interruption | Quota interruption |

**Zero pairs produced assessable designs on both sides.** There is no paired difficulty estimate. This pilot exposes limits of the runner, budgets and model access. It cannot establish which suite is harder.

The public wind verifier evaluates seven internal scenarios. Its final rule gives 40% weight to constraint coverage and up to 60% to objective quality once all hard constraints pass. For each of three ZIPs, the packaging control retained the five required files byte for byte and omitted all other entries. All scores stayed zero. The two parsed packages each had a void constraint register. Separately the verifier reported deck capacity, chord capacity and diaphragm drift failures in all seven scenarios for each. Missing documentation or unrecognized design fields may also trigger failed checks. No wind score is attributed solely to engineering.

The [original PLE repository](https://github.com/google-research/ple) and [public data revision](https://huggingface.co/datasets/google/physical-engineerings-last-exam/tree/9ca4de831267dd81750f958c6c6c58df6407104b) describe the source materials. The study redistributes no PLE project files. The hidden PLE test set was never accessed.

## Evidence and reproduction

The [evidence directory](https://github.com/vinsymoyya/recommission-bench/tree/main/evaluation) contains `tools.csv` with run IDs and per-turn diagnoses, `plans.jsonl` with the public decisions, `transfer.csv` with split counts, `cost_control.csv` with the diagnostic rerun, `matched.csv` with the local trials and `wind_checks.csv` with verifier counts. A zero reward on a missing PLE submission is the original script's output. Use the status column to determine whether a design was assessed. A blank field means unavailable or inapplicable.

```sh
python -m unittest -v
python audit_tools.py --check
python audit_district.py
python verify_release.py --full
```

These commands check the published plans and public targets without executing model code. The [runner instructions](https://github.com/vinsymoyya/recommission-bench/blob/main/REPLAY.md) cover owner-only logs, isolation, hidden commitments and the paired protocol. Reproducibility of hosted generations depends on provider access. Code fingerprints identify the selected programs. Private transcripts and model source are omitted.
