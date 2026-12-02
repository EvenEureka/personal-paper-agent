import pytest
from paperagent.importing import scan, import_evidence
from paperagent.onboarding import setup
from paperagent.core import AgentError, read_json


def project(tmp_path, raw='{"accuracy":0.9,"seed":42,"flag":true,"bad":"nan"}'):
    setup(tmp_path,'neurips2026')
    (tmp_path/'results.json').write_text(raw)
    return tmp_path


def apply(root, selections, **kwargs):
    return import_evidence(root,'results.json',selections,unit='ratio',dataset='test',condition='baseline',**kwargs)


def test_scan_readonly_and_explicit_selection(tmp_path):
    root=project(tmp_path)
    before=(root/'paperagent.json').read_bytes()
    found=scan(root,'results.json')
    assert [c['pointer'] for c in found['candidates']]==['/accuracy','/seed']
    assert (root/'paperagent.json').read_bytes()==before
    result=apply(root,['/accuracy'],expected_sha256=found['source_sha256'])
    assert result['evidence_count']==1
    assert read_json(root/'paperagent.json')['project']['metrics'][0]['pointer']=='/accuracy'


def test_atomic_bad_pointer_duplicate_and_stale_hash(tmp_path):
    root=project(tmp_path)
    before=(root/'paperagent.json').read_bytes()
    for fields in (['/accuracy','/missing'],['/flag'],['/accuracy','/accuracy']):
        with pytest.raises(AgentError): apply(root,fields)
        assert (root/'paperagent.json').read_bytes()==before
    with pytest.raises(AgentError,match='changed'): apply(root,['/accuracy'],expected_sha256='stale')
    apply(root,['/accuracy'])
    with pytest.raises(AgentError,match='already mapped'): apply(root,['/accuracy'])


def test_escaped_json_pointer_and_conflicting_conditions(tmp_path):
    root=project(tmp_path,'{"a/b~c":1,"trials":[{"score":1},{"score":2}]}')
    assert scan(root,'results.json')['candidates'][0]['pointer']=='/a~1b~0c'
    apply(root,['/a~1b~0c'])
    before=(root/'paperagent.json').read_bytes()
    with pytest.raises(AgentError,match='conflict'): apply(root,['/trials/0/score','/trials/1/score'])
    assert (root/'paperagent.json').read_bytes()==before


def test_csv_and_duplicate_headers(tmp_path):
    root=project(tmp_path)
    (root/'table.csv').write_text('condition,score\nbaseline,0.5\nnew,0.8\n')
    assert [c['pointer'] for c in scan(root,'table.csv')['candidates']]==['/0/score','/1/score']
    (root/'table.csv').write_text('score,score\n1,2\n')
    with pytest.raises(AgentError,match='unique'): scan(root,'table.csv')


def test_reject_ambiguous_json_hidden_and_outside(tmp_path):
    root=project(tmp_path,'{"score":1,"score":2}')
    with pytest.raises(AgentError,match='Duplicate'): scan(root,'results.json')
    for source in ('../results.json','.env','/tmp/results.json'):
        with pytest.raises(AgentError): scan(root,source)


def test_scan_limit_and_no_script_execution(tmp_path):
    import json
    root=project(tmp_path,json.dumps(list(range(1002))))
    result=scan(root,'results.json')
    assert len(result['candidates'])==1000 and result['truncated']
    (root/'script.py').write_text('raise RuntimeError("must not run")')
    with pytest.raises(AgentError): scan(root,'script.py')
