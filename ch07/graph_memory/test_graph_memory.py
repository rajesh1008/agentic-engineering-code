import unittest
from dataclasses import replace
from graph_memory import Graph,query,fixture,rrf
class GraphTests(unittest.TestCase):
    def setUp(self):
        self.nodes,self.edges=fixture()
        self.g=Graph(self.nodes,self.edges)
    def owners(self,q=None,g=None):
        return (g or self.g).paths(q or query(),"importer",("depends_on","owned_by"))
    def test_before_correction(self): self.assertEqual(self.owners(query(12,19))[1][0][0],"ops")
    def test_after_correction(self): self.assertEqual(self.owners()[1][0][0],"core")
    def test_valid_history(self): self.assertEqual(self.owners(query(9,21))[1][0][0],"ops")
    def test_boundary(self): self.assertEqual(self.owners(query(10,20))[1][0][0],"core")
    def test_chain(self):
        s,p=self.g.paths(query(),"importer",("depends_on","owned_by","permits"))
        self.assertEqual((s,p[0][0],[e.id for e in p[0][1]]),("ANSWER","post",["d","o3","p"]))
    def test_hidden_endpoint(self): self.assertNotIn("hidden",[e.id for e in self.g.snapshot(query())[0]])
    def test_other_tenant(self): self.assertNotIn("other",[e.id for e in self.g.snapshot(query())[0]])
    def test_hidden_seed(self): self.assertEqual(self.g.paths(query(),"private",("permits",)),("ABSTAIN",()))
    def test_scope(self): self.assertEqual(self.owners(replace(query(),scopes=frozenset()))[0],"ABSTAIN")
    def test_untrusted(self): self.assertEqual(self.owners(replace(query(),trusted=frozenset({"ADR-1"})))[0],"ABSTAIN")
    def test_conflict(self):
        g=Graph(self.nodes,self.edges+[replace(self.edges[3],id="conflict",dst="ops")])
        self.assertEqual(self.owners(g=g),("CONFLICT",()))
    def test_duplicate_same_value(self):
        g=Graph(self.nodes,self.edges+[replace(self.edges[3],id="duplicate")])
        self.assertEqual(self.owners(g=g)[0],"ANSWER")
    def test_unapproved(self):
        g=Graph(self.nodes,self.edges+[replace(self.edges[3],id="claim",dst="ops",approved=False)])
        self.assertEqual(self.owners(g=g)[0],"ANSWER")
    def test_invalid_type(self):
        with self.assertRaises(ValueError): Graph(self.nodes,[replace(self.edges[0],dst="ops")])
    def test_invalid_interval(self):
        with self.assertRaises(ValueError): Graph(self.nodes,[replace(self.edges[0],end=0)])
    def test_invalid_transaction_interval(self):
        with self.assertRaises(ValueError): Graph(self.nodes,[replace(self.edges[0],retired=0)])
    def test_budget(self):
        g=Graph(self.nodes,self.edges+[replace(self.edges[0],id="d2")])
        self.assertEqual(g.paths(query(),"importer",("depends_on",),max_paths=1),("BUDGET",()))
    def test_unknown_predicate(self):
        with self.assertRaises(ValueError): self.g.paths(query(),"importer",("unknown",))
    def test_duplicate_edge(self):
        with self.assertRaises(ValueError): Graph(self.nodes,self.edges+[self.edges[0]])
    def test_rrf(self): self.assertEqual(rrf([["d","o3","p"],["o3","p","d"],["o3","d"]])[0],"o3")
    def test_duplicate_rank(self): self.assertEqual(rrf([["a","a","b"],["b"]]),rrf([["a","b"],["b"]]))
    def test_bad_weight(self):
        with self.assertRaises(ValueError): rrf([["a"]],weights=[float("nan")])
    def test_empty(self): self.assertEqual(rrf([[]]),[])
if __name__=="__main__": unittest.main()
