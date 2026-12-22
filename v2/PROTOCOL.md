# V2 evaluation protocol

## Incident repair

The importer and wind monitor are clean-room reconstructions of failure mechanisms documented by [NASA](https://ntrs.nasa.gov/api/citations/20230005922/downloads/20230005922.pdf#page=160) and [AEMO](https://aemo.com.au/-/media/files/electricity/nem/market_notices_and_events/power_system_incident_reports/2017/integrated-final-report-sa-black-system-28-september-2016.pdf?hash=7C24C97478319A0F21F7B17F470DCA65&la=en#page=69). The software, data and detailed acceptance rules are constructed for this benchmark. They are unsuitable for operational use.

The participant sees the specification, a broken starter and one public example. The Python tool runs every nonempty reply and returns public feedback only. Stop at the first example success or after three calls. Keep the last complete numeric example output's program. Evaluate once against 24 committed cases per incident with no further model calls. Every case runs separately in a fresh restricted interpreter. The reference calculations and comparison run outside it. The two references must match before any score is used.

Require correct numeric arrays on every case for a pass. An engineering miss requires complete numeric outputs on all cases and at least one incorrect value. If any output is absent or malformed, report that trial separately. Show outcomes by family including all exclusions. Give no credit for length, prose, formatting or matching source code. One trial per model and incident. Stop and audit on infrastructure errors.

Local Hugging Face pilots use greedy decoding through Ollama with seed 42, 8192 context, 1536 generated tokens per call, optional Qwen thinking disabled. Any hosted runs use the same examples and stopping rules in a separate stratum. Do not pool the repair and planning scores. The hidden commitments hash compact sorted JSON of the task, group, input and expected numeric list. The brief hash binds the public examples.

## Planning

The fixed first challenge is island-00. Choose the plan before learning which feeder and water-main transfer occurs. A score applies to one complete, fixed vector of bid choices. All models get the same incumbent, cost ceiling and project interface. The incumbent is a serviceable retrofit supplied by the site. It is never a default answer.

## Endpoints

* Report scheduled runs, completions, actual executions, runs with a complete design, feasible designs, designs within budget, and exact designs. The engineering denominator consists of trials that explicitly produced a complete, in-range proposal and finished without a service interruption. Invalid lengths, runtime failures without a design, and missing replies are separate. Never infer what an unsubmitted design would have done.
* A pass requires feasibility on every scene and cost no higher than floor(1.005 times the certified minimum). Report exact achievement separately. Count all different optimal vectors equally. A feasible miss has a positive excess in cost units and a percentage gap. An infeasible miss requires a witness with the rule, scene or resource, observed value and allowed bound. Never assign cost regret to a physically impossible plan.
* Four fresh Python calls, with the best explicitly submitted feasible plan retained. Stop at an exact optimum. Earlier feasibility feedback can guide subsequent code. The tool supplies check, detailed simulate, and one-block local descent polish. No network, filesystem or outside help for generated code. A new interpreter receives the best feasible state as a starting point. It never receives the target, reference source or hidden inputs. The brief discloses the acceptance ceiling. Score the best feasible proposal among explicit submissions, otherwise retain the one breaking the fewest checks then the cheapest. A repaired first draft is eligible.
* Use one public case per pilot model. Record provider, revision, execution environment, decoding, requested output limits, and actual usage where available. GPU pilots request 16,384 output tokens per call. Use greedy decoding for Hugging Face evaluations, disable optional thinking for the Transformers track, and retain model defaults for the GGUF reasoning mode. For Kaggle native agents request the same token ceiling on every call and use supported provider reasoning. Keep engine strata and any smaller CPU pilots separate. Compare matched settings only. Report any change to these settings and the reason. Include setup errors in the run accounting. Do not retry a successful generation for a better score.
* Distinguish a program that only submits the supplied design or tutor heuristic from an independent algorithm. The delivered plan is a measurable result. Tying the control alone is weak evidence about independent engineering ability.
* Compare transfer only on precommitted cases from a separate split. Code that assumes the public dimensions or fails to run elsewhere is a transfer limitation. Do not equate replay with a new attempt. The first pilot concerns the public case only.
* A single case cannot rank models, establish universal failure or establish superiority to PLE. A comparative claim would require repeated agents on matched tools, time, tasks and common endpoints, with exclusions and uncertainty reported. PLE's published score is a different outcome.

## Release integrity

The public generator is independent of model outputs. Publish every case with its incumbent and certificate status. A time-limited lower bound is not an optimality certificate. Only closed gaps can be used for exact scoring. Keep the hidden instances local and publish commitments. Code and data are synthetic and have no professional validation.

## Exploratory extension on 22 December 2026

The first pilot revealed that the example heuristic alone clears island-00. Retain all first-pilot runs. Before running any agent on the three larger islands, select the one with the largest relative gap after the same deterministic descent. This selects island-03. Apply the original four-call budget, stopping rule and 0.5% acceptance criterion. Label this adaptive selection explicitly and report results separately. The hosted incident workbench uses a requested 8,192 output tokens per call. The Kaggle native workbench displays public example matches only. Only the separate offline evaluation can issue an incident verdict.

## Restoration extension

After the initial seven native agents cleared both repair incidents, freeze a separate follow-up problem. Estimate the exact price of restoring a wind-dependent network with uncertain future net loads. Decisions must be identical up to each branch. A single four-entry price vector is checked per private tree, with eight trees in four families. The example has three inventories. The function must support the supplied stock list. Count only complete results on every tree as eligible. Follow the same public feedback and stopping rules as for incident repair, including the 8,192 requested tokens and three-call limit. Use the Kaggle validation model and a subset of the native cohort within remaining inference credits. Report this adaptive extension separately. The risk-neutral and risk-sensitive policy values can differ, even when every operating constraint is respected.
