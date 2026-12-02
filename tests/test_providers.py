import json
import httpx
import pytest
from paperagent.providers import invoke
from paperagent.core import AgentError

@pytest.mark.parametrize('name,env,response',[
 ('openai','OPENAI_API_KEY',{'choices':[{'message':{'content':'{"sections":["Methods"]}'}}],'usage':{'prompt_tokens':20,'completion_tokens':10}}),
 ('anthropic','ANTHROPIC_API_KEY',{'content':[{'type':'text','text':'{"sections":["Methods"]}'}],'usage':{'input_tokens':20,'output_tokens':10}}),
 ('gemini','GEMINI_API_KEY',{'candidates':[{'content':{'parts':[{'text':'{"sections":["Methods"]}'}]}}],'usageMetadata':{'promptTokenCount':20,'candidatesTokenCount':10}})])
def test_provider_wire_contract(name,env,response,monkeypatch):
    monkeypatch.setenv(env,'not-a-real-secret')
    requests=[]
    def handler(req):
        requests.append(req)
        return httpx.Response(200,json=response)
    client=httpx.Client
    monkeypatch.setattr(httpx,'Client',lambda **kw:client(transport=httpx.MockTransport(handler),**kw))
    result,usage=invoke('outline',{'context':'untrusted data'}, {'provider':name,'model':'test-model','max_output_tokens':100})
    assert result['sections']==['Methods']
    assert usage['input_tokens']==20 and usage['output_tokens']==10 and usage['cost_usd'] is None
    assert len(requests)==1
    assert 'not-a-real-secret' not in str(usage)
    assert 'not-a-real-secret' not in str(requests[0].url)


def test_missing_key_does_not_dispatch(monkeypatch):
    monkeypatch.delenv('ANTHROPIC_API_KEY',raising=False)
    with pytest.raises(AgentError,match='Missing ANTHROPIC_API_KEY'):
        invoke('draft',{}, {'provider':'anthropic','model':'test-model'})


def test_openai_review_uses_strict_enum_schema(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','test-only')
    requests=[]
    def handler(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200,json={'choices':[{'message':{'content':'{"summary":"ok","findings":[]}'}}],
                                      'usage':{'prompt_tokens':1,'completion_tokens':1}})
    client=httpx.Client
    monkeypatch.setattr(httpx,'Client',lambda **kw:client(transport=httpx.MockTransport(handler),**kw))
    invoke('review',{}, {'provider':'openai','model':'test-model'})
    fmt=requests[0]['response_format']
    assert fmt['type']=='json_schema' and fmt['json_schema']['strict'] is True
    schema=fmt['json_schema']['schema']
    assert schema['properties']['findings']['items']['properties']['severity']['enum']==['error','warning','manual']
