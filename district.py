"""Cross-plant contracts. Exact search over dispatch-optimal equipment packages."""
from itertools import product
from random import Random
from brief import brief
from plant import capital, replay
from oracle import schedule
from suite import compact


def usage(p, ids, base):
    return tuple(p["hours"][j][i] if base is None or i != base[j] else 0
                 for j, i in enumerate(ids))


def packages(site, base=None):
    items = []
    for ids in product(*(range(len(x)) for x in site["catalog"])):
        cost = capital(site, ids, base)
        if cost is None:
            continue
        run = schedule(site, ids, base is not None)
        if run:
            items.append((cost + run[0], ids, usage(site, ids, base), run[1]))
    return sorted(items)


def allocate(lists, limits):
    """Branch-and-bound with a relaxation dropping all remaining crew caps."""
    if any(not options for options in lists):
        return None
    floor = [sum(x[0][0] for x in lists[i:]) for i in range(len(lists) + 1)]
    needed = [tuple(sum(min(x[2][j] for x in group) for group in lists[i:])
                    for j in range(4)) for i in range(len(lists) + 1)]
    reached = {}
    best = None

    def visit(i, left, cost, kits, policies):
        nonlocal best
        prior = reached.get((i, left))
        if prior is not None and prior <= (cost, kits):
            return
        reached[i, left] = cost, kits
        if i == len(lists):
            cand = cost, kits, policies
            if best is None or cand < best:
                best = cand
            return
        for fee, ids, hours, dispatch in lists[i]:
            if best and cost + fee + floor[i + 1] > best[0]:
                break
            if any(a + m > b for a, b, m in zip(hours, left, needed[i + 1])):
                continue
            remain = tuple(b - a for a, b in zip(hours, left))
            visit(i + 1, remain, cost + fee, kits + [list(ids)], policies + [dispatch])
    visit(0, tuple(limits), 0, [], [])
    return best


def solve_district(d):
    targets, solution, base = {}, {}, [None] * len(d["plants"])
    for phase in ("A", "B"):
        items = [packages(p, b) for p, b in zip(d["plants"], base)]
        best = allocate(items, d["limits"][phase])
        if best is None:
            return None
        targets[phase], base, dispatch = best
        solution[phase] = [{"kit": ids, "dispatch": q} for ids, q in zip(base, dispatch)]
        if phase == "A":
            targets["kit"] = base
    return targets, solution


def assess(d, answer, gold):
    if type(answer) is not dict or set(answer) != {"A", "B"}:
        return {"pass": False, "reason": "schema"}
    result = {"pass": False}
    base = [None] * len(d["plants"])
    for phase in ("A", "B"):
        designs = answer[phase]
        if type(designs) is not list or len(designs) != len(base):
            result[phase] = {"feasible": False, "reason": "count"}
            return result
        total, used, ids = 0, [0]*4, []
        for j, (p, design, b) in enumerate(zip(d["plants"], designs, base)):
            test = replay(p, design, b)
            if not test["feasible"]:
                result[phase] = dict(test, plant=j)
                return result
            total += test["cost"]
            ids.append(design["kit"])
            used = [n + x for n, x in zip(used, usage(p, design["kit"], b))]
        if any(x > y for x, y in zip(used, d["limits"][phase])):
            result[phase] = {"feasible": False, "reason": "crew", "used": used}
            return result
        optimal = total == gold[phase] and (ids == gold["kit"] if phase == "A"
                                           else result["A"]["optimal"])
        result[phase] = {"feasible": True, "cost": total, "crew": used, "optimal": optimal}
        base = ids
    result["pass"] = result["B"]["optimal"]
    return result


def instructions(d):
    header = f"""RecommissionBench | {d['id']} | District contract
The following four site briefs are local specifications. Replace their objectives,
tie-breaking and response instructions with this district contract.
A: minimize the SUM of all four original site costs subject to crew limits A.
Select the lexicographically smallest concatenation of all four kits in site order
among cost ties. Ignore B at this stage. Site kits need not be individually optimal.
B: each site's incumbent is its selected district A kit. Obey all four site change
orders simultaneously. Minimize the SUM of all four revised site costs under crew
limits B. Any tied optimum is accepted. In each phase independently, for each slot j,
sum hours[j][selected row ID] across all sites that buy that slot in that phase.
A buys all slots. B buys changed slots only. Each of these four sums must be <= the
corresponding phase limit. Hours are constraints only. Site scenarios are local,
with no additional coupling. Return ONLY one JSON object with keys A and B, each
a LIST of four objects in site order. Each object has exactly two keys, "kit" (list
of four integer row IDs) and "dispatch" (one list of integer q values per path in
input order, one q per hour). Do not nest A/B inside a site. All indices start at 0.
Crew limits: {compact(d['limits'])}"""
    sections = [header]
    for i, p in enumerate(d["plants"]):
        body = brief(p)
        local = body[body.index("All indices"):body.index("A. Use paths")]
        local += """A uses original paths and charges all four purchase costs plus operating cost.
B starts from the district A kit for this site, with every order.edits tuple
[path,hour,column,new_value] applied as an absolute replacement to original paths.
Change the row ID at slot order.recall, keep slot order.locked, and change at most
order.max_changes slots total. Replan dispatch. Site B cost is revised operating
cost plus purchase cost and order.labor[j] for each changed slot j only. No salvage.
"""
        sections.append(f"Site {i} / {p['kind']}\n" + local +
                        "Use the district objective and tie rule above.\n" + compact(p))
    return "\n\n".join(sections)


def coupled(lists, rng):
    """Sample a cap violation and retain only strictly costly trade-offs."""
    if any(not x for x in lists):
        return None
    separate = sum(x[0][0] for x in lists)
    total = [sum(x[0][2][j] for x in lists) for j in range(4)]
    for _ in range(25):
        limits = [t + rng.randint(0, 4) for t in total]
        choices = [j for j in range(4) if total[j] > 1]
        if not choices:
            return None
        for j in rng.sample(choices, min(2, len(choices))):
            limits[j] = max(0, total[j] - rng.randint(1, 3))
        if any(sum(min(x[2][j] for x in group) for group in lists) > lim
               for j, lim in enumerate(limits)):
            continue
        best = allocate(lists, limits)
        if best and best[0] > separate:
            return limits, best, separate
    return None


def district_case(label, sites, seed):
    rng = Random(str(seed))
    # Dispatch under a given kit does not depend on crew consumption.
    local = [packages({**p, "hours": [[0]*len(cat) for cat in p["catalog"]]})
             for p in sites]
    for _ in range(100):
        plants = [{**p, "hours": [[rng.randint(1, 7) for _ in cat]
                                  for cat in p["catalog"]]} for p in sites]
        first = coupled([[(cost, ids, usage(p, ids, None), q)
                          for cost, ids, _, q in options] for p, options in zip(plants, local)], rng)
        if not first:
            continue
        second = coupled([packages(p, ids) for p, ids in zip(plants, first[1][1])], rng)
        if not second:
            continue
        d = {"id": label, "kind": "district", "plants": plants,
             "limits": {"A": first[0], "B": second[0]}}
        gold = {"kit": first[1][1]}
        solution, relaxed = {}, {}
        for phase, (_, (fee, kits, policies), lower) in zip(("A", "B"), (first, second)):
            gold[phase] = fee
            relaxed[phase] = lower
            solution[phase] = [{"kit": k, "dispatch": q} for k, q in zip(kits, policies)]
        if not assess(d, solution, gold)["pass"]:
            raise AssertionError(label)
        return {"project": d, "target": gold, "solution": solution, "prompt": instructions(d),
                "uncoupled": relaxed}
    raise RuntimeError(label)
