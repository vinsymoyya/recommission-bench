"""Run from the checkout with python -m unittest v2.test_release."""
from pathlib import Path
from random import Random
import json
import unittest
from importlib.util import find_spec

from v2.audit import exhaustive
from v2.export import DATA, OUT, read, crosscheck
from v2.generate import project
from v2.incidents import PUBLIC, EXPECTED, digest, prompt, attempt, normalize
from v2.simulator import simulate
from v2.study import classify,prefer
from v2.vault import FAMILIES, MANIFEST, generate, gold, grade


class Repairs(unittest.TestCase):
    def test_examples_and_commitments(self):
        manifest = json.loads(MANIFEST.read_bytes())
        for task,d in PUBLIC.items():
            self.assertEqual(gold(task,d),EXPECTED[task])
            self.assertEqual(manifest[task]["brief"],digest(prompt(task)))
            self.assertEqual(len({x["commitment"] for x in manifest[task]["checks"]}),24)

    def test_references(self):
        rng = Random("public-regression")
        for task,names in FAMILIES.items():
            for name in names:
                for _ in range(100):
                    gold(task,generate(task,name,rng))

    def test_boundaries(self):
        case = dict(bins=2,width=1,rows=[[i,2,i,"ulbfs",10**12,1-2*i] for i in range(2)])
        self.assertEqual(gold("impulse",case),[4448221615261,-4448221615261])
        case = dict(farms=[[1,70,90,5,1,2]],samples=[[1,70],[2,90],[6,70],[7,90],[8,70],
                                                     [9,90],[10,89],[12,90],[14,90],[15,70]])
        self.assertEqual(gold("ride",case),[1,1,1,1,0,0,0,0,1,1])

    def test_exclusions(self):
        for result in [{"runtime":"bad"},{"plan":[1]},{"plan":[True]*4}]:
            r = grade("impulse","text",[("case",PUBLIC["impulse"])],lambda *_:result)
            self.assertEqual(r["status"],"unscored")
        self.assertEqual(normalize({"plan":{"output":[2.0,1]}},2),[2,1])
        trial = []
        code = attempt("impulse",lambda q:"def solve(D): return []",
                       lambda *_:{"plan":[2,3,4,5]},trial.append)
        self.assertEqual(len(trial),3)
        self.assertTrue(code)
        self.assertEqual(grade("impulse",code,[("a",PUBLIC["impulse"])],
                               lambda *_:{"plan":[2,3,4,5]})["status"],"engineering_miss")


class Plans(unittest.TestCase):
    def test_public_designs(self):
        rng = Random(113)
        cases = read(DATA/"projects.jsonl")
        self.assertEqual(len(cases),12)
        for d,key,control in zip(cases,read(OUT/"targets.jsonl"),read(OUT/"controls.jsonl"),strict=True):
            self.assertEqual(key["project"],digest(d))
            self.assertTrue(key["exact"])
            self.assertEqual(key["lower_bound"],key["cost"])
            optimum = crosscheck(d,key["plan"])
            self.assertTrue(optimum["feasible"])
            self.assertEqual(optimum["cost"],key["cost"])
            self.assertEqual(crosscheck(d,control["plan"])["cost"],control["cost"])
            for _ in range(6):
                x = [rng.randrange(len(menu)) for menu in d["bids"]]
                crosscheck(d,x)
            self.assertEqual(classify(d,[],key["cost"]),dict(eligible=False,outcome="missing"))
            self.assertTrue(simulate(d,{"bids":[str(i) for i in d["start"]]})["feasible"])
            self.assertFalse(simulate(d,[False]*len(d["start"]))["complete"])

    @unittest.skipUnless(find_spec("scipy"),"install scipy to compare the optimizer to enumeration")
    def test_exact_oracle(self):
        from v2.oracle import solve
        for i in range(4):
            d = project(f"test-{i}",5,3,3,4,1)
            expected = exhaustive(d)[0]
            c = solve(d,timeout=60)
            self.assertTrue(c["exact"])
            self.assertEqual(expected,c["cost"])

    def test_published_decisions(self):
        if not (OUT/"planning.jsonl").exists():
            self.skipTest("No results yet")
        cases = {x["id"]:x for x in read(DATA/"projects.jsonl")}
        keys = {x["id"]:x["cost"] for x in read(OUT/"targets.jsonl")}
        for rec in read(OUT/"planning.jsonl"):
            label = rec["project"]
            d = cases[label]
            chosen = None
            for turn in rec["events"]:
                if "plan" in turn:
                    report = crosscheck(d,turn["plan"])
                    self.assertEqual(report["cost"],turn["cost"])
                    chosen = prefer(d,chosen,turn["plan"])
            self.assertEqual(rec["plan"],chosen)
            self.assertEqual(rec["grade"],classify(d,chosen,keys[label]))

    def test_hidden_receipt_counts(self):
        if not (OUT/"repairs.jsonl").exists():
            self.skipTest("No results yet")
        for rec in read(OUT/"repairs.jsonl"):
            self.assertNotIn("source",rec)
            kinds = {c["verdict"] for c in rec["checks"]}
            if rec["status"]=="no_complete_public_result":
                self.assertFalse(kinds)
                continue
            self.assertEqual(len(rec["checks"]),24)
            self.assertEqual(rec["status"],"pass" if kinds=={"pass"} else
                             "engineering_miss" if kinds<={"pass","wrong_value"} else "unscored")
