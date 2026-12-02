import copy
from pathlib import Path

import pymupdf
import pytest

from paperagent.core import AgentError, config, inspect_project
from paperagent.figure_peer import default_plan, load_memory, render_plan, validate_plan


def evidence():
    return [dict(id='baseline', value=-.4, unit='F1 points', group='Reranking',
                 regime='primary', metric='answer contrast', split='held-out', dataset='A',
                 label='Baseline', confidence_interval=[-1.2, .3], decimals=2),
            dict(id='improved', value=1.5, unit='F1 points', group='Reranking',
                 regime='primary', metric='answer contrast', split='held-out', dataset='B',
                 label='Improved', confidence_interval='unknown', decimals=2)]


def test_plan_separates_scope_and_requires_complete_coverage():
    rows=evidence()
    for field in ('unit','metric','regime','split','group'):
        changed=copy.deepcopy(rows);changed[1][field]='different'
        assert len(default_plan(changed)['panels'])==2
        wrong=default_plan(rows)
        assert validate_plan(wrong,changed)
    plan=default_plan(rows)
    plan['panels'][0]['evidence_ids']=['baseline']
    assert any(i['code']=='figure_coverage' for i in validate_plan(plan,rows))
    plan['panels'][0]['evidence_ids']=['baseline','baseline','improved']
    assert any(i['code']=='figure_coverage' for i in validate_plan(plan,rows))


@pytest.mark.parametrize('mutation', ['code','path','unit','unknown','interval','oversize'])
def test_bad_plan_rejected_before_output(tmp_path,mutation):
    rows=evidence();plan=default_plan(rows)
    if mutation in ('code','path'): plan['panels'][0][mutation]='../../outside'
    elif mutation=='unit': plan['panels'][0]['unit']='percent'
    elif mutation=='unknown': plan['panels'][0]['evidence_ids']=['invented']
    elif mutation=='interval': rows[0]['confidence_interval']=[0,1]
    else: plan['panels'][0]['title']='X'*161
    with pytest.raises(AgentError): render_plan(tmp_path/'new',rows,plan)
    assert not (tmp_path/'new').exists()


def test_real_figures_use_reported_values_and_literal_labels(tmp_path):
    rows=evidence();rows[0]['label']=r'Literal $x$ and \input{missing}'
    plan=default_plan(rows);original=copy.deepcopy(rows)
    manifest=render_plan(tmp_path,rows,plan)
    assert rows==original
    assert manifest['panels'][0]['evidence_ids']==['baseline','improved']
    assert len(manifest['assets'])==4
    with pymupdf.open(tmp_path/'figures/figure-1.pdf') as doc:
        text=''.join(p.get_text() for p in doc)
        assert 'F1 points' in text and '1.50' in text
        assert '$x$' in text and '\\input{missing}' in text
        assert doc[0].get_drawings() # vector paths, not a flattened generated image
        doc[0].get_pixmap()
    first=(tmp_path/'figures/figure-1.png').read_bytes()
    rows[1]['value']=2.5
    render_plan(tmp_path,rows,plan)
    assert first!=(tmp_path/'figures/figure-1.png').read_bytes()


def test_output_symlink_refused(tmp_path):
    outside=tmp_path/'outside';outside.mkdir()
    out=tmp_path/'out';out.mkdir();(out/'figures').symlink_to(outside)
    with pytest.raises(AgentError,match='symlink'):render_plan(out,evidence(),default_plan(evidence()))
    assert not list(outside.iterdir())


def test_retrieval_example_and_memory(tmp_path):
    root=Path(__file__).parents[1]/'examples/retrieval'
    rows=inspect_project(root,config(root))['evidence']
    plan=default_plan(rows)
    assert validate_plan(plan,rows)==[]
    manifest=render_plan(tmp_path,rows,plan)
    assert sum(len(p['evidence_ids']) for p in manifest['panels'])==20
    assert len(manifest['overviews'])>=2
    assert all((tmp_path/p).is_file() for p in manifest['assets'])
    memory=load_memory()
    assert len(memory['sources'])==3
    assert all(s['verification'] for s in memory['sources'])
    assert memory['feedback']==[]
