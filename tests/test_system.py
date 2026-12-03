import json, importlib.util
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from journeygraph.models import Dataset
from journeygraph.retrieval import Retriever
from journeygraph.agents import make_workflow
from journeygraph.store import SQLiteStore
from journeygraph.api import create_app
from journeygraph.adobe import normalize_export
ROOT=Path(__file__).resolve().parents[1]
@pytest.fixture
def data(): return Dataset.model_validate_json((ROOT/'examples/demo.json').read_text())
def test_impact(data):
    result=Retriever(data).impact('email-service',5)
    assert {x['id'] for x in result['affected_journeys']}=={'onboarding','cart-recovery'}
    assert all(x['path'] for x in result['affected_journeys'])
def test_no_audience_impact(data): assert not Retriever(data).impact('vip',5)['affected_journeys']
def test_graph_retrieval(data):
    c=Retriever(data).retrieve('email delivery service failure','email-service',3)
    assert c['seeds']==['email-service']; assert 'onboarding' in c['paths']; assert len(c['paths']['onboarding'])==2
@pytest.mark.parametrize('native',[False,pytest.param(True,marks=pytest.mark.skipif(importlib.util.find_spec('langgraph') is None,reason='LangGraph not installed'))])
def test_workflow(data,native):
    w=make_workflow(Retriever(data),use_langgraph=native); s=w({'question':'email failure','entity_id':'email-service','depth':3}); assert s['valid']; assert s['impact']; assert s['attempts']==1
    assert all(set(f['evidence_ids'])<={e['id'] for e in s['context']['evidence']} for f in s['findings'])
def test_abstain(data):
    s=make_workflow(Retriever(data),use_langgraph=False)({'question':'zzzzunknown','depth':2}); assert s['mode']=='abstain'; assert s['attempts']==2
@pytest.mark.parametrize('ranker',[lambda q,f:[999],lambda q,f:['fake'],lambda q,f:[]])
def test_invalid_model_output(data,ranker):
    s=make_workflow(Retriever(data),llm=ranker,use_langgraph=False)({'question':'email','entity_id':'email-service','depth':3}); assert s['mode']=='extractive'
def test_normalization(data): assert normalize_export(json.loads((ROOT/'examples/adobe_manifest.json').read_text()))==data
def test_dangling(data):
    d=data.model_dump(); d['edges'][0]['target']='missing';
    with pytest.raises(ValueError): Dataset.model_validate(d)
def test_api(data,tmp_path):
    a='admin-key-123456789'; b='reader-key-123456789'; c='other-key-123456789'; keys={a:{'tenant':'one','role':'admin'},b:{'tenant':'one','role':'reader'},c:{'tenant':'two','role':'admin'}}
    with TestClient(create_app(SQLiteStore(str(tmp_path/'test.db')),keys,False)) as client:
        h=lambda k:{'X-API-Key':k}
        assert client.get('/v1/graph').status_code==401
        assert client.put('/v1/graph',headers=h(b),json=data.model_dump()).status_code==403
        assert client.put('/v1/graph',headers=h(a),json=data.model_dump()).status_code==200
        assert client.get('/v1/graph',headers=h(c)).json()['entities']==[]
        assert len(client.get('/v1/graph',headers=h(b)).json()['entities'])==15
        response=client.post('/v1/ask',headers=h(b),json={'question':'email failure','entity_id':'email-service'}); assert response.status_code==200; assert response.json()['valid']
        assert client.post('/v1/impact',headers=h(b),json={'entity_id':'missing'}).status_code==404
        assert client.post('/v1/impact',headers=h(b),json={'entity_id':'email-service'}).status_code==200
        assert client.get('/').status_code==200
