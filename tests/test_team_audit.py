from pathlib import Path
import pytest
from paperagent import providers
from paperagent.core import AgentError, read_json, write_json
from paperagent.onboarding import setup
from paperagent.team import execute
from paperagent.team_audit import audit
from paperagent.peer_contracts import load_role_skill


@pytest.fixture
def project(tmp_path):
    root=tmp_path/'project';setup(root,'neurips2026',demo=True);return root


def test_every_peer_has_complete_packaged_procedure():
    for role in ('figures','writer','checker'):
        s=load_role_skill(role)
        assert s['role']==role and len(s['instructions'])>2000
        assert isinstance(s['rubric'],dict)
    with pytest.raises(AgentError,match='Unknown'):
        load_role_skill('../credentials')


def test_team_audit_readonly_trace_and_staleness(project):
    r=execute(project)
    files={p:p.stat().st_mtime_ns for p in project.rglob('*') if p.is_file()}
    a=audit(project,r['run_id'])
    assert a['status']=='needs_researcher' and a['deliverable'] is False
    assert set(a['peer_verdicts'])=={'figures','writer','checker'}
    assert a['contract']['claims']
    assert a['contract']['coverage']['unmentioned_evidence_ids']==[]
    assert all(c['source_refs'] and c['figure_ids'] for c in a['contract']['claims'])
    assert files=={p:p.stat().st_mtime_ns for p in project.rglob('*') if p.is_file()}
    c=read_json(project/'paperagent.json');source=project/c['project']['metrics'][0]['source']
    source.write_text(source.read_text()+'\n')
    a=audit(project,r['run_id'])
    assert a['status']=='stale' and a['changed_inputs'] and not a['deliverable']


def test_unanimous_model_accept_cannot_hide_unmentioned_evidence(project,monkeypatch):
    original=providers.invoke
    def invoke(stage,payload,settings,**kw):
        if stage=='draft':
            # A model omits an entire supplied result while all peers still accept.
            payload=dict(payload,evidence=payload['evidence'][:1])
        return original(stage,payload,settings,**kw)
    monkeypatch.setattr(providers,'invoke',invoke)
    r=execute(project)
    assert r['status']=='blocked'
    a=audit(project,r['run_id'])
    assert set(a['peer_verdicts'].values())=={'accept'}
    assert a['contract']['coverage']['unmentioned_evidence_ids']
    assert a['deliverable'] is False


def test_all_role_skills_and_contract_reach_actual_requests(project,monkeypatch):
    original=providers.invoke;seen=[]
    def invoke(stage,payload,settings,**kw):
        seen.append((stage,payload,kw['system_prompt']))
        return original(stage,payload,settings,**kw)
    monkeypatch.setattr(providers,'invoke',invoke)
    r=execute(project)
    assert len(seen)==5
    for stage,payload,prompt in seen:
        assert payload['role_skill']['role']==payload['role']
        assert payload['role_skill']['instructions'] in prompt
        if stage=='peer-signoff':
            assert payload['paper_contract']['contract_hash']
    round_dir=Path(r['pdf']).parents[1]
    (round_dir/'paper-contract.json').write_text('{}')
    with pytest.raises(AgentError,match='artifact changed'):
        audit(project,r['run_id'])
