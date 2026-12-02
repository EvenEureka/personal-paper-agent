"""First-run setup and read-only diagnostics. Never stores credentials."""
import os
import shutil
from pathlib import Path
from .core import AgentError, config, read_json, write_json, inspect_project, input_snapshot, digest, local

PROVIDERS = {'openai': 'OPENAI_API_KEY', 'anthropic': 'ANTHROPIC_API_KEY',
             'gemini': 'GEMINI_API_KEY', 'mock': None, 'researcher': None, 'codex-cli': None, 'claude-cli': None}


def model_settings(provider, model):
    if provider not in PROVIDERS or provider == 'researcher':
        raise AgentError('Choose mock, openai, anthropic, gemini, codex-cli or claude-cli')
    if provider != 'mock' and (not model or model.startswith(('sk-', 'AIza'))):
        raise AgentError('Supply an explicit model ID, never an API key')
    return {'provider': provider, 'model': model or 'mock-v1',
            'timeout_seconds': 120, 'max_output_tokens': 6000}


def configure(root, provider, model):
    c = config(root)
    settings = model_settings(provider, model)
    c['model'] = settings
    c['collaboration'] = {'reviewer': dict(settings)}
    write_json(Path(root) / 'paperagent.json', c)
    return {'provider': provider, 'model': settings['model'],
            'credential_environment_variable': PROVIDERS[provider],
            'reviewer': 'same model', 'network_checked': False,
            'next': 'Run paperagent doctor, then paperagent run'}


def setup(root, template, *, demo=False, interactive=False):
    from .cli import init
    root = Path(root).resolve()
    if (root / 'paperagent.json').exists():
        raise AgentError('paperagent.json already exists; not overwritten')
    if demo and (root / 'thermal.csv').exists():
        raise AgentError('thermal.csv already exists; not overwritten')
    answers = {}
    if interactive:
        import sys
        if not sys.stdin.isatty():
            raise AgentError('--interactive requires a terminal; use init --demo or configure flags')
        for key, label in [('title', 'Paper title'), ('authors', 'Authors'), ('goal', 'Research question'),
                           ('methods', 'Completed methods'), ('limitations', 'Known limitations')]:
            print(label + ': ', end='', file=sys.stderr, flush=True)
            answers[key] = input().strip()
        print('Provider [mock/openai/anthropic/gemini/codex-cli/claude-cli] (mock): ', end='', file=sys.stderr, flush=True)
        provider = input().strip() or 'mock'
        model = None
        if provider != 'mock':
            print('Model ID (not API key): ', end='', file=sys.stderr, flush=True)
            model = input().strip()
        settings = model_settings(provider, model)  # Validate before creating files.
    result = init(root, template)
    c = config(root)
    c['budget'].update(max_calls=7, max_tokens=300000, max_revisions=2, max_retries=0)
    if demo:
        (root / 'thermal.csv').write_text('strategy,kelvin\npassive,305.25\nactive,298.50\n')
        c['project'].update(title='Synthetic cooling comparison', authors='Demo researcher',
            goal='Compare temperatures in synthetic data; lower is better.',
            methods='Synthetic readings for a software demonstration only.',
            limitations='Not a real experiment.', metrics=[{
                'id': name + '_temp', 'source': 'thermal.csv', 'pointer': f'/{i}/kelvin',
                'dataset': 'synthetic thermal', 'metric': 'temperature', 'condition': name,
                'group': 'Cooling strategies', 'label': name, 'unit': 'K',
                'scale': 1, 'decimals': 2, 'caveat': 'Synthetic data only.'}
                for i, name in enumerate(('passive', 'active'))])
    if interactive:
        c['project'].update({k: v for k, v in answers.items() if v})
        c['model'] = settings
    c['collaboration'] = {'reviewer': dict(c['model'])}
    write_json(root / 'paperagent.json', c)
    result['next'] = 'paperagent doctor PROJECT; paperagent run PROJECT' if demo else 'Add evidence with paperagent add-evidence --help, then doctor and run'
    result['demo'] = demo
    return result


def add_evidence(root, **metric):
    c = config(root)
    if any(m['id'] == metric['id'] for m in c['project']['metrics']):
        raise AgentError('Evidence ID already exists; not overwritten')
    local(root, metric['source'])  # No traversal or credential files.
    metric.update(label=metric['condition'], group=metric['metric'], scale=1, decimals=3,
                  caveat='Scope and statistical assumptions require researcher review.')
    c['project']['metrics'].append(metric)
    report = inspect_project(Path(root), c)
    errors = [i for i in report['issues'] if i['severity'] == 'error']
    if errors:
        raise AgentError('Evidence mapping failed: ' + str(errors))
    write_json(Path(root) / 'paperagent.json', c)
    return {'added': metric['id'], 'evidence_count': len(c['project']['metrics'])}


def doctor(root):
    c = config(root)
    checks = []
    for executable in ('latexmk', 'pdflatex', 'bibtex'):
        checks.append({'name': executable, 'ok': shutil.which(executable) is not None,
                       'fix': 'Install TeX Live with latexmk, latex-extra and recommended fonts'})
    models = [c['model'], *c.get('collaboration', {}).values()]
    for model in models:
        if model['provider'] not in ('mock','researcher'):
            checks.append({'name': 'model_id:'+model['provider'], 'ok': bool(model.get('model')),
                           'fix': 'Use paperagent configure --provider PROVIDER --model MODEL_ID'})
    for provider in sorted({m['provider'] for m in models}):
        env = PROVIDERS.get(provider)
        if provider in ('codex-cli','claude-cli'):
            from .cli_providers import EXECUTABLES
            checks.append({'name':'cli:'+provider,'ok':shutil.which(EXECUTABLES[provider]) is not None,
                           'fix':'Install '+EXECUTABLES[provider]+' and log in using its own CLI'})
        checks.append({'name': 'provider:' + provider,
                       'ok': provider in PROVIDERS and (env is None or bool(os.environ.get(env))),
                       'fix': 'Set ' + env + ' in your environment; never commit it' if env else 'Check provider configuration'})
    try:
        report = inspect_project(Path(root), c)
        checks.append({'name': 'evidence', 'ok': bool(report['evidence']) and not any(i['severity']=='error' for i in report['issues']),
                       'fix': 'Add explicit evidence mappings with paperagent add-evidence'})
    except (AgentError, OSError, ValueError, KeyError) as exc:
        checks.append({'name': 'evidence', 'ok': False, 'fix': str(exc)})
    return {'ready': all(c['ok'] for c in checks), 'checks': checks,
            'network_checked': False, 'model_access_verified': False}


def status(root):
    root = Path(root).resolve()
    latest = root / '.paperagent/latest'
    if not latest.exists():
        return {'status': 'not_started', 'next': 'paperagent doctor; paperagent run'}
    run_id = latest.read_text().strip()
    if not run_id or '/' in run_id or '..' in run_id:
        raise AgentError('Invalid run ID')
    folder = root / '.paperagent/runs' / run_id
    state = read_json(folder / 'run.json')
    revision = state.get('active_revision', 0)
    content = folder / f'revisions/{revision:03d}' if revision else folder
    questions = []
    stale = None
    if (content / 'draft.json').exists():
        draft = read_json(content / 'draft.json')
        questions = draft['content'].get('questions', [])
        try:
            stale = draft['snapshot'] != input_snapshot(root, config(root))
        except (AgentError, OSError, ValueError, KeyError):
            stale = True
    pdf = folder / 'artifacts/paper.pdf'
    expected = state.get('stages', {}).get('compile', {}).get('outputs', {}).get('artifacts/paper.pdf')
    pdf_intact = pdf.exists() and expected == digest(pdf.read_bytes())
    calls = state['calls']
    review_path = content / 'review.json'
    findings = read_json(review_path).get('findings',[]) if review_path.exists() else []
    return {'run_id': run_id, 'status': state['status'], 'inputs_changed': stale,
            'stages': {k:v['status'] for k,v in state['stages'].items()},
            'model_calls': len(calls), 'cost_usd': sum(c['cost_usd'] for c in calls) if calls and all(c.get('cost_usd') is not None for c in calls) else 'unknown',
            'reported_input_tokens': sum(c.get('input_tokens',0) or 0 for c in calls),
            'reported_output_tokens': sum(c.get('output_tokens',0) or 0 for c in calls),
            'usage_incomplete': any(c.get('status')!='done' or not isinstance(c.get('input_tokens'),int) or not isinstance(c.get('output_tokens'),int) for c in calls),
            'active_revision': revision, 'questions': questions, 'review_findings': findings,
            'pdf': str(pdf) if pdf.exists() else None, 'pdf_hash_verified': pdf_intact,
            'next': 'paperagent run PROJECT' if stale else 'paperagent resume --project PROJECT',
            'scientific_validation': False}
