"""Frozen agent protocol and outcome classifier for v2."""
import hashlib
import json
import re
from v2.simulator import simulate, vector

TURNS=4
TOKENS=16384
SPEC="""Your engineering team must recommission a district through a feeder and water-main transfer. Write executable Python to minimize the worst invoice. Each reply is a fresh offline Python program, optionally fenced. Use submit(x) with a list of one zero-based bid index per block. You may also define solve(D) or set answer=x. You have four program calls. Your cheapest submitted feasible design counts. A new process has 180 CPU seconds. No Internet or files.

D contains the full project. best is a fresh list holding the best feasible design so far, initially D["start"]. check(x) returns a dict with complete, feasible, cost, fixed, scenario_costs, violations, by_kind and examples. simulate(D,x,True) adds readings and failures. polish(x) tries feasible one-block improvements in block order until locally stable, returning a list. You may use it for a first bid or as part of a larger search. Calling polish alone does not submit. Submit an improved feasible design early, then search beyond local moves. Example valid first program:
x = polish(best)
print(check(x))
submit(x)

Each block i has menu D["bids"][i]. Select ONE certified bid for all scenarios before the transfer. Bid b includes buy, rework, four crew quantities, outage hours, required head, and two flattened integer traces power and water. Bids already include local dispatch and replacement work. Never mix traces within a bid. All pre-transfer draws of the same bid are identical between scenarios. The incumbent is feasible. Reduce its invoice.

Crew totals across all blocks must fit the four limits crew/j. Sum outage hours per group in D["yards"] against outage/j. For scene s in D["scenes"] and tick t use h=s*D["periods"]+t. Both parent arrays scene["pipe"][t] and scene["feed"][t] refer to the incoming links of the blocks. A parent is either -1 for a root or an earlier block. Include the root link itself. Transfer changes routes from tick 2. Water Q[i] is total water[h] in block i's pipe subtree. For every i with D["booster"][i]>=0 add D["gain"][i]*Q[i] electrical demand at that booster block, even if it lies on another feeder. Electrical P[i] is the feed-subtree sum of the resulting local draws, including power[h].

At every s/t/i the voltage drop V is sum(ohm[j]*P[j]) over the feed path to i. Head H is the selected bid's head at i plus sum(friction[j]*Q[j]**2) along the pipe path. Breaker heat T at i is 4*P_now**2+2*P_previous**2+P_two_ticks_ago**2. Keep the history at the same block across switching. Missing history at scene start is zero. Compare to D["limits"] with keys V/s/t/i, H/s/t/i, T/s/t/i using decimal indices. Every bound is inclusive.

Cost = sum(buy+rework) plus the maximum scene bill. A bill is the dot product of scene["tariff"] and total grid draw (sum of root P at each tick), plus D["demand_rate"] times the largest sum of two adjacent total draws in that scene. Cost matters only for feasible plans. All fields are exact integers. The simulator implements these rules. There is no award for a specific representation, matching a particular vector, or explaining a solution.
"""


def brief(d, ceiling, libraries):
    return (SPEC+f"\nAvailable modules: {libraries}. Use Python immediately. "
            f"There are {len(d['bids'])} blocks, {len(d['bids'][0])} bids each, "
            f"{len(d['scenes'])} scenes, {d['periods']} ticks. Initial bid indices "
            f"{d['start']}. Initial cost {simulate(d,d['start'])['cost']}. "
            f"The signed acceptance ceiling is {ceiling}. Lower is better.")


def classify(d, plan, optimum):
    report=simulate(d,plan)
    if not report["complete"]:
        return {"eligible":False,"outcome":"missing"}
    cap=optimum*1005//1000
    if not report["feasible"]:
        return dict(eligible=True,outcome="constraint",passed=False,
                    violations=report["by_kind"],witness=list(report["examples"][0]))
    cost=report["cost"]
    if cost<optimum:
        raise ValueError("Feasible design beats the reference. Suspend scoring.")
    return dict(eligible=True,outcome="exact" if cost==optimum else
                ("within_budget" if cost<=cap else "over_budget"),
                passed=cost<=cap,cost=cost,excess=cost-optimum,
                gap_percent=round(100*(cost-optimum)/optimum,5))


def prefer(d,previous,offered):
    x=vector(offered,d)
    if x is None:
        return previous
    new=simulate(d,x)
    if previous is None:
        return x
    old=simulate(d,previous)
    rank=lambda r: (r["violations"],r["cost"])
    return x if rank(new)<rank(old) else previous


def exercise(d,optimum,ask,run,log,libraries):
    incumbent=d["start"][:]
    chosen=None
    prompt=brief(d,optimum*1005//1000,libraries)
    for turn in range(1,TURNS+1):
        raw=ask(prompt)
        code=source_text(raw or "")
        rec=dict(turn=turn,executed=bool(code),chars=len(code),
                 source_sha256=hashlib.sha256(code.encode()).hexdigest())
        reply=run(code,d,incumbent) if code else {"runtime":"no source"}
        candidate=vector(reply.get("plan"),d)
        feedback={"output":str(reply.get("log",""))[-950:]}
        if candidate is None:
            rec["status"]="runtime" if "runtime" in reply else "missing"
            if reply.get("exit")==-24 or "time limit" in reply.get("runtime",""):
                rec["status"]="timeout"
            if not code:
                rec["status"]="no_source"
            feedback["issue"]=reply.get("runtime","No complete design. Use submit(polish(best)) to start.")
        else:
            chosen=prefer(d,chosen,candidate)
            incumbent=prefer(d,incumbent,candidate)
            report=simulate(d,candidate)
            rec.update(status="design",plan=candidate,feasible=report["feasible"],cost=report["cost"])
            feedback["proposed"]=report
        log(rec)
        if chosen is not None and simulate(d,chosen)["feasible"] and simulate(d,chosen)["cost"]==optimum:
            break
        prompt=("Tool feedback "+json.dumps(feedback)+
                f"\nBest feasible input for your next call is best={incumbent}, cost "
                f"{simulate(d,incumbent)['cost']}. Calls remaining {TURNS-turn}. "
                "Write a full Python program and submit a candidate. Search for lower cost.")
    return classify(d,chosen,optimum),chosen


def source_text(raw):
    blocks=re.findall(r"\x60{3}(?:py(?:thon)?[0-9]*|)\s*\n(.*?)\x60{3}",raw,re.I|re.S)
    code=("\n".join(blocks) if blocks else raw).strip()
    try:
        literal=json.loads(code)
        if isinstance(literal,(list,dict)):
            return "submit("+repr(literal)+")"
    except (ValueError,RecursionError):
        pass
    return code
