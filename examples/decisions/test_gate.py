"""Small, offline controls for losing or misbinding a test result."""
import unittest
from evidence_gate import Proposal,Receipt,assess,evaluate
x=Proposal("A","left")
y=Proposal("B","right")
req=frozenset({"case","regression"})
ok=(("case",True),("regression",True))
def checked(p):return Receipt(p.identity,"v",ok)
def gate(items,probe,tests):
    return assess(items,probe,tests,suite="v",required=req)
class GateTest(unittest.TestCase):
    def test_read_only_order(self):
        self.assertEqual(gate((y,x),lambda p:True,checked)['verified'],["B","A"])
    def test_failed(self):
        def fail(p):return Receipt(p.identity,"v",(("case",True),("regression",False)))
        self.assertEqual(gate((x,y),lambda p:True,fail)['verified'],[])
    def test_same_text_one_result(self):
        calls=[]
        def once(p):
            calls.append(p.name)
            return checked(p)
        self.assertEqual(gate((x,Proposal("B","left")),lambda p:True,once)['verified'],["A","B"])
        self.assertEqual(calls,["A"])
    def test_missing_not_passing(self):
        for r in (None,checked(y),Receipt(x.identity,"old",ok),Receipt(x.identity,"v",ok[:1]),
                  Receipt(x.identity,"v",ok+ok),Receipt(x.identity,"v",(("case",True),("regression","true")))):
            self.assertEqual(evaluate(req,"v",x,r),"missing")
    def test_only_failed_side(self):
        self.assertEqual(gate((x,y),lambda p:p is x,checked)['verified'],["A"])
        self.assertEqual(gate((x,y),lambda p:True,lambda p:checked(x))['verified'],["A"])
    def test_absent_does_not_replace_candidate(self):
        self.assertEqual(gate((x,y),lambda p:None if p is x else True,checked)['verified'],["B"])
        self.assertEqual(gate((x,y),lambda p:True,lambda p:checked(y) if p is y else None)['verified'],["B"])
    def test_pair_ids(self):
        with self.assertRaises(ValueError):gate((x,x),lambda p:True,checked)
    def test_no_weak_default(self):
        self.assertEqual(evaluate(frozenset(),"v",x,checked(x)),"missing")
    def test_recovery(self):
        self.assertEqual(gate((x,),lambda p:True,lambda p:None)['status']['A'],"missing")
        self.assertEqual(gate((x,),lambda p:True,checked)['status']['A'],"passed")
    def test_no_retest_failure(self):
        def never(_):raise AssertionError("must not run downstream work")
        self.assertEqual(gate((x,),lambda p:False,never)['status']['A'],"sample_failed")
if __name__=="__main__":unittest.main()

