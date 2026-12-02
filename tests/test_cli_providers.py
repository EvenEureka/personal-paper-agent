import json
import subprocess
import pytest
from paperagent import cli_providers as native
from paperagent.core import AgentError


@pytest.mark.parametrize('provider', ['codex-cli','claude-cli'])
def test_structured_cli_contract_and_no_shell(provider, monkeypatch):
    monkeypatch.setattr(native.shutil,'which',lambda name:'/bin/'+name)
    def execute(args,prompt,directory,timeout):
        assert isinstance(args,list) and args[0].startswith('/bin/')
        assert 'private input' in prompt
        assert 'private input' not in ' '.join(args)
        assert (directory/'schema.json').exists()
        result={'sections':['Results'],'figure_plan':[],'questions':[]}
        if provider=='codex-cli':
            assert '--ignore-user-config' in args and 'read-only' in args
            (directory/'response.json').write_text(json.dumps(result))
            return json.dumps({'type':'turn.completed','usage':{'input_tokens':10,'output_tokens':5}})
        assert args[args.index('--tools')+1]==''
        assert '--safe-mode' in args
        return json.dumps({'structured_output':result,'usage':{'input_tokens':10,'output_tokens':5}})
    monkeypatch.setattr(native,'execute',execute)
    result,usage=native.invoke('outline',{'context':'private input'},{'provider':provider,'model':'test'},'system')
    assert result['sections']==['Results'] and usage['input_tokens']==10
    assert usage['cost_usd'] is None and not usage['hard_token_limit_enforced']


def test_missing_binary_and_timeout(monkeypatch):
    monkeypatch.setattr(native.shutil,'which',lambda name:None)
    with pytest.raises(AgentError,match='Install'):native.invoke('outline',{}, {'provider':'claude-cli','model':'test'},'system')
    monkeypatch.setattr(native.shutil,'which',lambda name:'/bin/claude')
    def fail(*args): raise subprocess.TimeoutExpired('redacted',1)
    monkeypatch.setattr(native,'execute',fail)
    with pytest.raises(AgentError,match='timed out'):native.invoke('outline',{}, {'provider':'claude-cli','model':'test'},'system')


def test_failed_auth_response_never_echoed(monkeypatch):
    monkeypatch.setattr(native.shutil,'which',lambda name:'/bin/claude')
    monkeypatch.setattr(native,'execute',lambda *args:json.dumps({'is_error':True,'result':'secret credential diagnostic'}))
    with pytest.raises(AgentError) as exc:native.invoke('outline',{}, {'provider':'claude-cli','model':'test'},'system')
    assert 'secret credential' not in str(exc.value)


def test_real_subprocess_stdin_and_timeout(tmp_path):
    import sys
    assert native.execute([sys.executable,'-c','import sys;print(sys.stdin.read())'],'hello',tmp_path,5).strip()=='hello'
    with pytest.raises(subprocess.TimeoutExpired):
        native.execute([sys.executable,'-c','import time;time.sleep(30)'],'',tmp_path,0.1)


def test_codex_tool_event_rejected(monkeypatch):
    monkeypatch.setattr(native.shutil,'which',lambda name:'/bin/codex')
    def execute(args,prompt,directory,timeout):
        (directory/'response.json').write_text('{}')
        return json.dumps({'type':'item.completed','item':{'type':'command_execution'}})
    monkeypatch.setattr(native,'execute',execute)
    with pytest.raises(AgentError,match='structured result'):
        native.invoke('outline',{}, {'provider':'codex-cli','model':'test'},'system')


def test_native_response_cache_and_dollar_budget(tmp_path,monkeypatch):
    from paperagent.onboarding import setup,configure
    from paperagent.runner import Run
    from paperagent.core import read_json,write_json
    setup(tmp_path,'neurips2026',demo=True)
    configure(tmp_path,'codex-cli','test')
    monkeypatch.setattr(native.shutil,'which',lambda name:'/bin/codex')
    calls=[]
    def execute(args,prompt,directory,timeout):
        calls.append(args)
        (directory/'response.json').write_text('{"sections":["Results"],"figure_plan":[],"questions":[]}')
        return json.dumps({'type':'turn.completed','usage':{}})
    monkeypatch.setattr(native,'execute',execute)
    run=Run(tmp_path)
    result=run.call('outline',{})
    assert run.call('outline',{})==result
    assert len(calls)==1 and run.state['calls'][0]['input_tokens'] is None
    c=read_json(tmp_path/'paperagent.json');c['budget']['max_usd']=1
    write_json(tmp_path/'paperagent.json',c)
    with pytest.raises(AgentError,match='cannot enforce'):Run(tmp_path).call('outline',{'new':True})
    assert len(calls)==1


@pytest.mark.parametrize('provider', ['codex-cli','claude-cli'])
def test_native_transport_full_pipeline_and_resume(tmp_path,monkeypatch,provider):
    from paperagent.onboarding import setup,configure
    from paperagent.runner import Run
    from paperagent.providers import mock
    setup(tmp_path,'neurips2026',demo=True)
    configure(tmp_path,provider,'test-model')
    monkeypatch.setattr(native.shutil,'which',lambda name:'/usr/bin/'+name)
    invocations=[]
    def execute(args,prompt,directory,timeout):
        request=json.loads(prompt.rsplit('\n',1)[-1])
        invocations.append(request['task'])
        result=mock(request['task'],request['input_data'])
        usage={'input_tokens':100,'output_tokens':30}
        if provider=='codex-cli':
            (directory/'response.json').write_text(json.dumps(result))
            return json.dumps({'type':'turn.completed','usage':usage})
        return json.dumps({'structured_output':result,'usage':usage})
    monkeypatch.setattr(native,'execute',execute)
    run=Run(tmp_path);run.run()
    assert run.state['status']=='review_complete'
    assert (run.path/'artifacts/paper.pdf').is_file()
    assert len(invocations)==5
    Run(tmp_path).run()
    assert len(invocations)==5
