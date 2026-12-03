from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

Kind = Literal['journey','audience','event','action','channel','service','consent','dataset','platform']
Relation = Literal['DEPENDS_ON','TARGETS','TRIGGERED_BY','USES','REQUIRES','RUNS_ON','NEXT']
class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')
class Entity(Strict):
    id: str = Field(pattern=r'^[a-zA-Z0-9_.:-]{1,100}$')
    kind: Kind
    name: str = Field(min_length=1,max_length=200)
    description: str = Field(default='',max_length=2000)
    source: str = Field(min_length=1,max_length=300)
class Edge(Strict):
    source: str = Field(min_length=1,max_length=100)
    target: str = Field(min_length=1,max_length=100)
    relation: Relation
    provenance: str = Field(min_length=1,max_length=300)
class Dataset(Strict):
    entities: list[Entity] = Field(max_length=5000)
    edges: list[Edge] = Field(max_length=20000)
    @model_validator(mode='after')
    def validate_graph(self):
        ids={n.id for n in self.entities}
        if len(ids)!=len(self.entities): raise ValueError('Duplicate entity IDs')
        keys={(e.source,e.target,e.relation) for e in self.edges}
        if len(keys)!=len(self.edges): raise ValueError('Duplicate edges')
        if any(e.source not in ids or e.target not in ids for e in self.edges): raise ValueError('Dangling edge')
        return self
class Ask(Strict):
    question: str = Field(min_length=3,max_length=1000)
    entity_id: str | None = Field(default=None,max_length=100)
    depth: int = Field(default=3,ge=1,le=5)
class Impact(Strict):
    entity_id: str = Field(min_length=1,max_length=100)
    depth: int = Field(default=5,ge=1,le=5)
