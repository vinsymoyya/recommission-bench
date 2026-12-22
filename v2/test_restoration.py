import unittest
import json
from pathlib import Path
from itertools import product
from random import Random

from v2.dispatch_vault import verified,sample
from v2.restoration import DEMO


def brute(d):
    actions=list(product(range(4),range(-1,3)))
    prices=[]
    for initial in d["stock"]:
        best=float("inf")
        for root,a,b in product(actions,repeat=3):
            total=[]
            for child,leaf in enumerate([a,b],1):
                last_gen=prev=0
                balance=initial
                bill=0
                valid=True
                for i,(g,p) in [(0,root),(child,leaf)]:
                    net,rate,children=d["nodes"][i]
                    balance-=p
                    if not (0<=balance<=d["capacity"] and abs(g-last_gen)<=1 and
                            (i==0 or last_gen==0 or g>0) and
                            2*max(p,0)**2+prev**2<=d["thermal"]):
                        valid=False
                        break
                    bill+=3*g*g+4*(g>0)+9*(g>0 and not last_gen)
                    bill+=2*abs(p)+rate*max(0,net-g-p)
                    prev=max(p,0)
                    last_gen=g
                if not valid:
                    break
                total.append(bill+6*(last_gen>0)+19*max(0,d["reserve"]-balance))
            if len(total)==2:
                best=min(best,6*max(total)+3*min(total))
        prices.append(best)
    return prices


class Dispatch(unittest.TestCase):
    def test_release(self):
        path=Path("v2/evidence/dispatch.jsonl")
        if not path.exists():
            self.skipTest("Draft release")
        rows=[json.loads(x) for x in path.read_bytes().splitlines()]
        self.assertEqual(len({r["model"] for r in rows}),len(rows))
        for trial in rows:
            self.assertNotIn("source",trial)
            self.assertEqual(len(trial["events"]),len(trial["usage"]))
            if trial["status"]=="no_complete_public_result":
                self.assertFalse(trial["checks"])
                continue
            self.assertEqual(len(trial["checks"]),8)
            verdicts={x["verdict"] for x in trial["checks"]}
            self.assertEqual(trial["status"],"pass" if verdicts=={"pass"} else
                             "engineering_miss" if verdicts<={"pass","wrong_value"} else "unscored")

    def test_demo(self):
        self.assertEqual(verified(DEMO),[1954,1625,1489])

    def test_enumeration(self):
        rng=Random("exam")
        for _ in range(12):
            d=sample(rng,2,[0])
            self.assertEqual(brute(d),verified(d))

    def test_ties(self):
        d=dict(stock=[0,1],capacity=4,reserve=0,thermal=9,
               nodes=[[0,9,[1,2]],[0,10,[]],[0,10,[]]])
        self.assertEqual(verified(d),[0,0])
