"""Regression tests for classification, representation adapters and disclosure."""
import unittest
from unittest.mock import patch
import json
from pathlib import Path
from copy import deepcopy
import tooltask
from execution import source_text, normalize
from district import assess
from audit_tools import grade
from audit_district import compute
from host_report import diagnostic
from suite import read_rows


class ControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = read_rows("data/districts.jsonl")[0]
        cls.gold = next(row["target"] for row in read_rows("evaluation/targets.jsonl")
                        if row["id"] == cls.d["id"])
        cls.plan = json.loads(Path("evaluation/examples/district-probe-000.json").read_text())

    def trial(self, results):
        log, prompts = [], []
        def ask(text):
            prompts.append(text)
            return "program"
        with patch("tooltask.execute", side_effect=results):
            out = tooltask.exercise("public brief",self.d,self.gold,ask,log.append)
        return out, prompts, log

    def test_plain_and_fenced(self):
        self.assertEqual(source_text("Try\n```python\nprint(2)\n```\nEnd"), "print(2)")
        self.assertEqual(source_text("a=3"),"a=3")

    def test_normalizes_without_imputation(self):
        sites = [[[s["kit"],s["dispatch"]] for s in self.plan[p]] for p in "AB"]
        self.assertEqual(normalize(sites,self.d),self.plan)
        sites[1][1][1] = sites[1][1][1][:-1]
        self.assertIsNone(normalize(sites,self.d))

    def test_feedback_and_repair(self):
        wrong = deepcopy(self.plan)
        wrong["A"][0]["dispatch"][0][1] = 99
        out, prompts, log = self.trial([{"runtime":"TypeError"},{"plan":wrong},{"plan":self.plan}])
        self.assertTrue(out["pass"] and out["eligible"])
        self.assertNotIn("optimal",prompts[-1])
        self.assertNotIn("TARGET",prompts[-1])
        self.assertEqual(len(log),3)

    def test_never_score_incomplete(self):
        out, _, _ = self.trial([{"runtime":"length"},{"plan":{"A":[]}},{"plan":None}])
        self.assertFalse(out["eligible"])
        self.assertNotIn("pass",out)

    def test_verified_engineering_failure(self):
        plan = deepcopy(self.plan)
        plan["B"] = plan["A"]
        out, _, _ = self.trial([{"plan":plan}]*3)
        self.assertTrue(out["eligible"])
        self.assertFalse(out["pass"])
        self.assertEqual(out["B"]["reason"],"contract")
        self.assertTrue(assess(self.d,self.plan,self.gold)["pass"])

    def test_separate_runtime_incomplete_constraint_and_cost(self):
        def category(reply,gold=None):
            return grade(reply,self.d,gold or self.gold)[0]
        self.assertEqual(category({"runtime":"timeout"}),"runtime")
        self.assertEqual(category({"plan":{}}),"incomplete")
        self.assertEqual(category({"plan":self.plan}),"exact")
        bad = deepcopy(self.plan)
        bad["B"] = bad["A"]
        self.assertEqual(category({"plan":bad}),"constraint")
        # Unit test for classification with a synthetic lower target.
        better = {**self.gold,"B":self.gold["B"]-1}
        self.assertEqual(category({"plan":self.plan},better),"above_optimum")
        tied = {**self.gold,"kit":[]}
        self.assertEqual(category({"plan":self.plan},tied),"tie")

    def test_crosscheck_district(self):
        self.assertEqual(compute(self.d),self.gold)

    def test_cpu_exit_is_distinct_from_missing_source(self):
        turn = {"executed":True,"status":"runtime","exit":-24}
        self.assertEqual(diagnostic(turn),"cpu_limit")
        self.assertEqual(diagnostic({**turn,"executed":False}),"no_source")


if __name__ == "__main__":
    unittest.main()
