"""Read-only provenance queries over saved artifacts, even after inputs change."""
from pathlib import Path
from .core import AgentError, config, digest, local, read_json


def saved_run(root, run_id=None):
    root = Path(root).resolve()
    latest = root / '.paperagent/latest'
    if run_id is None:
        if not latest.exists():
            raise AgentError('No saved run. Start with paperagent run PROJECT')
        run_id = latest.read_text().strip()
    if not run_id or '/' in run_id or '\\' in run_id or '..' in run_id:
        raise AgentError('Invalid run ID')
    folder = root / '.paperagent/runs' / run_id
    state = read_json(folder / 'run.json')
    revision = state.get('active_revision', 0)
    content = folder / f'revisions/{revision:03d}' if revision else folder
    parent = None
    for index in range(revision + 1):
        stage = state['stages'].get(f'revision-{index:03d}' if index else 'draft', {})
        if stage.get('status') != 'done' or not stage.get('outputs'):
            raise AgentError('Draft is incomplete; resume before tracing it')
        for name, expected in stage['outputs'].items():
            path = (folder / name).resolve()
            if not path.is_relative_to(folder) or not path.is_file() or digest(path.read_bytes()) != expected:
                raise AgentError('Saved draft/claim artifacts changed; cannot trust provenance')
        version = folder / f'revisions/{index:03d}' if index else folder
        draft = read_json(version / 'draft.json')
        if index and draft.get('parent_hash') != digest(parent):
            raise AgentError('Revision lineage changed')
        parent = draft
    evpath = folder / 'evidence.json'
    expected = state['stages'].get('inspect', {}).get('outputs', {}).get('evidence.json')
    if not expected or digest(evpath.read_bytes()) != expected:
        raise AgentError('Saved evidence changed; cannot trust provenance')
    return root, folder, state, content, parent, read_json(evpath)['evidence']


def impact(root, run_id=None):
    root, folder, state, content, draft, evidence = saved_run(root, run_id)
    c = config(root)
    old = draft['snapshot']['sources']
    current_names = {m['source'] for m in c['project'].get('metrics', [])}
    current_names.update(c['project'].get('context', []))
    if c['project'].get('bibliography'):
        current_names.add(c['project']['bibliography'])
    changes = []
    for name in sorted(set(old) | current_names):
        try:
            path = local(root, name)
            new = digest(path.read_bytes()) if name in current_names and path.is_file() else None
        except (AgentError, OSError):
            new = None
        if old.get(name) != new:
            changes.append({'source': name, 'previous_sha256': old.get(name), 'current_sha256': new,
                            'kind': 'removed_or_missing' if new is None else 'added' if name not in old else 'modified'})
    changed = {x['source'] for x in changes}
    config_changed = draft['snapshot']['config'] != digest({k:v for k,v in c.items() if k not in ('budget','collaboration')})
    linked_ids = {e['id'] for e in evidence if e['source_path'] in changed}
    # A context or bibliography change can affect unbound prose as well as linked claims.
    metric_sources = {e['source_path'] for e in evidence}
    global_change = config_changed or bool(changed - metric_sources)
    affected = {e['id'] for e in evidence} if global_change else linked_ids
    claims = read_json(content / 'claims.json')
    stale_claims = [claim for claim in claims if global_change or set(claim['evidence_ids']) & affected]
    return {'run_id': state['id'], 'active_revision': state.get('active_revision', 0),
            'status': 'stale' if changes or config_changed else 'up_to_date',
            'config_changed': config_changed, 'changed_sources': changes,
            'affected_evidence_ids': sorted(affected),
            'affected_claims': [{'id': x['id'], 'location': x['location'], 'text': x['text']} for x in stale_claims],
            'whole_draft_review_required': global_change,
            'granularity': 'conservative file-level; not field-level recomputation',
            'next': 'paperagent run PROJECT to create a new run' if changes or config_changed else 'No input change detected',
            'scientific_validation': False}


def trace(root, evidence_id=None, run_id=None):
    root, folder, state, content, draft, evidence = saved_run(root, run_id)
    claims = read_json(content / 'claims.json')
    selected = [e for e in evidence if evidence_id is None or e['id'] == evidence_id]
    if evidence_id and not selected:
        raise AgentError('Evidence ID not found in this saved run')
    plan_path = folder / 'artifacts/figure-plan.json'
    plan = []
    expected = state['stages'].get('render', {}).get('outputs', {}).get('artifacts/figure-plan.json')
    if plan_path.exists() and expected and digest(plan_path.read_bytes()) == expected:
        plan = read_json(plan_path)
    records = []
    for e in selected:
        usages = [x for x in claims if e['id'] in x['evidence_ids']]
        records.append({'evidence': e, 'claims': usages,
                        'generated_assets': [{'figure': 'figures/' + p['name'] + '.pdf',
                                              'table': p['name'] + '-table.tex'}
                                             for p in plan if e['id'] in p['evidence_ids']],
                        'coverage': 'linked_in_prose' if usages else 'not_linked_in_prose'})
    return {'run_id': state['id'], 'active_revision': state.get('active_revision', 0),
            'input_status': impact(root, run_id)['status'], 'records': records,
            'claim_scope': 'Only explicit evidence-token sentences are indexed; this is not a complete semantic claim ledger',
            'scientific_validation': False}


def questions(root, run_id=None):
    _, folder, state, content, draft, _ = saved_run(root, run_id)
    entries = []
    for question in draft['content'].get('questions', []):
        entries.append({'kind': 'draft_question', 'message': question, 'evidence_ids': []})
    review = content / 'review.json'
    index = state.get('active_revision', 0)
    review_stage = state['stages'].get(f'review-{index:03d}' if index else 'review', {})
    expected = review_stage.get('outputs', {}).get(str(review.relative_to(folder)))
    if review.exists():
        if not expected or digest(review.read_bytes()) != expected:
            raise AgentError('Saved review changed; cannot trust researcher questions')
        data = read_json(review)
        if data.get('draft_hash') != digest(draft):
            raise AgentError('Review belongs to a different draft')
        entries.extend({'kind': 'review_' + f['severity'], 'message': f['message'],
                        'evidence_ids': f.get('evidence_ids', [])} for f in data['findings'])
    for entry in entries:
        entry['id'] = 'q_' + digest(entry)[:12]
    return {'run_id': state['id'], 'active_revision': index, 'items': entries,
            'input_status': impact(root, run_id)['status'],
            'next': 'Use paperagent answer with an item ID to record researcher context'}


def answer(root, question_id, text):
    from .core import write_json
    if not text.strip():
        raise AgentError('Researcher answer cannot be empty')
    listing = questions(root)
    if listing['input_status'] != 'up_to_date':
        changes = impact(root)
        current = config(root)
        original_config_hash = saved_run(root)[4]['snapshot']['config']
        stripped = {k:v for k,v in current.items() if k not in ('budget','collaboration')}
        import copy
        stripped = copy.deepcopy(stripped)
        stripped['project']['context'] = [n for n in stripped['project'].get('context', []) if n != 'paperagent-researcher-notes.json']
        only_notes = all(x['source'] == 'paperagent-researcher-notes.json' for x in changes['changed_sources'])
        config_ok = not changes['config_changed'] or digest(stripped) == original_config_hash
        if not only_notes or not config_ok:
            raise AgentError('Inputs changed; regenerate the draft before answering its questions')
    item = next((item for item in listing['items'] if item['id'] == question_id), None)
    if item is None:
        raise AgentError('Question ID not found in the current draft')
    root = Path(root).resolve()
    c = config(root)
    name = 'paperagent-researcher-notes.json'
    path = local(root, name)
    notes = read_json(path) if path.exists() else {'format': 'paperagent-researcher-notes-v1', 'answers': []}
    if notes.get('format') != 'paperagent-researcher-notes-v1' or not isinstance(notes.get('answers'), list):
        raise AgentError('Researcher notes filename is occupied by another file; not overwritten')
    notes['answers'].append({'run_id': listing['run_id'], 'active_revision': listing['active_revision'],
                             'question': item, 'answer': text.strip(),
                             'status': 'researcher_supplied_not_independently_verified'})
    context = c['project'].setdefault('context', [])
    if name not in context:
        context.append(name)
    write_json(path, notes)
    write_json(root / 'paperagent.json', c)
    return {'recorded': question_id, 'context': name, 'resolved': False,
            'next': 'paperagent run PROJECT; the new context invalidates the previous draft'}
