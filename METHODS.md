# Evaluation protocol and technical notes

The [Python study](TOOLS.md) reports the hosted experiment with simulator feedback separately from the offline comparison without feedback. Both retain the original cost and feasibility rules.

## Research question

Can a solver minimize total cost across multiple physical constraints, honor an information boundary, and respond optimally to a specified change order? The experiment isolates this capability with finite integer plants. It does not measure drawing quality, real building-code interpretation, document retrieval or safe operation of physical equipment.

[PLE](https://arxiv.org/abs/2610.30537) motivates the use of feasibility gates on engineering deliverables. [ENGDESIGN](https://arxiv.org/abs/2509.16204) motivates executable evaluation of designs. [GSM-Symbolic](https://arxiv.org/abs/2410.05229) motivates repeated instances with varying numerical parameters. RecommissionBench adds a sequential, tie-defined change order to each generated project and keeps the grader deterministic. These works informed the design. No task data or reference solutions were imported.

## Sampling and scales

Each single-plant cell has 12 public and eight private instances. Each district cell has four public and four private instances. A district uses four fresh sites. None of the constituent path sets repeats across the released and frozen corpora.

| Level | Options per slot | Hours | Paths per plant | Shared initial hours |
|---|---:|---:|---:|---:|
| Probe | 3 | 5 | 2 | 2 |
| Field | 4 | 7 | 3 | 3 |
| Stress | 5 | 9 | 4 | 4 |

The random stream controls prices, site loads, operating conditions, outages, edit positions, contract slots and catalog permutations. Each path has a one-hour capacity cut after revelation. The change order increases demand and price at specified indices. The two edits may affect the same hour. The stages are sequential in the objective. Both are visible in one brief, so this tests adherence to the first objective, not surprise in a live interaction.

Reject a candidate site when the lexicographically selected A winner has no feasible B or A itself has no solution. For districts, sample per-row crew hours and tighten two available budgets when possible. Keep a case only when both phases are feasible and both have strictly higher minimum cost than the respective unconstrained site sums. B's relaxation uses the district A incumbent. This selection favors active constraints and solvable pairs. It never consults an LLM response.

## Exactness argument

For fixed equipment, the state at an hour boundary is the pair (inventory or backlog, previous control). The initial state is (2, 0). Every legal next integer control, its cost and its successor depend only on this pair and the current row. The forward search keeps a minimum-cost prefix per state up to revelation. Prefix rows are identical across paths. A more expensive prefix to the same state cannot improve any subsequent outcome.

After revelation, each path can be optimized independently for that state. The backward recursion has terminal cost zero at the required inventory and infinity elsewhere. For every earlier state it minimizes the current fee plus the successor cost. The common prefix cost is multiplied by the sum of scenario weights. The cheapest weighted continuation over all reachable reveal states is therefore an exact policy. All weights are positive. The solver enumerates eligible kits, optionally dropping candidates whose purchase bill alone exceeds an incumbent total. Every other cost is nonnegative.

For districts, once the kit is fixed, crew use is fixed and dispatch decisions remain local. Each site therefore offers a finite list of (cost, kit, hours, policy) packages. The allocator visits sites in order. It prunes only on a lower bound from remaining unconstrained site minima, insufficient resources even at the minimum required hours, or a dominated prefix at identical remaining resources. Cost equality is preserved for kit tie-breaking. A chooses the lexicographically smallest optimal kit vector. B uses the frozen A kit and permits any equally optimal design.

The direct JSON scorer recomputes all costs and state transitions, ignores no missing paths and rejects duplicate keys, non-integer controls, booleans and nonfinite values. Each submission has a 65,536-byte file limit. A single enclosing Markdown JSON fence is accepted. The generator and reference search share the transition function with replay. To reduce common-mode error, [audit.py](audit.py) independently implements the equations and enumerates complete control strings on short projects. Unit tests compare the district allocator with exhaustive Cartesian search on 64 small random tables.

Version 1.1 adds [a second implementation](audit_district.py) for district targets. It computes costs in one recursion over a scenario tree, then combines site options in a sparse table indexed by consumed hours. One site option can dominate another only when it uses at most the same hours in every slot and has a lower cost or an equally low cost with an earlier kit. The independent implementation agreed on both costs and the selected initial kits for all 12 public and 12 frozen districts. Shared assumptions in the written specification remain possible.

## Measurement rules

* One attempt per prompt, in a new session. Use the provided prompt unchanged and record model revision, tool access, sampling settings, token limits, cost and wall time where available. Retain raw responses separately. Never grant the solver access to reference code, answer files or earlier runs.
* A project passes only if both sequential optima are met. The initial kit tie rule is part of the specification. Report singles and districts separately, plus the share feasible in both phases. Inspect each failure reason so syntax errors are distinguishable from physical violations.
* Report the scheduled denominator, scored count and provider errors. Absent answers yield no credit in the offline scheduled score. For model comparisons on Kaggle, compare completed attempts on the same cases. An unavailable service is unmeasured. Treat inferences from one district as descriptive only.
* For a tool-enabled study, isolate one case per offline workspace, expose only the case brief, permit a fixed Python environment and report the same time and token limits across models. Keep task-specific tools and network access disabled. Separate those results from the no-tool Kaggle pilot.
* For a stronger future comparison, evaluate matched agents across fresh private instances and PLE under matched tools and budgets, with repeated trials. Report project-level score distributions and paired differences between agents within each suite. Do not pool the two suites' scoring scales.

## Reproduction and holdout

Generate new directories using the following commands. Run the public commands with the same software revision to rebuild the development cases.

```sh
python suite.py build/dev --baselines
python portfolios.py build/dev
python audit.py build/dev/vault.jsonl
python native.py
python suite.py private/new --blind --count 8
python portfolios.py private/new
python release.py build/dev private/new build/export
```

The last command prepares a new release, including new commitments and regenerated public reference files. Run it in a clean copy. The original holdout cannot be recovered from this repository. Each private batch uses a locally generated random nonce. The generator and problem family are public, so fresh instances limit verbatim lookup but cannot prevent template-specific strategies.

Private and public batches reuse position labels. Key evaluation records by **split, project ID and project digest**. The project digest is SHA-256 of UTF-8 JSON serialized with sorted keys, ASCII escaping, and comma and colon separators without spaces. The target commitment uses the same encoding of the two-element list [project, target]. The latter binds costs and the selected A kit to that exact project. On disclosure, compare both digests with [the manifest](data/holdout_commitments.jsonl). No private case is supplied to the hosted pilot.
