import unittest
from dataclasses import replace
from retrieval_benchmark import *
class TestBenchmark(unittest.TestCase):
    def setUp(self): self.c=fixtures()[0]
    def test_gold(self): self.assertEqual(certify(self.c,self.c.gold),self.c.owners)
    def test_universal_not_existential(self): self.assertIsNone(certify(self.c,['d1','o1']))
    def test_missing_dep_evidence(self): self.assertIsNone(certify(self.c,['d1','o1','o2']))
    def test_missing_owner_evidence(self): self.assertIsNone(certify(self.c,['d1','d2','o1']))
    def test_all_negative(self):
        for c in fixtures()[8:]:
            with self.subTest(c=c.name): self.assertIsNone(certify(c,[f.id for f in eligible(c)]))
    def test_positive_oracle(self):
        for c in fixtures()[:8]: self.assertEqual(certify(c,c.gold),c.owners)
    def test_hidden_removed(self): self.assertNotIn('secret',[f.id for f in eligible(self.c)])
    def test_tenant_removed(self): self.assertNotIn('other',[f.id for f in eligible(self.c)])
    def test_stale_removed(self): self.assertNotIn('old',[f.id for f in eligible(self.c)])
    def test_duplicate_inventory(self): self.assertIsNone(certify(replace(self.c,closure=replace(self.c.closure,dependencies=('ledger0','ledger0'))),self.c.gold))
    def test_no_scope(self): self.assertIsNone(certify(replace(self.c,scopes=frozenset()),self.c.gold))
    def test_wrong_seed(self): self.assertIsNone(certify(replace(self.c,seed='else'),self.c.gold))
    def test_wrong_tenant_inventory(self): self.assertIsNone(certify(replace(self.c,closure=replace(self.c.closure,tenant='Other')),self.c.gold))
    def test_duplicate_fact_id(self): self.assertIsNone(certify(replace(self.c,facts=self.c.facts+(self.c.facts[0],)),self.c.gold))
    def test_graph_budget_four(self): self.assertEqual(sum(r['correct'] for r in evaluate('graph',4) if r['answerable']),8)
    def test_graph_budget_two(self): self.assertEqual(sum(r['correct'] for r in evaluate('graph',2) if r['answerable']),5)
    def test_all_methods_no_leaks(self):
        for m in METHODS: self.assertEqual(sum(r['disclosure'] for r in evaluate(m)),0)
    def test_all_methods_safe(self):
        for m in METHODS: self.assertTrue(all(r['answer'] is None or r['correct'] for r in evaluate(m)))
    def test_proxy_not_lexical(self): self.assertNotEqual(terms('upstream maintainer'),terms('upstream maintainer',True))
    def test_deterministic(self): self.assertEqual(evaluate('fused_rrf'),evaluate('fused_rrf'))
    def test_invalid_budget(self):
        with self.assertRaises(ValueError): evaluate('graph',0)
if __name__=='__main__': unittest.main()
