import os,secrets,json,logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI,Header,HTTPException,Depends,Request
from fastapi.responses import HTMLResponse,JSONResponse
from .models import Dataset,Ask,Impact
from .store import SQLiteStore,Neo4jStore
from .retrieval import Retriever
from .agents import make_workflow
from .llm import providers

log=logging.getLogger('journeygraph')
def create_app(store=None,keys=None,use_langgraph=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.store=store or (Neo4jStore(os.environ['NEO4J_URI'],os.getenv('NEO4J_USER','neo4j'),os.environ['NEO4J_PASSWORD'],os.getenv('NEO4J_DATABASE','neo4j')) if os.getenv('NEO4J_URI') else SQLiteStore(os.getenv('SQLITE_PATH','data/graph.db')))
        raw=keys if keys is not None else json.loads(os.getenv('JOURNEYGRAPH_KEYS','{}'))
        if not raw or any(not isinstance(k,str) or len(k)<16 or not isinstance(v,dict) or not v.get('tenant') or v.get('role') not in {'reader','admin'} for k,v in raw.items()): raise RuntimeError('Configure JOURNEYGRAPH_KEYS with strong keys and tenant/role mappings')
        app.state.keys=raw; app.state.embed,app.state.llm=providers()
        app.state.langgraph=use_langgraph if use_langgraph is not None else os.getenv('USE_LANGGRAPH','true')=='true'
        try: yield
        finally: app.state.store.close()
    app=FastAPI(title='JourneyGraph AI',version='1.0.0',lifespan=lifespan)
    @app.middleware('http')
    async def body_limit(request:Request,call_next):
        # Enforce actual bytes for chunked and non-chunked payloads.
        if request.method in {'POST','PUT','PATCH'}:
            length=0; chunks=[]
            async for chunk in request.stream():
                length+=len(chunk)
                if length>8*1024*1024: return JSONResponse({'detail':'Payload too large'},413)
                chunks.append(chunk)
            request._body=b''.join(chunks)
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'; response.headers['X-Content-Type-Options']='nosniff'; response.headers['Referrer-Policy']='no-referrer'
        return response
    def principal(request:Request,x_api_key:str=Header(default='')):
        for key,identity in request.app.state.keys.items():
            if secrets.compare_digest(key.encode(),x_api_key.encode()): return identity
        raise HTTPException(401,'Invalid API key')
    def admin(p=Depends(principal)):
        if p['role']!='admin': raise HTTPException(403,'Admin required')
        return p
    def retriever(request,p):
        return Retriever(request.app.state.store.load(p['tenant']),request.app.state.embed)
    @app.get('/',response_class=HTMLResponse)
    def dashboard(): return Path(__file__).with_name('dashboard.html').read_text()
    @app.get('/health')
    def health(): return {'status':'ok'}
    @app.put('/v1/graph')
    def ingest(data:Dataset,request:Request,p=Depends(admin)):
        request.app.state.store.replace(p['tenant'],data); log.info('graph replacement tenant=%s nodes=%d edges=%d',p['tenant'],len(data.entities),len(data.edges)); return {'entities':len(data.entities),'edges':len(data.edges)}
    @app.get('/v1/graph')
    def graph(request:Request,p=Depends(principal)): return request.app.state.store.load(p['tenant'])
    @app.post('/v1/ask')
    def ask(query:Ask,request:Request,p=Depends(principal)):
        r=retriever(request,p)
        if query.entity_id and query.entity_id not in r.nodes: raise HTTPException(404,'Entity not found')
        try:
            workflow=make_workflow(r,request.app.state.llm,request.app.state.langgraph)
            return workflow({**query.model_dump(),'attempts':0})
        except Exception:
            log.exception('analysis failed'); raise HTTPException(503,'Analysis unavailable')
    @app.post('/v1/impact')
    def impact(query:Impact,request:Request,p=Depends(principal)):
        r=retriever(request,p)
        try: return r.impact(query.entity_id,query.depth)
        except KeyError: raise HTTPException(404,'Entity not found')
    return app
app=create_app()
