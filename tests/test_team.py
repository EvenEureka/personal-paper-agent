import json
from pathlib import Path
import pytest
from paperagent.core import AgentError, read_json, write_json
from paperagent.onboarding import setup
from paperagent.team import execute
from paperagent import providers


@pytest.fixture
def project(tmp_path):
    root=tmp_path/'project'
    setup(root,'neurips2026',demo=True)
    return root


def test_team_real_build_equal_votes_resume_and_integrity(project):
    result=execute(project)
    assert result['model_calls']==5
    assert result['status']=='needs_researcher'  # visual/human work is not auto-approved
    assert Path(result['pdf']).is_file()
    round_dir=Path(result['pdf']).parents[1]
    votes=read_json(round_dir/'signoffs.json')
    assert set(votes)=={'figures','writer','checker'}
    assert {v['artifact_hash'] for v in votes.values()}=={result['artifact_hash']}
    assert execute(project,run_id=result['run_id'])['model_calls']==5
    (round_dir/'draft.json').write_text('{}')
    with pytest.raises(AgentError,match='artifact changed'):
        execute(project,run_id=result['run_id'])


def test_team_live_opt_in_before_dispatch(project):
    c=read_json(project/'paperagent.json');c['team']={'checker':{'provider':'openai','model':'example'}}
    write_json(project/'paperagent.json',c)
    with pytest.raises(AgentError,match='--live'):
        execute(project)
    assert not (project/'.paperagent/latest').exists()


def test_team_cached_responses_after_failure_and_skill_delivery(project,monkeypatch):
    original=providers.invoke;seen=[];fail=[True]
    def invoke(stage,payload,settings,**kw):
        seen.append((stage,payload,kw))
        if stage=='peer-signoff' and payload['role']=='checker' and fail[0]:
            fail[0]=False
            raise AgentError('Synthetic checker interruption')
        return original(stage,payload,settings,**kw)
    monkeypatch.setattr(providers,'invoke',invoke)
    with pytest.raises(AgentError,match='Synthetic'):
        execute(project)
    run_id=(project/'.paperagent/latest').read_text().strip()
    r=execute(project,run_id=run_id)
    assert r['model_calls']==6  # failed call remains accounted for
    assert len([s for s,p,k in seen if s=='draft'])==1
    writing=next(p for s,p,k in seen if s=='draft')
    assert writing['writing_skill']['instructions']
    assert 'rubric' in writing['writing_skill']
    assert all('role_memory' in p for _,p,_ in seen)


def test_team_budget_blocks_no_silent_expansion(project):
    c=read_json(project/'paperagent.json');c['budget']['max_calls']=2;write_json(project/'paperagent.json',c)
    with pytest.raises(AgentError,match='call budget'):
        execute(project)
    run_id=(project/'.paperagent/latest').read_text().strip()
    c['budget']['max_calls']=5;write_json(project/'paperagent.json',c)
    assert execute(project,run_id=run_id)['model_calls']==5


def test_team_rejects_changed_skill_or_inputs(project):
    r=execute(project)
    c=read_json(project/'paperagent.json');c['project']['goal']='Different question';write_json(project/'paperagent.json',c)
    with pytest.raises(AgentError,match='inputs, roles, skill'):
        execute(project,run_id=r['run_id'])


def test_team_detects_source_edit_during_model_call(project,monkeypatch):
    original=providers.invoke;changed=[False]
    def invoke(stage,payload,settings,**kw):
        result=original(stage,payload,settings,**kw)
        if not changed[0]:
            changed[0]=True
            c=read_json(project/'paperagent.json')
            source=project/c['project']['metrics'][0]['source']
            source.write_text(source.read_text()+'\n')
        return result
    monkeypatch.setattr(providers,'invoke',invoke)
    with pytest.raises(AgentError,match='inputs changed during'):
        execute(project)


def test_team_any_peer_can_trigger_second_round(project,monkeypatch):
    original=providers.invoke;warned=[False]
    c=read_json(project/'paperagent.json');c['budget']['max_calls']=10;write_json(project/'paperagent.json',c)
    def invoke(stage,payload,settings,**kw):
        if stage=='peer-signoff' and payload['role']=='figures' and not warned[0]:
            warned[0]=True
            return {'verdict':'revise','summary':'Remove development label.',
                    'findings':[{'severity':'warning','message':'Change development label.','evidence_ids':[]}]}, {'input_tokens':0,'output_tokens':0,'cost_usd':None}
        return original(stage,payload,settings,**kw)
    monkeypatch.setattr(providers,'invoke',invoke)
    r=execute(project,rounds=2)
    assert r['round']==2 and r['model_calls']==10
    assert r['status']=='needs_researcher'
    assert execute(project,rounds=2,run_id=r['run_id'])['model_calls']==10


def test_team_provenance_tampering_rejected(project):
    r=execute(project)
    p=Path(r['output'])/'team.json';board=read_json(p)
    board['frozen']['writing_skill']['instructions']='Changed'
    write_json(p,board)
    with pytest.raises(AgentError,match='provenance changed'):
        execute(project,run_id=r['run_id'])
