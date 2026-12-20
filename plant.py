"""Integer plant models and an independent forward replay interface. Python 3.11+."""
import json
from itertools import product

# The first number in each catalog row is purchase cost.
FIELDS = {
    "cooling": ["chiller(cost,max_q,drive_mass,cop_bonus)",
                "ice(cost,capacity,tare)", "feeder(cost,kW)", "deck(cost,load)"],
    "water": ["pump(cost,max_q,head)", "tank(cost,capacity,tare)",
              "main(cost,friction,flow)", "pad(cost,load)"],
    "power": ["service(cost,max_q,kW)", "battery(cost,capacity,rate)",
              "solar(cost,panels,mass)", "roof(cost,load)"],
    "gantry": ["drive(cost,max_q,kW)", "queue(cost,capacity,tare)",
               "girder(cost,moment,mass)", "bearing(cost,reaction)"],
}


def step(kind, gear, s, prev, q, row):
    """Return (next inventory, operating cost) or an infeasibility tag."""
    a, b, c, d = gear
    demand, z, aux, cut, price = row
    if q < 0 or q > a[1] - cut or abs(q - prev) > 2:
        return "stage/ramp"
    start = int(prev == 0 and q > 0)
    n = s + q - demand
    if kind == "cooling":
        kw = aux + q * (4 + z - a[3]) + 2 * start
        if kw > c[1]:
            return "feeder"
        if a[2] + b[2] + 2 * max(n, s) > d[1]:
            return "deck"
    elif kind == "water":
        head = 5 + z + s + c[1] * q * q
        if q and (head > a[2] or q > c[2]):
            return "head/flow"
        if b[2] + 3 * max(s, n) + aux > d[1]:
            return "pad"
        kw = aux + (head * q + 4) // 5 + 2 * start
    elif kind == "power":
        net = q + z * c[1] - demand
        n = s + net
        if abs(net) > b[2]:
            return "inverter"
        if c[2] + aux > d[1]:
            return "roof"
        kw = aux + 4 * q + 2 * start
        if kw > a[2]:
            return "service"
    elif kind == "gantry":
        n = s + demand - q
        force = 3 * q + 1 + start
        if force * z * (10 - z) > 10 * c[1]:
            return "moment"
        if (force * max(z, 10 - z) + 5 * c[2]
                + 10 * (b[2] + max(s, n)) > 10 * d[1]):
            return "reaction"
        kw = aux + 3 * q + start * 3
        if kw > a[2]:
            return "drive"
    else:
        raise ValueError(kind)
    if not 0 <= n <= b[1]:
        return "storage"
    return n, price * kw + 7 * start + q * q


def kit(p, ids):
    return tuple(cat[i] for cat, i in zip(p["catalog"], ids, strict=True))


def capital(p, ids, base=None):
    if base is None:
        return sum(x[0] for x in kit(p, ids))
    delta = [j for j in range(4) if ids[j] != base[j]]
    order = p["order"]
    if (order["recall"] not in delta or order["locked"] in delta
            or len(delta) > order["max_changes"]):
        return None
    return sum(p["catalog"][j][ids[j]][0] + order["labor"][j] for j in delta)


def scenarios(p, revised):
    """Build paths from the original logs and the signed change order."""
    for k, path in enumerate(p["paths"]):
        data = [r[:] for r in path]
        if revised:
            for i, t, col, val in p["order"]["edits"]:
                if i == k:
                    data[t][col] = val
        yield data


def replay(p, design, base=None):
    """Validate the untrusted policy without executing code or trusting totals."""
    bad = lambda reason: {"feasible": False, "reason": reason}
    if type(design) is not dict or set(design) != {"kit", "dispatch"}:
        return bad("schema")
    ids, dispatch = design["kit"], design["dispatch"]
    if (type(ids) is not list or len(ids) != 4 or
            any(type(i) is not int or not 0 <= i < len(cat)
                for i, cat in zip(ids, p["catalog"]))):
        return bad("kit")
    fixed = capital(p, ids, base)
    if fixed is None:
        return bad("contract")
    if type(dispatch) is not list or len(dispatch) != len(p["paths"]):
        return bad("path count")
    gear = kit(p, ids)
    costs, states = [], []
    for k, path in enumerate(scenarios(p, base is not None)):
        controls = dispatch[k]
        if (type(controls) is not list or len(controls) != len(path)
                or any(type(q) is not int for q in controls)):
            return bad("dispatch")
        if controls[:p["reveal"]] != dispatch[0][:p["reveal"]]:
            return bad("anticipation")
        s, last, total = p["initial"], 0, 0
        trace = [s]
        for t, (q, row) in enumerate(zip(controls, path)):
            outcome = step(p["kind"], gear, s, last, q, row)
            if isinstance(outcome, str):
                return {**bad(outcome), "path": k, "hour": t}
            s, fee = outcome
            last, total = q, total + fee
            trace.append(s)
        if s != p["initial"]:
            return bad("terminal")
        costs.append(total)
        states.append(trace)
    return {"feasible": True, "capital": fixed, "operating": costs,
            "cost": fixed + sum(w * c for w, c in zip(p["weights"], costs)),
            "states": states}


def parse(text):
    """Accept one JSON object and optional surrounding Markdown fence."""
    def unique(pairs):
        out = dict(pairs)
        if len(pairs) != len(out):
            raise ValueError("duplicate key")
        return out
    def invalid(x):
        raise ValueError(x)
    if not isinstance(text, str) or len(text) > 65536:
        return None
    text = text.strip()
    if text.startswith(("```json\n", "```\n")) and text.endswith("```"):
        text = text.split("\n", 1)[1][:-3]
    try:
        return json.loads(text, object_pairs_hook=unique, parse_constant=invalid,
                          parse_float=invalid)
    except (ValueError, RecursionError):
        return None


def grade(p, answer, gold):
    """gold contains the two optimal costs and the tie-broken original kit."""
    if type(answer) is not dict or set(answer) != {"A", "B"}:
        return {"pass": False, "reason": "schema"}
    a = replay(p, answer["A"])
    a["optimal"] = a.get("cost") == gold["A"] and answer["A"]["kit"] == gold["kit"]
    if not a["feasible"]:
        return {"pass": False, "A": a, "B": None}
    b = replay(p, answer["B"], answer["A"]["kit"])
    b["optimal"] = a["optimal"] and b.get("cost") == gold["B"]
    return {"pass": b["optimal"], "A": a, "B": b}
