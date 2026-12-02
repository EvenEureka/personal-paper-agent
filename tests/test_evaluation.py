import json
from pathlib import Path
import pytest
from paperagent.core import AgentError, read_json, write_json
from paperagent.evaluation import freeze, execute, load_plan, BASELINE_PROMPT
from paperagent import providers


def setup(tmp_path, arms=None, repetitions=1):
    spec = tmp_path / 'spec.json'
    write_json(spec, {'projects': [str(Path(__file__).parents[1] / 'examples/refinement')],
                     'arms': arms or ['direct', 'generic', 'full', 'no_revision'],
                     'repetitions': repetitions, 'budget': {'max_calls': 10, 'max_tokens': 300000}})
    dest = tmp_path / 'evaluation'
    freeze(spec, dest)
    return dest


def test_all_arms_isolated_resume_and_blind_packages(tmp_path, monkeypatch):
    seen = []
    invoke = providers.invoke
    def tracking(stage, payload, settings, **kwargs):
        seen.append((stage, kwargs.get('system_prompt')))
        return invoke(stage, payload, settings, **kwargs)
    monkeypatch.setattr(providers, 'invoke', tracking)
    dest = setup(tmp_path)
    result = execute(dest)
    assert result['total'] == result['completed'] == 4
    by_arm = {r['arm']: r for r in result['results']}
    assert by_arm['direct']['model_calls'] == 1
    assert by_arm['generic']['model_calls'] == 4
    assert by_arm['full']['model_calls'] == 5
    assert by_arm['no_revision']['model_calls'] == 2
    assert any(prompt == BASELINE_PROMPT for _, prompt in seen)
    assert any(prompt is None for _, prompt in seen)
    count = len(seen)
    assert execute(dest)['completed'] == 4
    assert len(seen) == count
    for trial in result['results']:
        package = dest / 'reviewer' / trial['id']
        assert {p.name for p in package.iterdir()} == {'paper.pdf', 'annotation.json'}
        annotation = read_json(package / 'annotation.json')
        assert annotation['quantitative_claims'] is None
        assert 'arm' not in annotation
    assert not list((dest / 'snapshots').rglob('.paperagent'))


def test_new_trials_not_cached_across_repetitions(tmp_path):
    dest = setup(tmp_path, ['direct'], 2)
    result = execute(dest)
    assert len({r['id'] for r in result['results']}) == 2
    assert sum(r['model_calls'] for r in result['results']) == 2


def test_frozen_input_tamper_and_plan_changes(tmp_path):
    dest = setup(tmp_path, ['direct'])
    source = dest / 'snapshots/project-001/thermal.csv'
    source.write_text('tampered')
    with pytest.raises(AgentError, match='inputs changed'): execute(dest)


def test_failure_is_retained_and_retry_explicit(tmp_path, monkeypatch):
    dest = setup(tmp_path, ['direct'])
    invoke = providers.invoke
    def fail(*args, **kwargs): raise AgentError('simulated failure')
    monkeypatch.setattr(providers, 'invoke', fail)
    assert execute(dest)['failed'] == 1
    monkeypatch.setattr(providers, 'invoke', invoke)
    assert execute(dest)['failed'] == 1
    result = execute(dest, retry_failed=True)
    assert result['completed'] == 1
    assert result['results'][0]['model_calls'] == 2
    assert result['results'][0]['usage_incomplete']


def test_live_opt_in_precedes_calls(tmp_path):
    dest = setup(tmp_path, ['direct'])
    # Freeze a separate live plan, without dispatching credentials or HTTP.
    spec = tmp_path / 'spec.json'
    data = read_json(spec)
    data['model'] = {'provider': 'openai', 'model': 'test-model'}
    write_json(spec, data)
    live = tmp_path / 'live'
    freeze(spec, live)
    with pytest.raises(AgentError, match='--live'): execute(live)
    assert not (live / 'trials').exists()


def test_interrupted_trial_resumes_without_repeating_saved_response(tmp_path, monkeypatch):
    dest = setup(tmp_path, ['generic'])
    invoke = providers.invoke
    def interrupt(stage, payload, settings, **kwargs):
        if stage == 'review': raise KeyboardInterrupt()
        return invoke(stage, payload, settings, **kwargs)
    monkeypatch.setattr(providers, 'invoke', interrupt)
    with pytest.raises(KeyboardInterrupt): execute(dest)
    monkeypatch.setattr(providers, 'invoke', invoke)
    result = execute(dest)
    assert result['completed'] == 1
    trial = result['results'][0]
    state = next((dest / 'trials' / trial['id']).rglob('run.json'))
    calls = read_json(state)['calls']
    assert sum(c['stage'] == 'draft' for c in calls) == 1
    assert trial['usage_incomplete']


def test_completed_pdf_tamper_does_not_trigger_new_calls(tmp_path):
    dest = setup(tmp_path, ['direct'])
    trial = execute(dest)['results'][0]
    (dest / 'reviewer' / trial['id'] / 'paper.pdf').write_bytes(b'broken')
    with pytest.raises(AgentError, match='PDF changed'): execute(dest)
