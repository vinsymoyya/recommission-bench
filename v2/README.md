# RecommissionBench 2.0

**Can a working repair survive a new sequence of faults? Can a feasible design stay inside a tight budget when the networks switch?**

[Measured results](RESULTS.md) · [Evaluation rules](PROTOCOL.md) · [Kaggle dataset](https://www.kaggle.com/datasets/vinsymoyya/recommissionbench) · [Public Python workbench](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-v2-repairs/1) · [Island pilot](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-v2-island/1) · [Stress test](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-v2-stress/1)

## What broke

### Tracking an interplanetary spacecraft

The 1999 Mars Climate Orbiter investigation found a mismatch between the impulse units supplied by ground software and the units assumed for navigation. The discrepancy accumulated over repeated angular momentum dumps. See [NASA's case history, appendix A-12](https://ntrs.nasa.gov/api/citations/20230005922/downloads/20230005922.pdf#page=160).

Repair a small-forces importer. A retransmitted packet can be followed by a correction that moves its contribution across a bin boundary. The importer must reconcile revisions, convert units and retain the sign through cancellation and rounding. The hidden tests separate unit scaling, revision handling, rounding after aggregation and their interaction. One returned number per time bin lets the verifier check the entire series.

### Recovering from repeated voltage dips

On 28 September 2016, voltage disturbances in South Australia were associated with a sustained 456 MW reduction across nine wind farms. Some turbine controls had limits on the number of disturbances they would ride through in a given interval. The report identifies multiple mechanisms. A single counter does not explain the blackout. See [AEMO's final report, especially pp. 8, 48 and 69](https://aemo.com.au/-/media/files/electricity/nem/market_notices_and_events/power_system_incident_reports/2017/integrated-final-report-sa-black-system-28-september-2016.pdf?hash=7C24C97478319A0F21F7B17F470DCA65&la=en#page=69).

Repair a fleet monitor that should report available MW after every sample. One sustained sag can span several samples. Distinct events can expire exactly at a window boundary. Reconnection needs uninterrupted recovery and independent state for each farm. Checks cover expiration, hysteresis, restart and interacting farms.

Both histories motivate original simulations. All telemetry, operating rules, thresholds, starter code and expected outputs were constructed for this study. They are neither historical records nor operational recommendations. No professional engineering review has been performed.

## What the model can see

Each model receives [the contract, faulty function and a public example](incidents.py). An offline interpreter executes up to three proposed repairs and reports only public feedback. Kaggle displays whether the public example matched. A public match has no weight in the hidden verdict.

The frozen program processes 24 private inputs per incident, one isolated invocation at a time. The model never receives these inputs or their scores in chat. [The offline verifier](vault.py) compares the results after execution. The importer has an integer implementation and a separate decimal ledger. The wind monitor has a state machine and an independent search for online intervals. If the two calculations disagree, scoring stops. The [commitments](data/incident_commitments.json) and both briefs were [published before the incident trials](https://github.com/vinsymoyya/recommission-bench/commit/ba73aec). Private examples, seeds, transcripts and answer arrays stay off the public host. The public verifier source supports audits and fresh practice splits.

A model must pass all 24 checks for a repair to pass. A wrong number is evidence of a functional defect only when the program produced complete numeric outputs throughout. A runtime error or unusable response is reported separately. The [per-check receipts](evidence/repairs.jsonl) preserve the group, verdict and a digest of input, expected list and returned list. Independent readers can audit the counts. Reproducing the exact hidden run requires custody of the private inputs and original submissions.

## Restoration pricing

The [restoration challenge](https://www.kaggle.com/benchmarks/tasks/vinsymoyya/recommissionbench-v2-dispatch/1) extends the wind incident with an invented operating problem. It was added after seeing the repair results. A battery and standby generator must serve a tree of uncertain net loads. An operating decision is shared by all scenarios that still have the same history. Heat limits, generator ramping, minimum time on or off, terminal reserves and import prices restrict the schedule. Each quote minimizes total scenario cost plus a premium on the two most expensive paths. The task checks the exact quotes for several starting inventories, not a full dispatch trace.

The difficulty is deciding which alternatives to keep when combining branches. A policy that improves the worst future bill can raise the sum of bills. The branch containing the second-worst bill can change when two policies are combined. Minimizing the same scalar risk measure separately in each subtree loses useful alternatives on five of the eight private trees.

[One reference](dispatch_vault.py) retains nondominated triples of total, highest and second-highest cost. Another retains entire sorted path cost vectors and generates transitions by choosing next battery inventory. Both checked all eight [precommitted trees](data/dispatch_commitments.json) and a separate test enumerated complete policies on twelve tiny instances. [The full contract](restoration.py) and [offline scorer](dispatch_grade.py) are public. A public example match is only a smoke test. The extension is reported separately from both initial incidents.

## Coupled network design

Choose one bid per block before learning which contingency occurs. That bid fixes procurement, crew, rework, outage requirements and demand trajectories. Water flow can add electrical demand to a different feeder. Reconfiguration changes both routes, breaker heating retains prior draws, and the maximum scenario bill includes a peak charge. The model can simulate, optimize and resubmit in four Python calls. A solution must satisfy every limit and fall within 0.5% of the minimum total invoice. Exact designs are counted separately.

The [12 public projects](data/projects.jsonl) have [numerical solver records](evidence/targets.jsonl) and [deterministic control plans](evidence/controls.jsonl). A further [six planning instances](data/planning_commitments.jsonl) are reserved for future transfer experiments. They contribute no model scores here. The input format and complete equations are in [the agent brief](study.py).

[The optimizer](oracle.py) uses one binary decision per bid and an upper bound variable for the worst operating bill. Each scene and adjacent pair of periods supplies a linear cost bound. At an infeasible integer point, the solver adds a supporting plane for each violated convex quadratic limit. Convexity makes these necessary conditions for all feasible bids, so the relaxation yields a lower bound. Claim an exact cost only when the integer lower bound matches a feasible invoice. The recorded bounds come from floating-point HiGHS solves with a rounding tolerance, not formal proof objects. [A second implementation](audit.py) traces individual loads to the roots and checks every resource reading and invoice. The tests also compare the optimizer against enumeration on small projects.

## How the references were used

| Reference | Borrowed evaluation idea | Important difference |
| --- | --- | --- |
| [PLE-Bench](https://ple-bench.com/) | Inspect the work product and measure physical constraints. Keep unseen evaluation separate. | PLE reports 85 expert-reviewed tasks, with 56 in its hidden evaluation. Here the planning data is synthetic and the submitted product is a bid vector. |
| [AgenticRL-Bench on Kaggle](https://www.kaggle.com/benchmarks/eigent/agenticrl-bench) and [the original method](https://agenticrl-bench.env-lab.ai/) | Frame an incident as a working repair. Require every check to pass. | The reference uses three attempts per agent on 19 verifiable tasks. This pilot uses one trial per model and incident with multiple tool calls inside the trial. |

These studies differ in material, expertise, exposure, budgets and metrics. A head-to-head difficulty comparison would need common agents, matched compute and tool access, fresh tasks and repeated trials. No PLE or AgenticRL task assets were used.

## Reproduce and extend

Run from the repository root with Python 3.12. Public replay needs only the standard library. For the oracle tests install NumPy 2.2.6 and SciPy 1.15.3.

~~~sh
python -m unittest -v v2.test_release v2.test_restoration
python -m v2.vault --practice
python -m v2.practice impulse
python -m v2.practice ride
python -m v2.native
python -m v2.host_repair
python -m v2.dispatch
python -m v2.pack qwen8 qwen35
python -m v2.pack --stress qwen8 qwen35
python -m v2.hf_repair qwen8 qwen35
~~~

Save a candidate as `repair.py` with one function `solve(D)`. Run `python -m v2.practice ride repair.py` or substitute `impulse`. The scoring command requires Docker and uses fresh practice cases only. The no-file form prints a brief and performs no execution.

The practice command creates new cases under `build/practice`. The packaging commands only write scripts. They never call an inference provider. Use [the pinned model definitions](pack.py) and [inference driver](hf_worker.py) for GPU reproduction. The optional local driver expects the model names in [local.py](local.py), Ollama on loopback and a Linux x86-64 Docker engine with `python:3.12-slim`. It saves new runs under `runs/repairs`. Do not execute generated model source directly on the host.

For a fresh public planning solve, run `python -m v2.build --timeout 600`. Keep the solution file separate from the participant. The private release process uses [export.py](export.py) and [verify.py](verify.py) with the maintainer's local vault. The release has no dependency on a private model API key to check its public numerical results.

[Apache 2.0](../LICENSE) covers the original code and data. Linked reports, models and external benchmarks retain their respective terms.
