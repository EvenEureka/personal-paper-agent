"""Fault-injected model responses test the real orchestration and PDF build."""
import copy
import shutil
from pathlib import Path
import httpx
import pytest
from paperagent import providers, render
from paperagent.core import AgentError, read_json, write_json
from paperagent.runner import Run
from paperagent.revision import validate_revision, validate_review


@pytest.fixture
def project(tmp_path):
    root=tmp_path/'project'
    shutil.copytree(Path(__file__).parents[1]/'examples/thermal',root,
                    ignore=shutil.ignore_patterns('.paperagent'))
    c=read_json(root/'paperagent.json')
    c['budget'].update(max_calls=10,max_tokens=300000,max_retries=0,max_revisions=2)
    c['collaboration']={'reviewer':{'provider':'mock','model':'mock-v1','max_output_tokens':1000}}
    write_json(root/'paperagent.json',c)
    return root


def test_complete_revision_loop_and_export_rebuild(project,tmp_path):
    run=Run(project); outcome=run.refine()
    assert outcome['status']=='review_complete' and outcome['scientific_validation'] is False
    assert [c['stage'] for c in run.state['calls']]==['outline','draft','review','revise','review']
    assert run.state['active_revision']==1
    assert 'MOCK DEVELOPMENT OUTPUT.' in read_json(run.path/'draft.json')['content']['abstract']
    revised=run.require_current()
    assert 'MOCK REVISED DRAFT.' in revised['content']['abstract']
    assert 'MOCK REVISED DRAFT.' in (run.path/'artifacts/paper.tex').read_text()
    assert (run.path/'revisions/001/changes.diff').is_file()
    before=copy.deepcopy(run.state['calls'])
    run.refine()
    assert run.state['calls']==before
    out=run.export(tmp_path/'export')
    assert read_json(out/'draft.json')==revised
    assert (out/'history/draft.json').exists()
    rebuilt=Run(out/'inputs');rebuilt.draft();rebuilt.build()
    assert rebuilt.require_current()['content']==revised['content']
    assert not rebuilt.state['calls']


def test_revision_timeout_resume_retains_review(project,monkeypatch):
    invoke=providers.invoke;failed=False
    def fail_once(stage,payload,settings):
        nonlocal failed
        if stage=='revise' and not failed:
            failed=True
            raise httpx.ReadTimeout('simulated')
        return invoke(stage,payload,settings)
    monkeypatch.setattr(providers,'invoke',fail_once)
    run=Run(project)
    with pytest.raises(AgentError,match='timeout'):run.refine()
    assert run.state['target']=='refine'
    resumed=Run(project,run.id);resumed.refine()
    assert [c['stage'] for c in resumed.state['calls']]==['outline','draft','review','revise','revise','review']


def test_budget_stop_resume_no_duplicate_revision(project):
    c=read_json(project/'paperagent.json');c['budget']['max_calls']=4
    write_json(project/'paperagent.json',c)
    run=Run(project)
    with pytest.raises(AgentError,match='call budget'):run.refine()
    assert run.state['active_revision']==1
    with pytest.raises(AgentError,match='incomplete'):run.export(project/'deliverable')
    c['budget']['max_calls']=5;write_json(project/'paperagent.json',c)
    resumed=Run(project,run.id);resumed.refine()
    assert len(resumed.state['calls'])==5


def test_no_progress_stops_without_repeated_paid_response(project,monkeypatch):
    invoke=providers.invoke
    def no_edit(stage,payload,settings):
        if stage=='revise':
            return payload['draft'],{'cost_usd':None}
        return invoke(stage,payload,settings)
    monkeypatch.setattr(providers,'invoke',no_edit)
    run=Run(project)
    with pytest.raises(AgentError,match='no progress'):run.refine()
    count=len(run.state['calls'])
    assert (run.path/'revisions/001/candidate.json').exists()
    with pytest.raises(AgentError,match='no progress'):Run(project,run.id).refine()
    assert len(Run(project,run.id).state['calls'])==count


@pytest.mark.parametrize('change,reason',[
    ('binding','evidence bindings'),('number','unbound numbers'),
    ('methods','protected'),('question','unresolved'),('citation','Unresolved citations'),
    ('structure','section structure')])
def test_reject_fact_changes(project,change,reason):
    run=Run(project);run.draft()
    original=run.require_current()['content']; candidate=copy.deepcopy(original)
    if change=='binding':candidate['sections'][2]['text']=candidate['sections'][2]['text'].replace('{{passive_temp}}','{{active_temp}}')
    if change=='number':candidate['abstract']+=' Accuracy is 99.'
    if change=='methods':candidate['sections'][1]['text']='Different methods'
    if change=='question':candidate['questions']=[]
    if change=='citation':candidate['abstract']+=' [@fake]'
    if change=='structure':candidate['sections'].reverse()
    evidence=read_json(run.path/'evidence.json')['evidence']
    with pytest.raises(AgentError,match=reason):validate_revision(original,candidate,evidence,set())


def test_revision_limit_preserves_unresolved_findings(project):
    c=read_json(project/'paperagent.json');c['budget']['max_revisions']=0;write_json(project/'paperagent.json',c)
    run=Run(project)
    with pytest.raises(AgentError,match='limit'):run.refine()
    assert len(run.state['calls'])==3
    assert read_json(run.path/'refinement.json')['unresolved_findings']
    assert (run.path/'artifacts/paper.pdf').exists()


def test_manual_only_findings_do_not_trigger_revision(project,monkeypatch):
    invoke=providers.invoke
    def manual(stage,payload,settings):
        if stage=='review':
            return {'summary':'Author must decide','findings':[{'severity':'manual','message':'Confirm experiment design','evidence_ids':[]}]},{'cost_usd':None}
        return invoke(stage,payload,settings)
    monkeypatch.setattr(providers,'invoke',manual)
    run=Run(project)
    assert run.refine()['status']=='needs_researcher'
    assert len(run.state['calls'])==3


def test_compilation_failure_after_revision_resumes_without_rewrite(project,monkeypatch):
    original=render.compile_pdf; calls=0
    def fail_second(*args,**kwargs):
        nonlocal calls
        calls+=1
        if calls==2:raise AgentError('simulated revised compile failure')
        return original(*args,**kwargs)
    monkeypatch.setattr(render,'compile_pdf',fail_second)
    run=Run(project)
    with pytest.raises(AgentError,match='revised compile'):run.refine()
    assert run.state['active_revision']==1
    resumed=Run(project,run.id);resumed.refine()
    assert [c['stage'] for c in resumed.state['calls']].count('revise')==1


def test_revision_history_tamper_blocks_build(project):
    run=Run(project);run.refine()
    write_json(run.path/'claims.json',[])
    with pytest.raises(AgentError,match='artifact changed'):run.build()


def test_review_schema_rejects_string_evidence_list():
    with pytest.raises(AgentError,match='invalid or unknown'):
        validate_review({'summary':'x','findings':[{'severity':'warning','message':'x','evidence_ids':'x'}]},[])


def test_cli_refine_and_resume(project):
    from paperagent.cli import main
    assert main(['refine',str(project)])==0
    run_id=(project/'.paperagent/latest').read_text()
    assert main(['resume',run_id,'--project',str(project)])==0
    assert len(Run(project,run_id).state['calls'])==5


def test_redraft_without_rebuild_cannot_export_stale_pdf(project,tmp_path):
    run=Run(project);run.draft();run.build()
    (project/'thermal.csv').write_text('strategy,kelvin\npassive,300.0\nactive,298.5\n')
    run.draft()
    with pytest.raises(AgentError,match='stale'):run.export(tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_changed_review_cannot_export_as_completed(project,tmp_path):
    run=Run(project);run.refine()
    review=read_json(run.content_path('review.json'))
    review['findings']=[{'severity':'error','message':'New unresolved issue','evidence_ids':[]}]
    write_json(run.content_path('review.json'),review)
    with pytest.raises(AgentError,match='stale or changed'):run.export(tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_invalid_review_response_retained_without_repeat_call(project,monkeypatch):
    invoke=providers.invoke
    def malformed(stage,payload,settings):
        if stage=='review':
            return {'summary':'diagnostic','findings':[{'severity':'info','message':'unsupported severity','evidence_ids':[]}]},{'cost_usd':None}
        return invoke(stage,payload,settings)
    monkeypatch.setattr(providers,'invoke',malformed)
    run=Run(project);run.draft()
    with pytest.raises(AgentError,match='Malformed'):run.review()
    count=len(run.state['calls'])
    response=run.path/run.state['calls'][-1]['response_path']
    assert read_json(response)['findings'][0]['severity']=='info'
    with pytest.raises(AgentError,match='Malformed'):Run(project,run.id).review()
    assert len(Run(project,run.id).state['calls'])==count


def test_declared_claim_constraint_rejects_incorrect_judge_description():
    from paperagent.core import validate_draft
    d={'abstract':'Human-judged accuracy improved.','sections':[{'heading':'Results','text':'Results.'}]}
    with pytest.raises(AgentError,match='claim constraint'):
        validate_draft(d,[],set(),['human-judged'])
    validate_draft(d,[],set())  # Restrictions belong to a project, never global research defaults.


def test_grouped_citations_are_validated_and_rendered():
    from paperagent.core import validate_draft
    from paperagent.render import text_tex
    d={'abstract':'Evidence [@first; @second].','sections':[{'heading':'Intro','text':'No other citations.'}]}
    validate_draft(d,[],{'first','second'})
    assert text_tex(d['abstract'],{})==r'Evidence \citep{first,second}.'
    with pytest.raises(AgentError,match='Unresolved citations'):validate_draft(d,[],{'first'})
    d['abstract']='Evidence [@first, @second].'
    with pytest.raises(AgentError,match='Malformed citation'):validate_draft(d,[],{'first','second'})


def test_confidence_tokens_bind_to_source_and_strict_numbers():
    from paperagent.core import validate_draft
    from paperagent.render import text_tex
    ev=[{'id':'gain','value':8.9,'confidence_interval':[6.1,11.9],'decimals':1,'caveat':'Reported interval'}]
    d={'abstract':'F1: {{gain}} ({{gain:lo}} to {{gain:hi}}).',
       'sections':[{'heading':'Results','text':'BM25 uses the supplied evidence.'}]}
    claims,_=validate_draft(d,ev,set(),strict_numbers=True)
    assert claims[0]['numbers']=={'gain':8.9,'gain:lo':6.1,'gain:hi':11.9}
    assert text_tex(d['abstract'],{'gain':ev[0]})=='F1: 8.9 (6.1 to 11.9).'
    d['abstract']='F1 improved 8.9 points ({{gain}}).'
    with pytest.raises(AgentError,match='Unbound numerical'):validate_draft(d,ev,set(),strict_numbers=True)
    d['abstract']='Bounds {{gain:lo}}.';ev[0]['confidence_interval']='unknown'
    with pytest.raises(AgentError,match='No confidence'):validate_draft(d,ev,set(),strict_numbers=True)


def test_actual_token_usage_releases_successful_reservation(project):
    run=Run(project)
    payload={'project':{'goal':'one'},'evidence':[]}
    run.call('outline',payload)
    reserve=run.state['calls'][0]['reserved_tokens']
    run.c['budget']['max_tokens']=reserve+1
    run.call('outline',{'project':{'goal':'two'},'evidence':[]})
    assert len(run.state['calls'])==2


def test_strict_initial_draft_gets_one_validation_repair(project,monkeypatch):
    c=read_json(project/'paperagent.json');c['project']['strict_numeric_bindings']=True
    write_json(project/'paperagent.json',c)
    invoke=providers.invoke
    def invalid_first(stage,payload,settings):
        draft,usage=invoke(stage,payload,settings)
        if stage=='draft':draft['abstract']='Score is 99.'
        return draft,usage
    monkeypatch.setattr(providers,'invoke',invalid_first)
    run=Run(project);run.draft()
    assert [c['stage'] for c in run.state['calls']]==['outline','draft','draft-repair']
    assert '99' not in run.require_current()['content']['abstract']
