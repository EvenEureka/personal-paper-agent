"""Deterministic binding contract between prose, evidence and planned figures.

A contract records explicit links, not semantic entailment. Unbound prose,
causal statements and literature support remain outside its coverage.
"""
from __future__ import annotations

import re

from .core import AgentError, TOKEN, binding_value, digest
from .figure_peer import validate_plan


def _issue(severity, code, message, ids):
    return {'severity': severity, 'code': code, 'message': message,
            'evidence_ids': sorted(set(ids))}


def build_contract(draft, evidence, plan):
    """Build a serializable contract without reading files or invoking models.

    Evidence must be normalized inspect_project output. Source hashes are
    recorded, not re-read from disk here: the caller must verify its input
    snapshot. Figure links refer to planned panel IDs, not verified pixels.
    Invalid figure coverage or unknown manuscript IDs fail closed. Missing
    provenance and omitted prose coverage are returned as explicit issues.
    """
    plan_issues = validate_plan(plan, evidence)
    if plan_issues:
        raise AgentError('Paper contract requires a valid figure plan: ' +
                         '; '.join(i['message'] for i in plan_issues))
    if not isinstance(draft, dict) or not isinstance(draft.get('abstract'), str) or not isinstance(draft.get('sections'), list):
        raise AgentError('Paper contract requires abstract and sections')
    texts = [('abstract', draft['abstract'])]
    for index, section in enumerate(draft['sections']):
        if not isinstance(section, dict) or not isinstance(section.get('text'), str) or not isinstance(section.get('heading'), str):
            raise AgentError('Paper contract requires section heading/text strings')
        texts.append((f'sections/{index}', section['text']))
    byid = {row['id']: row for row in evidence}
    figures = {eid: [f'figure-{index + 1}']
               for index, panel in enumerate(plan['panels']) for eid in panel['evidence_ids']}
    issues = []
    for eid, row in byid.items():
        source = row.get('source_path')
        locator = row.get('locator')
        source_hash = row.get('file_hash')
        # Root JSON pointers are valid; source paths must be project-relative.
        path_ok = (isinstance(source, str) and bool(source) and not source.startswith(('/', '\\'))
                   and not re.match(r'^[A-Za-z]:', source)
                   and '..' not in source.replace('\\', '/').split('/'))
        locator_ok = isinstance(locator, str) and (locator == '' or locator.startswith('/'))
        hash_ok = isinstance(source_hash, str) and bool(re.fullmatch(r'[0-9a-f]{64}', source_hash))
        if not (path_ok and locator_ok and hash_ok):
            issues.append(_issue('error', 'contract_source_provenance',
                f'{eid}: expected project-relative source_path, JSON/CSV locator and SHA256 file_hash.', [eid]))
    claims, used = [], set()
    for location, text in texts:
        for sentence_index, sentence in enumerate(re.split(r'(?<=[.!?])\s+', text)):
            bindings = list(dict.fromkeys(TOKEN.findall(sentence)))
            if not bindings:
                continue
            ids = sorted({ref.split(':', 1)[0] for ref in bindings})
            unknown = set(ids) - byid.keys()
            if unknown:
                raise AgentError(f'Paper contract references unknown evidence IDs: {sorted(unknown)}')
            used.update(ids)
            source_refs = []
            for ref in bindings:
                eid, _, suffix = ref.partition(':')
                field = suffix or 'value'
                row = byid[eid]
                value = binding_value(row, field)
                pointer = row.get('locator')
                if field != 'value':
                    pointers = row.get('ci')
                    if (not isinstance(pointers, list) or len(pointers) != 2 or
                            any(not isinstance(p, str) or not p.startswith('/') for p in pointers)):
                        pointer = None
                        issues.append(_issue('error', 'contract_interval_provenance',
                            f'{eid}: bound interval endpoint has no explicit source CI pointers.', [eid]))
                    else:
                        pointer = pointers[0 if field == 'lo' else 1]
                source_refs.append({'evidence_id': eid, 'binding': ref, 'field': field,
                                    'source_path': row.get('source_path'), 'locator': pointer,
                                    'file_hash': row.get('file_hash'), 'scale': row.get('scale', 1),
                                    'value': value, 'unit': row['unit']})
            claims.append({'id': 'claim-' + digest([location, sentence])[:12],
                           'location': location, 'sentence_index': sentence_index,
                           'text': sentence, 'evidence_ids': ids,
                           'figure_ids': sorted({fid for eid in ids for fid in figures[eid]}),
                           'source_refs': source_refs,
                           'status': 'linked_not_semantically_verified'})
    unmentioned = sorted(set(byid) - used)
    if unmentioned:
        issues.append(_issue('warning', 'contract_unmentioned_evidence',
            'These supplied evidence records appear in planned figures but are never bound in abstract/body; '
            'review coverage rather than forcing every number into prose.', unmentioned))
    contract = {
        'version': 1,
        'claims': claims,
        'coverage': {'used_evidence_ids': sorted(used), 'unmentioned_evidence_ids': unmentioned,
                     'scope': 'Explicit evidence bindings in abstract and body only; unbound semantic claims are not assessed.'},
        'issues': issues,
        'input_hashes': {'draft': digest(draft), 'evidence': digest(evidence), 'figure_plan': digest(plan)},
        'figure_link_status': 'planned_panel_links_not_visual_verification',
        'source_verification': 'Recorded input hashes only; caller must check current source files.',
    }
    contract['contract_hash'] = digest(contract)
    return contract
