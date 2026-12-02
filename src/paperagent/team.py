"""Equal-authority paper peers. Scheduling is deterministic, never a supervisor LLM."""
from pathlib import Path
from .core import (AgentError, bibliography_keys, digest, input_snapshot, local,
                   read_json, validate_draft, write_json)
from .runner import Run, project_lock
from .revision import validate_revision, protected_heading
from . import render

ROLES = ('figures', 'writer', 'checker')


def execute(project, *, rounds=1, live=False, run_id=None):
    from .peer_contracts import ROLE_PROMPTS, load_memory, load_role_skill
    from .figure_peer import validate_plan
    from .checker_peer import check_manuscript, validate_signoff, decision
    if type(rounds) is not int or not 1 <= rounds <= 3:
        raise AgentError('Team rounds must be between one and three')
    root = Path(project).resolve()
    from .core import config
    c = config(root)
    settings = {role: dict(c['model'], **c.get('team', {}).get(role, {})) for role in ROLES}
    allowed = {'mock', 'openai', 'anthropic', 'gemini', 'codex-cli', 'claude-cli'}
    for role, setting in settings.items():
        if setting.get('provider') not in allowed:
            raise AgentError(f'Team {role} requires a generating provider; configure mock or an enabled model')
        if setting['provider'] != 'mock' and not live:
            raise AgentError('Team live generation requires --live; no model call made')
    memories = {role: load_memory(role) for role in ROLES}
    role_skills = {role: load_role_skill(role) for role in ROLES}
    skill = role_skills['writer']
    engine = digest({p.name: digest(p.read_bytes()) for p in Path(__file__).parent.glob('*.py')})
    frozen = {'snapshot': input_snapshot(root, c), 'models': settings,
              'memories': memories, 'writing_skill': skill, 'role_skills': role_skills, 'engine': engine, 'rounds': rounds}
    with project_lock(root):
        run = Run(root, run_id=run_id, new=run_id is None)
        board = run.path / 'team.json'
        if board.exists():
            previous = read_json(board)
            if digest(previous.get('frozen')) != previous['frozen_hash']:
                raise AgentError('Saved team provenance changed')
            if previous['frozen_hash'] != digest(frozen):
                raise AgentError('Team inputs, roles, skill, engine or round limit changed; start a new team run')
        elif run_id is not None:
            raise AgentError('Run is not an existing team run')
        else:
            write_json(board, {'version': 1, 'frozen_hash': digest(frozen), 'frozen': frozen})
        import sys
        run.progress=lambda stage,event: print(f'{stage}: {event}',file=sys.stderr,flush=True)
        run.state['target'] = 'team'; run.save()
        try:
            report = run.inspect()
            evidence = report['evidence']
            p = c['project']
            payload = {'project': {k: v for k, v in p.items() if k not in ('metrics', 'draft')},
                       'profile': c['profile'], 'evidence': evidence,
                       'context': {n: local(root, n).read_text() for n in p.get('context', [])},
                       'bibliography_keys': sorted(bibliography_keys(root, c)),
                       'writing_rubric': skill['rubric']}
            if input_snapshot(root, config(root)) != frozen['snapshot']:
                raise AgentError('Team inputs changed during execution; start a new run')
            feedback, prior = [], None
            final = None
            for index in range(1, rounds + 1):
                folder = run.path / f'team/round-{index:03}'
                folder.mkdir(parents=True, exist_ok=True)
                # Explicit immutable round artifacts; cached stages never exempt integrity checks.
                saved = folder / 'result.json'
                if saved.exists():
                    if digest(saved.read_bytes()) != run.state.get('team_results', {}).get(str(index)):
                        raise AgentError('Saved team decision changed; refusing stale signoffs')
                    final = read_json(saved)
                    _verify_files(folder, final['files'])
                    if final['status'] != 'revise':
                        break
                    feedback = final['findings']
                    prior = read_json(folder / 'draft.json')
                    continue
                context = dict(payload, feedback=feedback)
                def model_json(name, stage, role, data):
                    output = folder / name
                    rel = str(output.relative_to(run.path))
                    model_payload = dict(data, role=role, role_memory=memories[role], role_skill=role_skills[role])
                    if role == 'writer':
                        model_payload['writing_skill'] = skill
                    def generate():
                        if input_snapshot(root, config(root)) != frozen['snapshot']:
                            raise AgentError('Team inputs changed during execution; start a new run')
                        value = run.call(stage, model_payload, settings[role],
                                         system_prompt=ROLE_PROMPTS[role] + '\nInstalled role procedure:\n' + role_skills[role]['instructions'])
                        write_json(output, value)
                    run.stage(f'team-{index}-{name}', [model_payload, settings[role]], generate, [rel])
                    return read_json(output)
                plan = model_json('figure-plan.json', 'peer-figure-plan', 'figures', context)
                issues = validate_plan(plan, evidence)
                if any(i['severity'] == 'error' for i in issues):
                    write_json(folder / 'checks.json', issues)
                    raise AgentError('Figure peer plan rejected; inspect team round checks.json')
                draft = model_json('draft.json', 'draft' if prior is None else 'revise', 'writer',
                                   dict(context, figure_plan=plan, **({'draft': prior} if prior else {})))
                args = (evidence, bibliography_keys(root, c), p.get('forbidden_claim_phrases', []),
                        p.get('strict_numeric_bindings', False))
                claims, draft_issues = (validate_revision(prior, draft, *args) if prior else validate_draft(draft, *args))
                write_json(folder / 'claims.json', claims)
                from .paper_contract import build_contract
                paper_contract = build_contract(draft, evidence, plan)
                write_json(folder / 'paper-contract.json', paper_contract)
                issues += paper_contract['issues']
                unit_issues = check_manuscript(draft, evidence)
                for issue in unit_issues:
                    for section_index, section in enumerate(draft['sections']):
                        if issue['message'].startswith(f'sections/{section_index},') and protected_heading(section['heading']):
                            issue['severity'] = 'manual'
                            issue['message'] += ' Protected section: researcher decision required.'
                issues += draft_issues + unit_issues
                artifacts = folder / 'artifacts'
                def build():
                    render.render(artifacts, c, evidence, draft, root, panel_plan=plan)
                    render.compile_pdf(artifacts, c['budget'].get('compile_timeout_seconds', 120),
                                       c['budget'].get('compile_attempts', 1))
                    write_json(artifacts / 'checks.json', render.pdf_checks(artifacts, c['template'].get('total_page_limit')))
                run.stage(f'team-{index}-build', [plan, draft, report['snapshot']], build,
                          lambda: [str(x.relative_to(run.path)) for x in artifacts.rglob('*') if x.is_file()])
                pdf_checks = read_json(artifacts / 'checks.json')
                issues += pdf_checks['issues']
                artifact_files = _hash_files(folder, exclude={'result.json', 'signoffs.json', 'checks.json'}, exclude_signoffs=True)
                # Signatures bind draft, evidence snapshot and rendered assets, not just prose.
                artifact_hash = digest({'files': artifact_files, 'snapshot': report['snapshot'], 'checks': issues})
                write_json(folder / 'checks.json', issues)
                signoffs = {}
                for role in ROLES:
                    vote = model_json(f'{role}-signoff.json', 'peer-signoff', role,
                                      dict(payload, draft=draft, figure_plan=plan, paper_contract=paper_contract, checks=issues,
                                           artifact_hash=artifact_hash,
                                           review_scope='Text, figure specification and deterministic PDF checks only; no visual image review.'))
                    signoffs[role] = dict(validate_signoff(vote, evidence), artifact_hash=artifact_hash)
                result = decision(signoffs, artifact_hash)
                # Every peer can block. Mechanical failures and unreviewed manual work cannot be voted away.
                actionable = [i for i in issues if i['severity'] in ('error', 'warning')]
                manual = [i for i in issues if i['severity'] == 'manual']
                if actionable:
                    result['status'] = 'revise' if result['status'] != 'needs_researcher' else result['status']
                elif manual or draft.get('questions') or plan.get('questions'):
                    result['status'] = 'needs_researcher' if result['status'] == 'accepted' else result['status']
                result['findings'] += [dict(i, role='deterministic_checks') for i in issues]
                write_json(folder / 'signoffs.json', signoffs)
                result.update(round=index, run_id=run.id, artifact_hash=artifact_hash,
                              pdf=str(artifacts / 'paper.pdf'), scientific_validation=False,
                              visual_review_performed=False,
                              artifact_files=artifact_files,
                              files=_hash_files(folder, exclude={'result.json'}))
                if input_snapshot(root, config(root)) != frozen['snapshot']:
                    raise AgentError('Team inputs changed during execution; start a new run')
                write_json(saved, result)
                run.state.setdefault('team_results', {})[str(index)] = digest(saved.read_bytes())
                run.save()
                final = result
                if result['status'] != 'revise':
                    break
                feedback, prior = result['findings'], draft
            if input_snapshot(root, config(root)) != frozen['snapshot']:
                raise AgentError('Team inputs changed during execution; start a new run')
            status = 'blocked' if final['status'] == 'revise' else final['status']
            run.state['status'] = status; run.save()
            return dict(final, status=status, model_calls=len(run.state['calls']),
                        output=str(run.path), resume=f'paperagent team {root} --run-id {run.id} --rounds {rounds}' + (' --live' if live else ''))
        except BaseException:
            run.state['status'] = 'blocked'; run.save()
            raise


def _hash_files(folder, exclude=(), exclude_signoffs=False):
    return {str(p.relative_to(folder)): digest(p.read_bytes())
            for p in sorted(folder.rglob('*')) if p.is_file() and p.name not in exclude
            and not (exclude_signoffs and p.name.endswith('-signoff.json'))}


def _verify_files(folder, files):
    for name, expected in files.items():
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()) or not path.is_file() or digest(path.read_bytes()) != expected:
            raise AgentError('Saved team artifact changed; refusing stale signoffs')
