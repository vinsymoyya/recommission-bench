"""Independent exhaustive auditor for the 5-hour scale.

No imports from the reference solver, dynamics or scorer. Enumerates full control
strings, groups by shared prefixes, then minimizes over legal equipment tuples.
"""
import argparse
import json
from itertools import product
from pathlib import Path


def charge(p, gear, rows, seq):
    drive, store, third, last = gear
    stock, prev, amount = p["initial"], 0, 0
    for (load, z, aux, cut, tariff), q in zip(rows, seq):
        if q + cut > drive[1] or abs(prev - q) > 2:
            return
        ignition = (q != 0 and prev == 0)
        before, prev = stock, q
        stock += q - load
        energy = aux
        if p["kind"] == "gantry":
            stock = 2*before - stock
            f = 1 + 3*q + ignition
            reactions = [f*x + 5*third[2] + 10*(store[2] + max(before, stock))
                         for x in (z, 10-z)]
            if max(reactions) > last[1]*10 or f*(10*z - z*z) > third[1]*10:
                return
            energy += 3*(q + ignition)
            if energy > drive[2]:
                return
        elif p["kind"] == "power":
            stock += z * third[1]
            energy += 2*(2*q + ignition)
            if (third[2] > last[1] - aux or energy > drive[2]
                    or abs(stock-before) > store[2]):
                return
        elif p["kind"] == "water":
            lift = before + 5 + z + q**2*third[1]
            if q > third[2] or (q and drive[2] < lift):
                return
            if 3*max(before, stock) > last[1] - aux - store[2]:
                return
            energy += -((-lift*q)//5) + 2*ignition
        elif p["kind"] == "cooling":
            energy += (z+4)*q + 2*ignition - drive[3]*q
            if (energy > third[1] or
                    2*max(before, stock) > last[1] - drive[2] - store[2]):
                return
        else:
            raise ValueError(p["kind"])
        if stock < 0 or store[1] < stock:
            return
        amount += q**2 + tariff*energy + 7*ignition
    if stock == p["initial"]:
        return amount


def enumerate_phase(p, base=None):
    rows = [[r.copy() for r in path] for path in p["paths"]]
    order = p["order"]
    if base is not None:
        for scenario, t, col, new in order["edits"]:
            rows[scenario][t][col] = new
    best = None
    by_sum = {}
    for seq in product(range(5), repeat=len(rows[0])):
        if seq[0] <= 2 and all(abs(x-y) <= 2 for x, y in zip(seq[1:], seq)):
            by_sum.setdefault(sum(seq), []).append(seq)
    for idx in product(*(range(len(c)) for c in p["catalog"])):
        gear = [c[i] for c, i in zip(p["catalog"], idx)]
        if base is None:
            fixed = sum(r[0] for r in gear)
        else:
            buy = {j for j in range(4) if base[j] != idx[j]}
            if (len(buy) > order["max_changes"] or order["locked"] in buy
                    or order["recall"] not in buy):
                continue
            fixed = sum(gear[j][0] + order["labor"][j] for j in buy)
        costs = []
        for scenario in rows:
            total = sum(r[0] for r in scenario)
            if p["kind"] == "power":
                total -= gear[2][1] * sum(r[1] for r in scenario)
            minima = {}
            for seq in by_sum.get(total, []):
                value = charge(p, gear, scenario, seq)
                if value is not None:
                    prefix = seq[:p["reveal"]]
                    minima[prefix] = min(value, minima.get(prefix, value))
            costs.append(minima)
        for key in set.intersection(*(set(c) for c in costs)):
            cand = (fixed + sum(c[key]*w for c, w in zip(costs, p["weights"])), list(idx))
            if best is None or cand < best:
                best = cand
    return best


def audit(row):
    p = row["project"]
    if len(p["paths"][0]) > 5:
        raise ValueError("Use the exhaustive auditor only for probe projects")
    a, ids = enumerate_phase(p)
    b, _ = enumerate_phase(p, ids)
    if {"A": a, "B": b, "kit": ids} != row["target"]:
        raise AssertionError(p["id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault", type=Path)
    args = parser.parse_args()
    checked = 0
    for line in args.vault.read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if "-probe-" in record["project"]["id"]:
            audit(record)
            checked += 1
    print(f"Independent exhaustive cross-check passed for {checked} pairs")
