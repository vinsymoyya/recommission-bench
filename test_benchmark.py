import json
import unittest
from copy import deepcopy
from itertools import product
from random import Random
from audit import audit
from district import allocate
from generate import make
from oracle import solve
from plant import FIELDS, grade, parse, replay, scenarios, step


class SuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probes = [make(k, "probe", 0, f"{k}-probe-000") for k in FIELDS]

    def test_exhaustive(self):
        for p, target, ans in self.probes:
            audit({"project": p, "target": target})
            self.assertTrue(grade(p, ans, target)["pass"])

    def test_generation(self):
        self.assertEqual(self.probes[0], make("cooling", "probe", 0, "cooling-probe-000"))

    def test_anticipation(self):
        for p, _, ans in self.probes:
            plan = deepcopy(ans["A"])
            plan["dispatch"][1][0] += 1
            self.assertEqual(replay(p, plan)["reason"], "anticipation")

    def test_recall(self):
        for p, target, ans in self.probes:
            r = grade(p, {"A": ans["A"], "B": ans["A"]}, target)
            self.assertFalse(r["pass"])
            self.assertEqual(r["B"]["reason"], "contract")

    def test_immutable(self):
        for p, target, ans in self.probes:
            orig = deepcopy(p)
            for revised in (True, False):
                paths = list(scenarios(p, revised))
                self.assertTrue(all(r[:p["reveal"]] == paths[0][:p["reveal"]] for r in paths))
            grade(p, ans, target)
            self.assertEqual(p, orig)

    def test_schema(self):
        for raw in ('{"a":1,"a":2}', '{"x":NaN}', '[1.0]', '[1e6]', 'answer', '[' * 2000):
            self.assertIsNone(parse(raw))
        self.assertEqual(parse('```json\n{"A":1}\n```'), {"A": 1})
        for p, target, ans in self.probes:
            for value in (True, False, -1, 3, 1.0, {}, None, "0"):
                wrong = deepcopy(ans)
                wrong["A"]["kit"][1] = value
                self.assertFalse(grade(p, wrong, target)["pass"])
            for bad in (None, {}, 1, True, [], {"kit": [], "dispatch": []}):
                self.assertFalse(grade(p, {"A": bad, "B": ans["B"]}, target)["pass"])
                self.assertFalse(grade(p, {"A": ans["A"], "B": bad}, target)["pass"])

    def test_infeasible_and_costly(self):
        near = [solve(p, cheapest=True) for p, _, _ in self.probes]
        self.assertTrue(any(r and not grade(p, r[1], g)["pass"]
                            for (p, g, _), r in zip(self.probes, near)))
        for p, _, ans in self.probes:
            plan = deepcopy(ans["A"])
            for qs in plan["dispatch"]:
                qs[0] = 3
            self.assertEqual(replay(p, plan)["reason"], "stage/ramp")

    def test_exact_boundaries(self):
        gear = [[1, 2, 3, 0], [1, 3, 2], [1, 11], [1, 11]]
        self.assertEqual(step("cooling", gear, 2, 0, 2, [1, 0, 1, 0, 2]), (3, 33))
        self.assertEqual(step("cooling", gear, 2, 0, 2, [1, 0, 2, 0, 2]), "feeder")
        self.assertEqual(step("cooling", gear, 2, 0, 2, [1, 0, 1, 1, 2]), "stage/ramp")

    def test_crew_search(self):
        rng = Random(987)
        for _ in range(64):
            lists = [sorted((rng.randrange(10), (j,), tuple(rng.randrange(4) for _ in range(4)), [])
                            for j in range(4)) for _ in range(4)]
            cap = [rng.randrange(3, 10) for _ in range(4)]
            valid = [(sum(x[0] for x in group), [list(x[1]) for x in group], [[]]*4)
                     for group in product(*lists)
                     if all(sum(x[2][j] for x in group) <= cap[j] for j in range(4))]
            self.assertEqual(allocate(lists, cap), min(valid, default=None))


if __name__ == "__main__":
    unittest.main()
