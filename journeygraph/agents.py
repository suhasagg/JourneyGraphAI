"""Deterministic specialist agents; optional LLM synthesis, never arbitrary Cypher."""
from typing import TypedDict
from .retrieval import Retriever

class State(TypedDict,total=False):
    question:str; entity_id:str|None; depth:int; context:dict; dependency:list; impact:list; compliance:list; optimization:list; findings:list; answer:str; mode:str; attempts:int; valid:bool

def finding(message,refs): return {'message':message,'evidence_ids':list(dict.fromkeys(refs))}

def specialists(r:Retriever):
    def dependency(s):
        return {'dependency':[finding(f"{e['source']} {e['relation']} {e['target']}",[e['id']]) for e in s['context']['evidence'] if e['relation']!='NEXT'][:25]}
    def impact(s):
        out=[]; available={e['id'] for e in s['context']['evidence']}
        for seed in s['context']['seeds']:
            for j in r.impact(seed,s['depth'])['affected_journeys']:
                refs=[f"E:{e['source']}:{e['relation']}:{e['target']}" for e in j['path']]
                if refs and set(refs)<=available: out.append(finding(f"Failure of {seed} may affect {j['name']} ({j['id']}).",refs))
        return {'impact':out[:25]}
    def compliance(s):
        out=[]; c=s['context']; ids={n['id']:n for n in c['nodes']}
        for e in c['evidence']:
            if e['relation']=='USES' and ids[e['target']]['kind']=='channel' and ids[e['source']]['kind']=='journey':
                links=[x for x in r.edges if x.source==e['source'] and x.relation=='REQUIRES' and r.nodes[x.target].kind=='consent']
                if not links: out.append(finding(f"Review consent configuration for {e['source']}: no explicit consent dependency in the imported snapshot. This is not a legal compliance determination.",[e['id']]))
        return {'compliance':out[:25]}
    def optimization(s):
        groups={}
        for e in s['context']['evidence']:
            if e['relation']=='TARGETS': groups.setdefault(e['target'],[]).append(e)
        out=[]
        for target,edges in groups.items():
            if len(edges)>1: out.append(finding(f"Audience {target} is shared by {', '.join(x['source'] for x in edges)}; review contact frequency and prioritization.",[x['id'] for x in edges]))
        return {'optimization':out[:25]}
    return [dependency,impact,compliance,optimization]

def make_workflow(r:Retriever,llm=None,use_langgraph=True):
    def supervisor(s):
        attempts=s.get('attempts',0)+1
        return {'context':r.retrieve(s['question'],s.get('entity_id'),min(5,s['depth']+attempts-1)),'attempts':attempts}
    agents=specialists(r)
    def synthesize(s):
        findings=sum((s.get(k,[]) for k in ['impact','compliance','optimization','dependency']),[])
        if not findings: return {'findings':[],'answer':'Insufficient connected graph evidence. Import relevant dependencies or select an entity.','mode':'extractive'}
        answer='\n'.join(f"- {f['message']} [{', '.join(f['evidence_ids'])}]" for f in findings)
        # LLM may select and order evidence-backed findings only, not invent claims.
        mode='extractive'
        if llm:
            try:
                order=llm(s['question'],findings)
                if isinstance(order,list) and order and all(type(i) is int and 0<=i<len(findings) for i in order):
                    selected=list(dict.fromkeys(order)); findings=[findings[i] for i in selected]; answer='\n'.join(f"- {f['message']} [{', '.join(f['evidence_ids'])}]" for f in findings); mode='llm_ranked'
            except Exception: pass
        return {'findings':findings,'answer':answer,'mode':mode}
    def validator(s):
        ids={e['id'] for e in s['context']['evidence']}
        return {'valid':all(f['evidence_ids'] and set(f['evidence_ids'])<=ids for f in s['findings']) and bool(s['findings'])}
    def route(s): return 'retry' if not s['valid'] and s['attempts']<2 else ('done' if s['valid'] else 'abstain')
    def abstain(s): return {'answer':'Insufficient validated graph evidence. No recommendation generated.','findings':[],'mode':'abstain'}
    if use_langgraph:
        from langgraph.graph import StateGraph,START,END
        g=StateGraph(State); g.add_node('supervisor',supervisor)
        names=['dependency','impact','compliance','optimization']
        for name,agent in zip(names,agents): g.add_node(name,agent); g.add_edge('supervisor',name)
        g.add_node('synthesize',synthesize); g.add_edge(names,'synthesize')
        g.add_node('validate',validator); g.add_node('abstain',abstain)
        g.add_edge(START,'supervisor'); g.add_edge('synthesize','validate'); g.add_conditional_edges('validate',route,{'retry':'supervisor','done':END,'abstain':'abstain'}); g.add_edge('abstain',END)
        return g.compile().invoke
    def local(state):
        s=dict(state)
        for _ in range(2):
            s.update(supervisor(s))
            for agent in agents: s.update(agent(s))
            s.update(synthesize(s)); s.update(validator(s))
            if route(s)=='done': return s
        s.update(abstain(s)); return s
    return local
