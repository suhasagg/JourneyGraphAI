"""Explicit mapping from exported metadata; no undocumented Adobe endpoint calls."""
from .models import Dataset,Entity,Edge

def normalize_export(payload:dict)->Dataset:
    # Input contract is a normalized manifest, not a claim about Adobe's raw export schema.
    nodes=[Entity(id=r['id'],kind=r['type'],name=r['name'],description=r.get('description',''),source=r['source']) for r in payload['objects']]
    edges=[Edge(source=r['from'],target=r['to'],relation=r['relationship'],provenance=r['source']) for r in payload['dependencies']]
    return Dataset(entities=nodes,edges=edges)
