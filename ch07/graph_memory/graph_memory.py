"""Offline temporal graph reference model; not a production security boundary."""
from dataclasses import dataclass
from collections import defaultdict
from math import isfinite

SHAPES = {"depends_on": ("service", "service"),
          "owned_by": ("service", "team"), "permits": ("team", "capability")}

@dataclass(frozen=True)
class Node:
    id: str
    tenant: str
    scope: str
    kind: str

@dataclass(frozen=True)
class Edge:
    id: str
    tenant: str
    scope: str
    src: str
    relation: str
    dst: str
    start: int
    end: int | None
    recorded: int
    retired: int | None
    source: str
    approved: bool = True

@dataclass(frozen=True)
class Query:
    tenant: str
    scopes: frozenset[str]
    trusted: frozenset[str]
    valid: int
    known: int

class Graph:
    def __init__(self, nodes, edges):
        self.nodes = {(n.tenant,n.id):n for n in nodes}
        self.edges = tuple(edges)
        if len(self.nodes)!=len(nodes) or len({(e.tenant,e.id) for e in edges})!=len(edges):
            raise ValueError("duplicate identifier")
        for e in edges:
            a,b=(self.nodes.get((e.tenant,x)) for x in (e.src,e.dst))
            if not a or not b or SHAPES.get(e.relation)!=(a.kind,b.kind):
                raise ValueError("invalid relation or endpoint")
            if not e.source or (e.end is not None and e.end<=e.start) or (e.retired is not None and e.retired<=e.recorded):
                raise ValueError("invalid provenance or interval")
    def visible_node(self,q,n):
        node=self.nodes.get((q.tenant,n))
        return node is not None and node.scope in q.scopes
    def snapshot(self,q):
        visible=[e for e in self.edges if e.tenant==q.tenant and e.scope in q.scopes
                 and self.visible_node(q,e.src) and self.visible_node(q,e.dst)
                 and e.approved and e.source in q.trusted and e.start<=q.valid
                 and (e.end is None or q.valid<e.end) and e.recorded<=q.known
                 and (e.retired is None or q.known<e.retired)]
        groups=defaultdict(set)
        for e in visible:
            if e.relation=="owned_by": groups[e.src,e.relation].add(e.dst)
        conflicts=frozenset(k for k,v in groups.items() if len(v)>1)
        return tuple(e for e in visible if (e.src,e.relation) not in conflicts),conflicts
    def paths(self,q,seed,relations,max_paths=100):
        if not relations or len(relations)>4 or any(r not in SHAPES for r in relations) or max_paths<1:
            raise ValueError("invalid traversal shape or budget")
        if not self.visible_node(q,seed): return "ABSTAIN",()
        edges,conflicts=self.snapshot(q)
        adjacency=defaultdict(list)
        for e in edges: adjacency[e.src,e.relation].append(e)
        paths=[(seed,())]
        for relation in relations:
            new=[]
            for node,path in paths:
                if (node,relation) in conflicts: return "CONFLICT",()
                for edge in adjacency[node,relation]:
                    new.append((edge.dst,path+(edge,)))
                    if len(new)>max_paths: return "BUDGET",()
            paths=new
        return ("ANSWER",tuple(paths)) if paths else ("ABSTAIN",())

def rrf(rankings,k=60,weights=None):
    if k<=0 or not isfinite(k): raise ValueError("invalid k")
    weights=[1.0]*len(rankings) if weights is None else weights
    if len(weights)!=len(rankings) or any(v<0 or not isfinite(v) for v in weights):
        raise ValueError("invalid weights")
    scores=defaultdict(float)
    for ranking,weight in zip(rankings,weights):
        for rank,item in enumerate(dict.fromkeys(ranking),1):
            if weight: scores[item]+=weight/(k+rank)
    return sorted(scores,key=lambda x:(-scores[x],x))

def fixture():
    t="Kestrel"; s="team:payments"
    nodes=[Node(n,t,s,k) for n,k in [("importer","service"),("ledger","service"),("ops","team"),("core","team"),("post","capability")]]
    nodes += [Node("private",t,"private:other","team"),Node("ledger","Other",s,"service"),Node("evil","Other",s,"team")]
    edges=[Edge("d",t,s,"importer","depends_on","ledger",0,None,0,None,"ADR-1"),
           Edge("o1",t,s,"ledger","owned_by","ops",0,None,0,20,"ADR-1"),
           Edge("o2",t,s,"ledger","owned_by","ops",0,10,20,None,"ADR-2"),
           Edge("o3",t,s,"ledger","owned_by","core",10,None,20,None,"ADR-2"),
           Edge("p",t,s,"core","permits","post",0,None,0,None,"POL-1"),
           Edge("hidden",t,s,"ledger","owned_by","private",0,None,0,None,"ADR-1"),
           Edge("other","Other",s,"ledger","owned_by","evil",0,None,0,None,"ADR-1")]
    return nodes,edges

def query(valid=12,known=21):
    return Query("Kestrel",frozenset({"team:payments"}),frozenset({"ADR-1","ADR-2","POL-1"}),valid,known)

if __name__=="__main__":
    g=Graph(*fixture())
    for v,k in [(12,19),(12,21),(9,21)]:
        s,p=g.paths(query(v,k),"importer",("depends_on","owned_by"))
        print(v,k,s,[(n,[e.id for e in path]) for n,path in p])
    s,p=g.paths(query(),"importer",("depends_on","owned_by","permits"))
    print("capability evidence",s,[(n,[e.id for e in path]) for n,path in p])
    print("fusion",rrf([["d","o3","p"],["o3","p","d"],["o3","d"]]))
