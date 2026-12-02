import pytest
from paperagent.onboarding import setup
from paperagent.runner import Run
from paperagent.core import AgentError, read_json, write_json
from paperagent.traceability import trace, impact, questions, answer


@pytest.fixture
def project(tmp_path):
    setup(tmp_path,'neurips2026',demo=True)
    Run(tmp_path).run()
    return tmp_path


def test_trace_links_values_prose_and_assets_without_writes(project):
    before={str(p):p.read_bytes() for p in project.rglob('*') if p.is_file()}
    report=trace(project,'passive_temp')
    row=report['records'][0]
    assert row['evidence']['value']==305.25
    assert row['evidence']['source_path']=='thermal.csv'
    assert row['claims'] and row['generated_assets']
    assert row['claims'][0]['status']=='linked_not_semantically_verified'
    assert report['input_status']=='up_to_date'
    assert {str(p):p.read_bytes() for p in project.rglob('*') if p.is_file()}==before
    with pytest.raises(AgentError,match='not found'): trace(project,'wrong')


def test_impact_modified_and_deleted_source(project):
    (project/'thermal.csv').write_text('strategy,kelvin\npassive,1\nactive,2\n')
    report=impact(project)
    assert report['status']=='stale' and report['affected_claims']
    assert set(report['affected_evidence_ids'])=={'passive_temp','active_temp'}
    assert trace(project,'passive_temp')['records'][0]['evidence']['value']==305.25
    (project/'thermal.csv').unlink()
    assert impact(project)['changed_sources'][0]['kind']=='removed_or_missing'


def test_budget_only_does_not_invalidate_but_scope_does(project):
    c=read_json(project/'paperagent.json');c['budget']['max_calls']=10
    write_json(project/'paperagent.json',c)
    assert impact(project)['status']=='up_to_date'
    c['project']['metrics'][0]['unit']='wrong-unit'
    write_json(project/'paperagent.json',c)
    assert impact(project)['whole_draft_review_required']


def test_tampered_claims_are_not_trusted(project):
    run=Run(project)
    run.content_path('claims.json').write_text('[]')
    with pytest.raises(AgentError,match='artifacts changed'): trace(project)


def test_answers_append_context_do_not_claim_resolution(project):
    item=questions(project)['items'][0]
    result=answer(project,item['id'],'This is a synthetic software demonstration.')
    assert not result['resolved']
    answer(project,item['id'],'Additional clarification, no new experiment was performed.')
    notes=read_json(project/'paperagent-researcher-notes.json')
    assert len(notes['answers'])==2
    assert impact(project)['status']=='stale'
    assert 'paperagent-researcher-notes.json' in read_json(project/'paperagent.json')['project']['context']


def test_researcher_cannot_answer_wrong_or_changed_evidence(project):
    with pytest.raises(AgentError,match='not found'): answer(project,'wrong','text')
    item=questions(project)['items'][0]
    (project/'thermal.csv').unlink()
    with pytest.raises(AgentError,match='Inputs changed'): answer(project,item['id'],'text')


def test_old_run_query_does_not_move_latest(project):
    previous=(project/'.paperagent/latest').read_text()
    Run(project,new=True)
    latest=(project/'.paperagent/latest').read_text()
    assert latest!=previous
    assert trace(project,run_id=previous)['records']
    assert (project/'.paperagent/latest').read_text()==latest
