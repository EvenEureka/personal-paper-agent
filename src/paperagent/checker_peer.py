"""Independent peer checks and unanimous, artifact-specific acceptance.

These lexical checks flag omissions; they do not establish semantic validity,
scientific correctness, complete claim coverage, or conference readiness.
"""
from __future__ import annotations

import re
from .core import AgentError, TOKEN

ROLES = frozenset({'figures', 'writer', 'checker'})
VERDICTS = frozenset({'accept', 'revise', 'researcher'})
SEVERITIES = frozenset({'error', 'warning', 'manual'})


def _unit_present(unit, context):
    text = context.casefold()
    # Token names are not visible prose and cannot themselves supply units.
    text = TOKEN.sub('', text)
    unit = unit.casefold().strip()
    if unit in ('percent', 'percentage', '%'):
        # Percentage points are not the unit of an absolute percentage.
        without_points = re.sub(r'percentage\s+points?|percent\s+points?', '', text)
        return bool(re.search(r'%|\bpercent(?:age)?\b', without_points))
    if unit in ('percentage points', 'percentage point', 'pp'):
        return bool(re.search(r'\b(?:percentage|percent)\s+points?\b|\bpp\b', text))
    if unit == 'usd per question':
        currency = bool(re.search(r'\busd\b|\bdollars?\b|\$', text))
        denominator = bool(re.search(r'\bper[ -]question\b|/\s*question\b', text))
        return currency and denominator
    if unit in ('usd', 'dollars', 'dollar'):
        return bool(re.search(r'\busd\b|\bdollars?\b|\$', text))
    if unit == 'f1 points':
        return bool(re.search(r'\bf1\b', text) and re.search(r'\bpoints?\b', text))
    if unit in ('k', 'kelvin'):
        return bool(re.search(r'\bkelvin\b|(?<!\w)k(?!\w)', text))
    if unit in ('ratio', 'proportion'):
        return bool(re.search(r'\b(?:ratio|proportion)\b', text))
    if unit in ('supporting sentences', 'support sentences'):
        return bool(re.search(r'\bsupport(?:ing)?[ -]sentences?\b', text))
    return bool(unit and re.search(r'(?<!\w)' + re.escape(unit) + r'(?!\w)', text))


def check_manuscript(draft, evidence):
    """Flag missing local units for bound values in abstract/body.

    Core draft/evidence validation remains the caller's responsibility. Units
    must occur in the same sentence and within 240 characters of a binding.
    Headings, figure axes, other sentences and token IDs do not count. This
    deliberately conservative lexical policy may request unnecessary edits.
    It checks interval endpoints too, with one issue per evidence ID/sentence.
    """
    byid = {e['id']: e for e in evidence}
    texts = [('abstract', draft['abstract'])]
    texts.extend((f'sections/{i}', section['text'])
                 for i, section in enumerate(draft['sections']))
    issues = []
    for location, text in texts:
        for sentence_index, sentence in enumerate(re.split(r'(?<=[.!?])\s+|\n+', text)):
            missing = set()
            for match in TOKEN.finditer(sentence):
                eid = match.group(1).split(':', 1)[0]
                if eid not in byid:
                    # Core catches unknown references; never invent their units.
                    continue
                unit = byid[eid].get('unit', '')
                if unit in ('unknown', '', None):
                    continue
                context = sentence[max(0, match.start()-240):match.end()+240]
                if not _unit_present(unit, context):
                    missing.add(eid)
            for eid in sorted(missing):
                issues.append({'severity': 'warning', 'code': 'missing_local_unit',
                    'message': f'{location}, sentence {sentence_index + 1}: spell out unit '
                               f'{byid[eid]["unit"]!r} locally for {eid}; this is a lexical check.',
                    'evidence_ids': [eid]})
    return issues


def _validate_signoff(value, known_ids=None):
    if not isinstance(value, dict) or set(value) != {'verdict', 'summary', 'findings'}:
        raise AgentError('Peer signoff requires exactly verdict, summary and findings')
    if not isinstance(value['verdict'], str) or value['verdict'] not in VERDICTS:
        raise AgentError('Invalid peer verdict')
    if not isinstance(value['summary'], str) or not value['summary'].strip() or len(value['summary']) > 10000:
        raise AgentError('Peer summary must be nonempty and bounded')
    if not isinstance(value['findings'], list) or len(value['findings']) > 100:
        raise AgentError('Peer findings must be a bounded list')
    for finding in value['findings']:
        if not isinstance(finding, dict) or set(finding) != {'severity', 'message', 'evidence_ids'}:
            raise AgentError('Malformed peer finding')
        if not isinstance(finding['severity'], str) or finding['severity'] not in SEVERITIES:
            raise AgentError('Invalid peer finding severity')
        if not isinstance(finding['message'], str) or not finding['message'].strip() or len(finding['message']) > 10000:
            raise AgentError('Peer finding message must be nonempty and bounded')
        ids = finding['evidence_ids']
        if not isinstance(ids, list) or len(ids) > 1000 or any(not isinstance(eid, str) for eid in ids):
            raise AgentError('Peer finding evidence_ids must be a bounded string list')
        if len(ids) != len(set(ids)):
            raise AgentError('Duplicate evidence IDs in peer finding')
        if known_ids is not None and set(ids) - known_ids:
            raise AgentError('Unknown evidence IDs in peer finding')
    severities = {finding['severity'] for finding in value['findings']}
    if value['verdict'] == 'accept' and severities:
        raise AgentError('A peer cannot accept with unresolved findings')
    if 'manual' in severities and value['verdict'] != 'researcher':
        raise AgentError('Manual findings require a researcher verdict')
    if value['verdict'] == 'revise' and not severities.intersection({'error', 'warning'}):
        raise AgentError('A revise verdict needs an actionable finding')
    if value['verdict'] == 'researcher' and 'manual' not in severities:
        raise AgentError('A researcher verdict needs a manual finding')
    return value


def validate_signoff(value, evidence):
    """Validate model JSON before the scheduler attaches its artifact hash."""
    return _validate_signoff(value, {e['id'] for e in evidence})


def decision(signoffs, artifact_hash):
    """No role outranks another; all three must accept the same artifact.

    The scheduler supplies the hash, not a model. Evidence IDs must already have
    passed validate_signoff against the frozen evidence. This function validates
    structure and consistency again, but has no evidence set to recheck IDs.
    """
    if not isinstance(artifact_hash, str) or not re.fullmatch(r'[0-9a-f]{64}', artifact_hash):
        raise AgentError('A peer decision requires a SHA256 artifact hash')
    if not isinstance(signoffs, dict) or set(signoffs) != ROLES:
        raise AgentError('Peer decision requires exactly figures, writer and checker')
    findings = []
    verdicts = {}
    for role in sorted(ROLES):
        value = signoffs[role]
        if not isinstance(value, dict) or set(value) != {'artifact_hash', 'verdict', 'summary', 'findings'}:
            raise AgentError('Malformed artifact-specific peer signoff')
        if value['artifact_hash'] != artifact_hash:
            raise AgentError('Peer signoff is stale or belongs to another artifact')
        body = {key: value[key] for key in ('verdict', 'summary', 'findings')}
        _validate_signoff(body)
        verdicts[role] = body['verdict']
        findings.extend(dict(finding, role=role) for finding in body['findings'])
    status = ('needs_researcher' if 'researcher' in verdicts.values() else
              'revise' if 'revise' in verdicts.values() else 'accepted')
    return {'status': status, 'artifact_hash': artifact_hash,
            'verdicts': verdicts, 'findings': findings}
