"""Exact finite search. No LLM, solver package or floating-point arithmetic."""
from functools import lru_cache
from itertools import product
from plant import capital, kit, replay, scenarios, step


def schedule(p, ids, revised=False, clairvoyant=False):
    """Forward DP on the common prefix, backward DP after the observation."""
    gear = kit(p, ids)
    kind, s0 = p["kind"], p["initial"]
    paths = list(scenarios(p, revised))
    h = len(paths[0])
    r = 0 if clairvoyant else p["reveal"]
    weights = p["weights"]

    @lru_cache(None)
    def edges(k, t, s, last):
        row = paths[k][t]
        found = []
        for q in range(max(0, last - 2), min(gear[0][1] - row[3], last + 2) + 1):
            move = step(kind, gear, s, last, q, row)
            if not isinstance(move, str):
                found.append((q, *move))
        return found

    @lru_cache(None)
    def suffix(k, t, s, last):
        if t == h:
            return (0, ()) if s == s0 else None
        best = None
        for q, n, fee in edges(k, t, s, last):
            tail = suffix(k, t + 1, n, q)
            if tail is not None:
                cand = (fee + tail[0], (q,) + tail[1])
                if best is None or cand < best:
                    best = cand
        return best

    front = {(s0, 0): (0, ())}
    for t in range(r):
        new = {}
        for (s, last), (cost, prefix) in front.items():
            for q, n, fee in edges(0, t, s, last):
                candidate = (cost + fee, prefix + (q,))
                if (n, q) not in new or candidate < new[n, q]:
                    new[n, q] = candidate
        front = new
    best = None
    for (s, last), (cost, prefix) in front.items():
        obj, policy = cost * sum(weights), []
        for k, w in enumerate(weights):
            tail = suffix(k, r, s, last)
            if tail is None:
                break
            obj += w * tail[0]
            policy.append(list(prefix + tail[1]))
        else:
            candidate = obj, policy
            if best is None or candidate < best:
                best = candidate
    edges.cache_clear()
    suffix.cache_clear()
    return best


def optimize(p, base=None, *, clairvoyant=False, cheapest=False):
    options = []
    for ids in product(*(range(len(cat)) for cat in p["catalog"])):
        fixed = capital(p, ids, base)
        if fixed is not None:
            options.append((fixed, ids))
    best = None
    for fixed, ids in sorted(options):
        if best and fixed > best[0]:
            break
        run = schedule(p, ids, base is not None, clairvoyant)
        if run is not None:
            candidate = fixed + run[0], ids, run[1]
            if best is None or candidate < best:
                best = candidate
            if cheapest:
                break
    if best is None:
        return None
    return best[0], {"kit": list(best[1]), "dispatch": best[2]}


def solve(p, **mode):
    first = optimize(p, **mode)
    if first is None:
        return None
    base = first[1]["kit"]
    second = optimize(p, base, **mode)
    if second is None:
        return None
    gold = {"A": first[0], "B": second[0], "kit": base}
    return gold, {"A": first[1], "B": second[1]}
