import copy
import json
from pathlib import Path

import pytest

from paperagent.core import AgentError, digest, inspect_project, config, validate_draft
from paperagent.figure_peer import default_plan
from paperagent.paper_contract import build_contract


def evidence():
    return [dict(id=eid, value=value, confidence_interval=[value-1, value+1],
                 source_path='results.json', locator=f'/{eid}/mean', file_hash='a'*64,
                 ci=[f'/{eid}/lo', f'/{eid}/hi'], unit='F1 points', scale=100,
                 group='Primary', metric='F1 contrast', regime='primary', split='held-out',
                 dataset='Example', caveat='Reported aggregate')
            for eid, value in [('a', 8.9), ('b', 1.0)]]


def draft(text):
    return {'abstract': 'Reported aggregate study.',
            'sections': [{'heading':'Results','text':text}], 'questions':[]}


def test_bound_claim_source_interval_and_figure_links_are_explicit():
    rows=evidence(); plan=default_plan(rows)
    manuscript=draft('The contrast is {{a}} F1 points ({{a:lo}} to {{a:hi}}). '
                     'The other contrast is {{b}} F1 points.')
    result=build_contract(manuscript,rows,plan)
    assert result['issues']==[]
    assert result['coverage']['used_evidence_ids']==['a','b']
    assert result['coverage']['unmentioned_evidence_ids']==[]
    claim=result['claims'][0]
    assert claim['figure_ids']==['figure-1'] and claim['location']=='sections/0'
    assert [r['locator'] for r in claim['source_refs']]==['/a/mean','/a/lo','/a/hi']
    assert [r['value'] for r in claim['source_refs']]==[8.9,7.9,9.9]
    assert all(r['file_hash']=='a'*64 and r['scale']==100 for r in claim['source_refs'])
    core_claims,_=validate_draft(manuscript,rows,set())
    assert claim['id']==core_claims[0]['id']
    body={k:v for k,v in result.items() if k!='contract_hash'}
    assert digest(body)==result['contract_hash']
    assert build_contract(manuscript,rows,plan)==result


def test_unmentioned_evidence_warns_without_inventing_unbound_claim_support():
    rows=evidence(); manuscript=draft('This proves a general causal mechanism. {{a}} F1 points.')
    result=build_contract(manuscript,rows,default_plan(rows))
    assert len(result['claims'])==1
    assert 'proves' not in result['claims'][0]['text']
    assert result['coverage']['unmentioned_evidence_ids']==['b']
    assert result['issues'][0]['code']=='contract_unmentioned_evidence'
    assert result['issues'][0]['severity']=='warning'
    assert result['issues'][0]['evidence_ids']==['b']
    assert 'unbound semantic claims are not assessed' in result['coverage']['scope']


def test_unknown_prose_ids_and_invalid_figure_coverage_fail_closed():
    rows=evidence(); plan=default_plan(rows)
    with pytest.raises(AgentError,match='unknown evidence'):
        build_contract(draft('{{made_up}} F1 points.'),rows,plan)
    omitted=copy.deepcopy(plan); omitted['panels'][0]['evidence_ids']=['a']
    with pytest.raises(AgentError,match='valid figure plan'):
        build_contract(draft('{{a}} F1 points.'),rows,omitted)
    duplicate=copy.deepcopy(plan);duplicate['panels'].append(copy.deepcopy(plan['panels'][0]))
    with pytest.raises(AgentError,match='valid figure plan'):
        build_contract(draft('{{a}} F1 points.'),rows,duplicate)


def test_contract_identity_changes_when_provenance_scope_value_or_plan_changes():
    rows=evidence(); manuscript=draft('{{a}} F1 points and {{b}} F1 points.')
    plan=default_plan(rows); first=build_contract(manuscript,rows,plan)['contract_hash']
    for field,value in [('file_hash','b'*64),('locator','/other/mean'),('dataset','Other'),('value',9.0)]:
        changed=copy.deepcopy(rows);changed[0][field]=value
        assert build_contract(manuscript,changed,plan)['contract_hash']!=first
    changed=copy.deepcopy(plan);changed['panels'][0]['caption']='A different supported caption.'
    assert build_contract(manuscript,rows,changed)['contract_hash']!=first
    changed=copy.deepcopy(manuscript);changed['questions']=['Clarify source.']
    assert build_contract(changed,rows,plan)['contract_hash']!=first


def test_missing_source_or_interval_provenance_is_an_error_not_assumed():
    rows=evidence();rows[0].pop('file_hash');rows[0].pop('ci')
    result=build_contract(draft('{{a}} F1 points, interval {{a:lo}} to {{a:hi}}.'),rows,default_plan(rows))
    codes={i['code'] for i in result['issues'] if i['severity']=='error'}
    assert codes=={'contract_source_provenance','contract_interval_provenance'}
    assert result['claims'][0]['source_refs'][1]['locator'] is None
    rows=evidence();rows[0]['source_path']='../outside.json'
    result=build_contract(draft('{{a}} F1 points.'),rows,default_plan(rows))
    assert any(i['code']=='contract_source_provenance' for i in result['issues'])


def test_claim_can_link_two_panels_and_abstract_without_mutating_inputs():
    rows=evidence();rows[1]['regime']='follow-up'
    plan=default_plan(rows)
    manuscript=draft('Separate regimes; do not pool.')
    manuscript['abstract']='Reported contrasts {{a}} F1 points and {{b}} F1 points.'
    before=copy.deepcopy((manuscript,rows,plan))
    result=build_contract(manuscript,rows,plan)
    assert result['claims'][0]['figure_ids']==['figure-1','figure-2']
    assert result['claims'][0]['location']=='abstract'
    assert (manuscript,rows,plan)==before


def test_retrieval_normalized_evidence_has_valid_contract_provenance():
    root=Path(__file__).parents[1]/'examples/retrieval'
    c=config(root);rows=inspect_project(root,c)['evidence']
    manuscript=draft(' '.join(f'{{{{{e["id"]}}}}} {e["unit"]}.' for e in rows))
    result=build_contract(manuscript,rows,default_plan(rows))
    assert len(result['coverage']['used_evidence_ids'])==20
    assert result['issues']==[]
    assert all(r['file_hash'] for claim in result['claims'] for r in claim['source_refs'])


def test_checker_skill_rubric_identifies_limits_and_equal_authority():
    root=Path(__file__).parents[1]/'src/paperagent/skills/paper-checker'
    rubric=json.loads((root/'rubric.json').read_text())
    assert rubric['role']=='checker' and rubric['skill']=='paper-checker'
    assert 'paper_contract' in rubric['required_inputs']
    assert rubric['provenance']['source_measurements_imported'] is False
    text=(root/'SKILL.md').read_text()
    assert 'no chief' in text and 'unbound' in text and 'actual visual' in text
