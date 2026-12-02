"""Editorial revision guards and review validation, independent of model providers."""
from collections import Counter
import difflib
import json
import re
from .core import AgentError, TOKEN, CITE, citation_keys, validate_draft


def validate_review(review, evidence):
    if not isinstance(review, dict) or not isinstance(review.get('findings'), list) or not isinstance(review.get('summary'), str):
        raise AgentError('Review requires findings list and summary string')
    ids = {e['id'] for e in evidence}
    for finding in review['findings']:
        if not isinstance(finding, dict) or finding.get('severity') not in ('error', 'warning', 'manual'):
            raise AgentError('Malformed reviewer finding')
        if not isinstance(finding.get('message'), str) or not finding['message'].strip():
            raise AgentError('Reviewer finding needs a message')
        refs = finding.get('evidence_ids', [])
        if not isinstance(refs, list) or any(not isinstance(e, str) for e in refs) or set(refs) - ids:
            raise AgentError('Reviewer referenced invalid or unknown evidence')
    return review


def protected_heading(heading):
    return bool(re.search(r'method|design|limitation|伦理|方法|局限', heading, re.I))


def validate_revision(previous, candidate, evidence, bibkeys, forbidden_phrases=(), strict_numbers=False):
    """Reject detectable changes to facts. This does not prove semantic equivalence."""
    if not isinstance(candidate, dict):
        raise AgentError('Revision must be a draft object')
    claims, issues = validate_draft(candidate, evidence, bibkeys, forbidden_phrases, strict_numbers)
    before = previous['sections']; after = candidate['sections']
    if [s['heading'] for s in before] != [s['heading'] for s in after]:
        raise AgentError('Revision cannot change section structure')
    pairs = [('abstract', previous['abstract'], candidate['abstract'])]
    pairs += [(a['heading'], a['text'], b['text']) for a, b in zip(before, after)]
    for heading, old, new in pairs:
        if protected_heading(heading) and old != new:
            raise AgentError(f'Revision changed protected methods/limitations section: {heading}')
        if Counter(TOKEN.findall(old)) != Counter(TOKEN.findall(new)):
            raise AgentError(f'Revision changed evidence bindings in {heading}')
        if Counter(citation_keys(old)) != Counter(citation_keys(new)):
            raise AgentError(f'Revision changed citations in {heading}')
        numbers = lambda s: Counter(re.findall(r'\d+(?:\.\d+)?', TOKEN.sub('', CITE.sub('', s))))
        if numbers(old) != numbers(new):
            raise AgentError(f'Revision changed unbound numbers in {heading}')
    questions = candidate.get('questions', [])
    if not isinstance(questions, list) or any(not isinstance(q, str) for q in questions):
        raise AgentError('Revision questions must be strings')
    if not set(previous.get('questions', [])) <= set(questions):
        raise AgentError('Revision removed unresolved researcher questions')
    return claims, issues


def revision_diff(previous, candidate):
    return ''.join(difflib.unified_diff(
        json.dumps(previous, indent=2, ensure_ascii=False).splitlines(keepends=True),
        json.dumps(candidate, indent=2, ensure_ascii=False).splitlines(keepends=True),
        fromfile='previous-draft.json', tofile='revised-draft.json'))
