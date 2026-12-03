import sqlite3
from contextlib import closing
from pathlib import Path
from .models import Dataset

class SQLiteStore:
    def __init__(self,path):
        self.path=path
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as c, c:
            c.execute('PRAGMA journal_mode=WAL')
            c.execute('CREATE TABLE IF NOT EXISTS graphs (tenant TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    def connect(self): return sqlite3.connect(self.path,timeout=10)
    def replace(self,tenant,data):
        with closing(self.connect()) as c, c:
            c.execute('INSERT INTO graphs VALUES (?,?) ON CONFLICT(tenant) DO UPDATE SET payload=excluded.payload',(tenant,data.model_dump_json()))
    def load(self,tenant):
        with closing(self.connect()) as c, c:
            row=c.execute('SELECT payload FROM graphs WHERE tenant=?',(tenant,)).fetchone()
        return Dataset.model_validate_json(row[0]) if row else Dataset(entities=[],edges=[])
    def close(self): pass

class Neo4jStore:
    def __init__(self,uri,user,password,database):
        from neo4j import GraphDatabase
        self.driver=GraphDatabase.driver(uri,auth=(user,password),connection_timeout=5,max_transaction_retry_time=10)
        self.database=database
        self.driver.verify_connectivity()
        with self.driver.session(database=database) as s:
            s.run('CREATE CONSTRAINT jg_tenant IF NOT EXISTS FOR (n:JGGraph) REQUIRE n.tenant IS UNIQUE').consume()
            s.run('CREATE CONSTRAINT jg_entity IF NOT EXISTS FOR (n:JGEntity) REQUIRE (n.tenant,n.id) IS UNIQUE').consume()
    def replace(self,tenant,data):
        def txfn(tx):
            # Serialize replacement per tenant via a write lock on the root.
            tx.run('MERGE (g:JGGraph {tenant:$t}) SET g.version=coalesce(g.version,0)+1',t=tenant).consume()
            tx.run('MATCH (n:JGEntity {tenant:$t}) DETACH DELETE n',t=tenant).consume()
            tx.run('UNWIND $nodes AS row CREATE (n:JGEntity) SET n=row,n.tenant=$t',t=tenant,nodes=[n.model_dump() for n in data.entities]).consume()
            tx.run('''UNWIND $edges AS row MATCH (a:JGEntity {tenant:$t,id:row.source}), (b:JGEntity {tenant:$t,id:row.target}) CREATE (a)-[:JG_LINK {relation:row.relation,provenance:row.provenance}]->(b)''',t=tenant,edges=[e.model_dump() for e in data.edges]).consume()
        with self.driver.session(database=self.database) as s: s.execute_write(txfn)
    def load(self,tenant):
        def txfn(tx):
            # One statement keeps the node and edge snapshot consistent.
            row=tx.run('''MATCH (n:JGEntity {tenant:$t}) OPTIONAL MATCH (n)-[r:JG_LINK]->(m:JGEntity {tenant:$t}) RETURN collect(DISTINCT n{.id,.kind,.name,.description,.source}) AS nodes,collect(CASE WHEN r IS NULL THEN null ELSE {source:n.id,target:m.id,relation:r.relation,provenance:r.provenance} END) AS edges''',t=tenant).single()
            return Dataset(entities=row['nodes'],edges=row['edges'])
        with self.driver.session(database=self.database) as s: return s.execute_read(txfn)
    def close(self): self.driver.close()
