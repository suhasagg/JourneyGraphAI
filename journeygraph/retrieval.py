import re, math
from collections import defaultdict, deque, Counter
from .models import Dataset
STOP=set('a an the is are of to in and or what which how does would if for on me affected impact journey journeys show tell happen happens'.split())
def tokens(s): return [t for t in re.findall(r'[a-z0-9]+',s.lower()) if t not in STOP]
def cosine(a,b):
    norm=math.sqrt(sum(x*x for x in a)*sum(x*x for x in b))
    return sum(x*y for x,y in zip(a,b))/norm if norm else 0
class Retriever:
    def __init__(self,data:Dataset,embed=None):
        self.nodes={n.id:n for n in data.entities}; self.edges=data.edges; self.embed=embed
        self.adj=defaultdict(list); self.reverse=defaultdict(list)
        for e in self.edges:
            self.adj[e.source].append((e.target,e)); self.adj[e.target].append((e.source,e))
            if e.relation in {'DEPENDS_ON','USES','REQUIRES','RUNS_ON','TRIGGERED_BY'}: self.reverse[e.target].append((e.source,e))
    def seeds(self,question,entity_id=None,k=4):
        if entity_id:
            if entity_id not in self.nodes: raise KeyError(entity_id)
            return [entity_id]
        q=Counter(tokens(question)); nodes=list(self.nodes.values())
        docs=[f'{n.id} {n.name} {n.kind} {n.description}' for n in nodes]
        vectors=self.embed([question]+docs) if self.embed and docs else None
        scores=[]
        for i,(n,doc) in enumerate(zip(nodes,docs)):
            d=Counter(tokens(doc)); lexical=sum(min(v,d[t]) for t,v in q.items())/max(1,sum(q.values()))
            semantic=max(0,cosine(vectors[0],vectors[i+1])) if vectors else 0
            score=.65*lexical+.35*semantic if vectors else lexical
            if lexical>0 or semantic>=.45: scores.append((score,n.id))
        return [nid for _,nid in sorted(scores,key=lambda x:(-x[0],x[1]))[:k]]
    def walk(self,seeds,depth,reverse=False,limit=120):
        adj=self.reverse if reverse else self.adj
        queue=deque((s,0,[]) for s in seeds); seen=set(seeds); paths={s:[] for s in seeds}; truncated=False
        while queue:
            current,d,path=queue.popleft()
            if d>=depth: continue
            for nxt,e in sorted(adj[current],key=lambda pair:(pair[0],pair[1].relation)):
                if nxt in seen: continue
                if len(seen)>=limit: truncated=True; continue
                seen.add(nxt); paths[nxt]=path+[e]; queue.append((nxt,d+1,paths[nxt]))
        return paths,truncated
    def retrieve(self,question,entity_id,depth):
        seeds=self.seeds(question,entity_id); paths,truncated=self.walk(seeds,depth)
        evidence={}; path_ids={}
        for nid,path in paths.items():
            refs=[]
            for e in path:
                key=f'E:{e.source}:{e.relation}:{e.target}'
                evidence[key]={'id':key,**e.model_dump()}; refs.append(key)
            path_ids[nid]=refs
        # Include cross-links between discovered nodes, not just the BFS tree.
        for e in self.edges:
            if e.source in paths and e.target in paths:
                key=f'E:{e.source}:{e.relation}:{e.target}'
                if key not in evidence and len(evidence)>=500: truncated=True; continue
                evidence[key]={'id':key,**e.model_dump()}
        return {'seeds':seeds,'nodes':[self.nodes[n].model_dump() for n in paths], 'evidence':list(evidence.values()),'paths':path_ids,'truncated':truncated}
    def impact(self,entity_id,depth):
        if entity_id not in self.nodes: raise KeyError(entity_id)
        paths,truncated=self.walk([entity_id],depth,reverse=True)
        return {'failed_entity':entity_id,'affected_journeys':[{'id':n,'name':self.nodes[n].name,'path':[e.model_dump() for e in p]} for n,p in paths.items() if n!=entity_id and self.nodes[n].kind=='journey'],'reachable_dependents':len(paths)-1,'truncated':truncated,'depth':depth,'interpretation':'Structural exposure only; not a prediction of actual failure or conversion loss.'}
