"""Sample project documents. Reject projects lacking a feasible sequential solution."""
from random import Random
from plant import FIELDS, grade
from oracle import solve

# options per equipment type, hours, paths, shared hours
SIZES = {"probe": (3, 5, 2, 2), "field": (4, 7, 3, 3), "stress": (5, 9, 4, 4)}


def catalog(kind, n, rng):
    cats = [[], [], [], []]
    for i in range(n):
        fee = lambda: 40 + 38 * i + rng.randrange(33)
        m = 2 + min(2, i)
        cap = 3 + i
        if kind == "cooling":
            rows = [[fee(), m, 3 + i, int(i >= 2) + int(i >= 4)],
                    [fee(), cap, 2 + i // 2], [fee(), 12 + 4*i],
                    [fee(), 11 + 3*i]]
        elif kind == "water":
            rows = [[fee(), m, 19 + 7*i], [fee(), cap, 2 + i // 2],
                    [fee(), max(1, 3-i), min(4, 2+i)], [fee(), 13 + 4*i]]
        elif kind == "power":
            rows = [[fee(), m, 10 + 4*i], [fee(), cap, 1 + i],
                    [fee() + 42*i, i, 2 + 3*i], [fee(), 4 + 3*i]]
        else:
            rows = [[fee(), m, 9 + 3*i], [fee(), cap, 1 + i//2],
                    [fee(), 17 + 6*i, 2 + i], [fee(), 11 + 3*i]]
        for cat, row in zip(cats, rows):
            cat.append(row)
    for cat in cats:
        rng.shuffle(cat)
    return cats


def sample(kind, size, rng):
    n, h, count, r = SIZES[size]
    def hour():
        z = {"power": rng.choice([0, 0, 1, 1]), "gantry": rng.randint(2, 8),
             "water": rng.randint(0, 5), "cooling": rng.randint(0, 3)}[kind]
        return [rng.randint(1, 3), z, rng.randint(0, 3), 0, rng.randint(1, 6)]
    common = [hour() for _ in range(r)]
    paths, edits = [], []
    for k in range(count):
        path = common + [hour() for _ in range(h-r)]
        path[rng.randrange(r, h)][3] = 1
        t = rng.randrange(r, h)
        edits.append([k, t, 0, path[t][0] + 1])
        u = rng.randrange(r, h)
        edits.append([k, u, 4, path[u][4] + 3])
        paths.append(path)
    recall, locked = rng.sample(range(4), 2)
    return {"kind": kind, "catalog": catalog(kind, n, rng),
            "initial": 2, "reveal": r, "paths": paths,
            "weights": [rng.randint(1, 3) for _ in paths],
            "order": {"recall": recall, "locked": locked, "max_changes": 2,
                      "labor": [rng.randint(15, 54) for _ in range(4)], "edits": edits}}


def make(kind, size, seed, label):
    if kind not in FIELDS or size not in SIZES:
        raise ValueError((kind, size))
    rng = Random(f"rcb1/{kind}/{size}/{seed}")
    for _ in range(100):
        p = sample(kind, size, rng)
        p["id"] = label
        result = solve(p)
        if result is not None:
            gold, answer = result
            if not grade(p, answer, gold)["pass"]:
                raise AssertionError(label)
            return p, gold, answer
    raise RuntimeError(f"No feasible instance found for {label}")
