# RecommissionBench 2.0 · verified pilot results

22 December 2026 · [Protocol](https://github.com/vinsymoyya/recommission-bench/blob/v2.0.0/v2/PROTOCOL.md) · [Incident histories and evaluation design](https://github.com/vinsymoyya/recommission-bench/tree/v2.0.0/v2) · [Download the evidence](https://www.kaggle.com/datasets/vinsymoyya/recommissionbench)

**All seven Kaggle agents passed both initial repairs.** Qwen3 8B passed the public impulse example but failed 18 of its 24 private cases. This is why the public workbench and the engineering verdict are separate. The subsequent restoration study tested whether agents could also price a contingent operating policy.

## 1 · Incident repair

Each entry counts correct input series. A repair passes only at 24/24. Each case has multiple values and every value must agree. Of 22 model trials, 15 passed and 5 returned complete but incorrect results. LFM2.5 produced no complete numeric result in either trial after three calls each. Both exclusions are visible in the table.

| Model | Runner | Impulse | Ride-through |
| --- | --- | --- | --- |
| LFM2.5 1.2B Q4 | HF local | Unscored | Unscored |
| Qwen3.5 2B Q4 | HF local | 0/24 | 0/24 |
| Qwen3 8B FP16 | HF on Kaggle | 6/24 | 0/24 |
| Qwen3.6 35B A3B Q4 | HF on Kaggle | 24/24 | 0/24 |
| GPT-6.3 Astra | Kaggle | 24/24 | 24/24 |
| GPT-6 Astra | Kaggle | 24/24 | 24/24 |
| Claude Opus 5.5 | Kaggle | 24/24 | 24/24 |
| Claude Sonnet 5.5 | Kaggle | 24/24 | 24/24 |
| Gemini 4 Neon | Kaggle | 24/24 | 24/24 |
| Gemini 3.8 Flash | Kaggle | 24/24 | 24/24 |
| Grok 4.7 | Kaggle | 24/24 | 24/24 |

HF denotes Hugging Face weights. Rows are grouped by runner. These are single attempts with within-trial feedback. The 24 cases in a cell reuse a single program and cannot be treated as 24 independent model attempts.

### Reproducible defects

* Qwen3.6 35B used `>= limit` to trip the farm. The operating rule permits exactly that many dips and trips on the next one. In a public diagnostic allowing one dip, the program cut a 50 MW farm to zero at the first dip. Its sequence was `[50, 0, 0, 0, 0, 50]` against `[50, 50, 50, 0, 0, 50]`. This is an executable boundary error. Two earlier replies reached the token cap without returning code.

* A correction supersedes the previous packet. In a two-bin diagnostic, both Qwen3 8B and Qwen3.5 2B retained the original 120 units and added the corrected 75 in the next bin. Both returned `[120, 75]`. The verified ledger returned `[0, 75]`. Qwen3 8B passed all six scaling cases but failed every revision, round-once and mixed case.
* A single 50 MW farm faced two distinct dips. Qwen3 8B reported 50 MW throughout. The reference returned `[50, 50, 50, 0, 0, 50]`. The generator must trip and wait through the recovery interval. Qwen3.5 2B returned a count of farms instead of delivered MW.
* Both Qwen3 8B and Qwen3.5 2B produced complete numeric series on every hidden case. Their incorrect values survive output normalization. The [public counterexamples](https://github.com/vinsymoyya/recommission-bench/blob/v2.0.0/v2/evidence/public_diagnostics.jsonl) were constructed after the runs and add no points to the benchmark.

### Verifier checks

| Program | Impulse | Ride-through |
| --- | --- | --- |
| Broken starter | 0/24 | 0/24 |
| One targeted bug | 11/24 | 16/24 |
| Reference | 24/24 | 24/24 |

The targeted bugs shorten the conversion factor from 4.4482216152605 to 4.4482 and retain an event at the excluded lower endpoint of the rolling window. Both pass the public example. Two independent references agreed on all 48 private series and on 800 additional generated inputs. The private series were [committed before model evaluation](https://github.com/vinsymoyya/recommission-bench/commit/ba73aec). See [trial records](https://github.com/vinsymoyya/recommission-bench/blob/v2.0.0/v2/evidence/repairs.csv) and [check receipts](https://github.com/vinsymoyya/recommission-bench/blob/v2.0.0/v2/evidence/repairs.jsonl).

## 2 · Restoration under uncertainty

This exploratory extension followed the high success rate on both repairs. Six native agents received a working fallback policy and a public example with exact quotes. Their programs had to minimize the total bill plus premiums on the two most expensive paths. Decisions must be shared until the next contingency is observed. Each hidden tree tests four starting battery inventories.

**All 4 executable submissions passed all eight trees.** The two Gemini trials returned no executable text on any call. Neither receives an engineering score. Grok was excluded from this extension while its two earlier planning trials were outstanding. There were no reruns to improve scores.

| Model | Calls | Example passed | Trees correct | Verdict | Wrong prices by family |
| --- | --- | --- | --- | --- | --- |
| GPT-6 Astra | 1 | Yes | 8/8 | Pass | — |
| Claude Sonnet 5.5 | 2 | Yes | 8/8 | Pass | — |
| Gemini 4 Neon | 3 | No | — | No complete public result | — |
| Claude Opus 5.5 | 1 | Yes | 8/8 | Pass | — |
| GPT-6.3 Astra | 1 | Yes | 8/8 | Pass | — |
| Gemini 3.8 Flash | 3 | No | — | No complete public result | — |

Each family contains two trees. Two reference solvers agreed on every tree and also matched full enumeration on twelve small instances. A control that minimizes risk independently at each subtree returned the wrong price vector on five trees. [Commitments](https://github.com/vinsymoyya/recommission-bench/commit/213e5a5) · [Trial records](https://github.com/vinsymoyya/recommission-bench/blob/v2.0.0/v2/evidence/dispatch.csv) · [Check receipts](https://github.com/vinsymoyya/recommission-bench/blob/v2.0.0/v2/evidence/dispatch.jsonl)

## 3 · Transfer planning

All feasibility limits must hold. The ceiling is the greatest integer no higher than 100.5% of the numerical optimum. A feasible invoice above that ceiling misses the budget. “Exact” means an optimal invoice, including alternative optimal designs.

| Project | Blocks × bids | Scenes × periods | Minimum | Ceiling | Provided one-block search |
| --- | --- | --- | --- | --- | --- |
| Island 00 | 20 × 10 | 4 × 5 | 32,678 | 32,841 | 32,815 · pass |
| Island 03 | 22 × 12 | 5 × 6 | 37,560 | 37,747 | 39,680 · miss |

| Model | Runner | Island 00 | Island 03 |
| --- | --- | --- | --- |
| Qwen3 8B FP16 | HF on Kaggle | 32,815 · +0.42% · pass | Unscored |
| Qwen3.6 35B A3B Q4 | HF on Kaggle | 32,678 · exact | 37,820 · +0.69% · miss |
| GPT-6.3 Astra | Kaggle | 32,678 · exact | 37,560 · exact |
| GPT-6 Astra | Kaggle | 32,678 · exact | 37,560 · exact |
| Claude Opus 5.5 | Kaggle | 32,678 · exact | 37,560 · exact |
| Claude Sonnet 5.5 | Kaggle | 32,678 · exact | 37,671 · +0.30% · pass |
| Gemini 4 Neon | Kaggle | 32,815 · +0.42% · pass | 39,680 · +5.64% · miss |
| Gemini 3.8 Flash | Kaggle | 32,678 · exact | 37,671 · +0.30% · pass |
| Grok 4.7 | Kaggle | Unscored | Kaggle error |

Eight of nine scheduled trials submitted complete designs on Island 00. All eight were within budget and six were exact. On Island 03, seven of nine submitted complete designs. Five met the ceiling, three of them exactly optimal. The other two proposed feasible but over-budget plans. These counts describe the two case studies and combine unlike runtimes, so they should not be used as model rankings.

The example search cleared two of the twelve public projects including Island 00. After the first pilot, Island 03 was selected because this search had its largest relative gap among the three larger islands. The stress test is exploratory. Both pilots use the same pass criterion. Only two of the twelve public projects have model results. No hidden planning transfer score is claimed.

### Reading the misses

Qwen3.6 35B submitted a feasible Island 03 design costing 37,820, which was 73 above the ceiling. Three calls used their full generation allowance without returning code. The fourth produced the only design. The cost gap is verified, but the agent had only one actual execution. Its outcome cannot isolate optimization ability from generation limits.

Grok 4.7 produced no complete plan in four executions on Island 00. Kaggle marked its separate Island 03 run 10275195 as errored. No completed tool call or grade was logged for that job, so it is excluded from the scored files. The logs do not identify the cause. Neither result counts as a failure of engineering judgment.

Gemini 4 Neon’s one complete Island 03 plan matched the supplied heuristic. Its invoice was 2,120 above the minimum and 1,933 above budget. The second and third replies hit the output limit and did not parse as complete programs. The fourth program, replayed unchanged in an isolated interpreter, requested an absent `blocks` key. The plan is over budget. The execution issues prevent attributing the miss solely to optimization difficulty. Qwen3 8B hit runtime errors on every Island 03 call. No planning failure is assigned to that run.

On Island 00, Qwen3.6 35B exhausted its first response allowance without source, then reached the exact invoice on its second call. The sole interrupted setup before that trial was a missing decompression utility. It was repaired before inference. A request for a GPU slot for the Qwen3 8B stress job also had to wait for capacity. Neither setup event is a model trial.

The [planning table](https://github.com/vinsymoyya/recommission-bench/blob/v2.0.0/v2/evidence/planning.csv) distinguishes calls, executions and submitted designs. Each [recorded bid vector](https://github.com/vinsymoyya/recommission-bench/blob/v2.0.0/v2/evidence/planning.jsonl) was rescored with a separate path-based calculation and checked against the reported grade.

## Conditions and limits

* Local [LFM2.5](https://huggingface.co/LiquidAI/LFM2.5-1.2B-Instruct-GGUF) and [Qwen3.5](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF) ran through Ollama with greedy decoding, seed 42 and a 1,536-token output cap. Qwen thinking was disabled. Exact engine and local model digests are in the repair records.
* GPU pilots used pinned [Qwen3 8B](https://huggingface.co/Qwen/Qwen3-8B/tree/b968826d9c46dd6066d109eabc6255188de91218) FP16 Transformers weights with thinking disabled and [Qwen3.6 35B A3B](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF/tree/a483e9e6cbd595906af30beda3187c2663a1118c) UD-Q4_K_M with default thinking through Ollama. Both used greedy decoding. Kaggle native runs used provider defaults for reasoning. The hosted output requests were 8,192 tokens per repair or restoration call and 16,384 per planning call.
* Every nonempty reply was offered to a restricted Python interpreter. The repair and restoration tracks used the standard library. The Kaggle native planning environment advertised the standard library. The GPU planning workers also passed a SciPy MILP preflight. Differences in model size, reasoning, libraries and budgets prevent a clean cross-runner ranking.
* [PLE-Bench](https://ple-bench.com/) informed the use of engineering deliverables and held-out checks. [AgenticRL-Bench](https://agenticrl-bench.env-lab.ai/) informed the incident format and all-checks pass rule. This pilot contains no matched rerun of either benchmark. The results do not establish a harder benchmark, professional validity or universal model failure.
