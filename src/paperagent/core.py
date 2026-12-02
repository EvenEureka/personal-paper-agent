from __future__ import annotations
import csv
import hashlib
import json
import math
import os
import re
from pathlib import Path


class AgentError(Exception):
    pass


def digest(data):
    if not isinstance(data, bytes):
        data = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    tmp.replace(path)


def local(root, relative):
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if Path(relative).is_absolute() or not path.is_relative_to(root):
        raise AgentError(f'Path must stay inside project: {relative}')
    if any(p.startswith('.') for p in Path(relative).parts) or path.name in ('credentials.json', 'id_rsa'):
        raise AgentError(f'Hidden or credential file is not an input: {relative}')
    return path


def config(root):
    c = read_json(Path(root) / 'paperagent.json')
    if c.get('version') != 1:
        raise AgentError('Unsupported configuration version')
    if c['template']['name'] != 'neurips2026':
        raise AgentError('Only neurips2026 is supported')
    if c['template'].get('mode', 'preprint') not in ('preprint', 'anonymous'):
        raise AgentError('template.mode must be preprint or anonymous')
    for key in ('max_calls','max_tokens','max_input_bytes','compile_timeout_seconds'):
        value=c['budget'].get(key, 1)
        if not isinstance(value,int) or isinstance(value,bool) or value < 1:
            raise AgentError(f'budget.{key} must be a positive integer')
    for key,low,high in [('max_retries',0,3),('compile_attempts',1,3),('max_revisions',0,5)]:
        value=c['budget'].get(key,low)
        if not isinstance(value,int) or not low <= value <= high:
            raise AgentError(f'budget.{key} must be between {low} and {high}')
    phrases=c['project'].get('forbidden_claim_phrases',[])
    if not isinstance(phrases,list) or any(not isinstance(p,str) or not p.strip() for p in phrases):
        raise AgentError('project.forbidden_claim_phrases must be nonempty strings')
    for metric in c['project'].get('metrics',[]):
        if not isinstance(metric.get('decimals',3),int) or not 0 <= metric.get('decimals',3) <= 8:
            raise AgentError('Metric decimals must be an integer between zero and eight')
    return c


def input_snapshot(root, c):
    paths = {m['source'] for m in c['project'].get('metrics', [])}
    paths.update(c['project'].get('context', []))
    if c['project'].get('bibliography'):
        paths.add(c['project']['bibliography'])
    sources = {}
    for name in sorted(paths):
        p = local(root, name)
        if not p.is_file():
            raise AgentError(f'Missing evidence input: {name}')
        if p.stat().st_size > 10_000_000:
            raise AgentError(f'Input exceeds 10 MB: {name}')
        sources[name] = digest(p.read_bytes())
    return {'config': digest({k:v for k,v in c.items() if k not in ('budget','collaboration')}), 'sources': sources}


def pointer(data, ptr):
    if ptr == '':
        return data
    if not ptr.startswith('/'):
        raise AgentError(f'Expected JSON pointer: {ptr}')
    for part in ptr[1:].split('/'):
        part = part.replace('~1', '/').replace('~0', '~')
        data = data[int(part)] if isinstance(data, list) else data[part]
    return data


def inspect_project(root, c):
    snap = input_snapshot(root, c)
    evidence, issues, seen = [], [], set()
    for spec in c['project'].get('metrics', []):
        eid = spec['id']
        if not re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_-]*', eid) or eid in seen:
            raise AgentError(f'Invalid or duplicate evidence ID: {eid}')
        seen.add(eid)
        p = local(root, spec['source'])
        if p.suffix == '.json':
            data = read_json(p)
        elif p.suffix == '.csv':
            with p.open(newline='') as f:
                data = list(csv.DictReader(f))
        else:
            raise AgentError('Numeric evidence must come from JSON or CSV')
        try:
            v = pointer(data, spec['pointer'])
            if isinstance(v, bool):
                raise ValueError('boolean is not a measurement')
            v = float(v)
            scale = float(spec.get('scale', 1))
            v *= scale
            if not math.isfinite(v):
                raise ValueError('nonfinite value')
            ci = [float(pointer(data, x)) * scale for x in spec.get('ci', [])]
            if ci and (len(ci) != 2 or not ci[0] <= v <= ci[1]):
                raise ValueError('invalid confidence interval')
        except (KeyError, IndexError, ValueError, TypeError) as e:
            raise AgentError(f'{eid}: invalid field {spec["source"]}#{spec["pointer"]}: {e}') from e
        row = dict(spec, value=v, confidence_interval=ci or 'unknown',
                   source_path=spec['source'], file_hash=snap['sources'][spec['source']],
                   kind='reported_aggregate', locator=spec['pointer'])
        for k in ('dataset', 'metric', 'split', 'sample_size', 'unit', 'aggregation', 'caveat'):
            row.setdefault(k, 'unknown')
        evidence.append(row)
    byid = {e['id']: e for e in evidence}
    for rule in c['project'].get('identities', []):
        lhs = sum(byid[k]['value'] * w for k, w in rule['terms'].items())
        if not math.isclose(lhs, rule.get('equals', 0), abs_tol=rule.get('tolerance', 1e-8)):
            issues.append({'severity': 'error', 'code': 'identity', 'message': rule['name']})
    keys = {}
    for e in evidence:
        key = tuple(str(e.get(k, 'unknown')) for k in ('dataset', 'metric', 'split', 'condition', 'regime'))
        if key in keys and keys[key]['value'] != e['value']:
            issues.append({'severity': 'error', 'code': 'conflicting_results',
                           'message': f'{keys[key]["id"]} conflicts with {e["id"]}; select a regime or resolve explicitly'})
        keys[key] = e
    if not evidence:
        issues.append({'severity': 'error', 'code': 'no_evidence', 'message': 'Configure project.metrics'})
    if not c['project'].get('methods'):
        issues.append({'severity': 'manual', 'code': 'methods', 'message': 'Researcher must supply methods'})
    return {'snapshot': snap, 'evidence': evidence, 'issues': issues}


TOKEN = re.compile(r'\{\{([A-Za-z][\w-]*(?::(?:lo|hi))?)\}\}')
CITE = re.compile(r'\[@([\w:.-]+(?:\s*;\s*@[\w:.-]+)*)\]')

def citation_keys(text):
    return [key for group in CITE.findall(text) for key in re.split(r'\s*;\s*@', group)]


def escape(text):
    mapping = {'−': r'\ensuremath{-}', '\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#',
               '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}'}
    return ''.join(mapping.get(ch, ch) for ch in str(text))


def binding_value(e, field='value'):
    if field=='value':
        return e['value']
    interval=e['confidence_interval']
    if interval=='unknown':
        raise AgentError(f'No confidence interval for {e["id"]}')
    return interval[0 if field=='lo' else 1]


def number(e, field='value'):
    return f'{binding_value(e,field):.{int(e.get("decimals", 3))}f}'


def bibliography_keys(root, c):
    name = c['project'].get('bibliography')
    if not name:
        return set()
    return set(re.findall(r'@\w+\s*\{\s*([^,\s]+)', local(root, name).read_text()))


def validate_draft(draft, evidence, bibkeys, forbidden_phrases=(), strict_numbers=False):
    byid = {e['id']: e for e in evidence}
    if not isinstance(draft,dict) or not isinstance(draft.get('abstract'), str) or not isinstance(draft.get('sections'),list) or not draft['sections']:
        raise AgentError('Draft must contain abstract and nonempty sections')
    claims, issues = [], []
    texts = [('abstract', draft['abstract'])]
    for i, section in enumerate(draft['sections']):
        if not isinstance(section,dict) or not isinstance(section.get('heading'), str) or not isinstance(section.get('text'), str):
            raise AgentError('Each section needs heading and text strings')
        texts.append((f'sections/{i}', section['text']))
    for location, text in texts:
        refs = TOKEN.findall(text)
        ids = [ref.split(':')[0] for ref in refs]
        unknown = set(ids) - byid.keys()
        if unknown:
            raise AgentError(f'Unknown evidence IDs: {sorted(unknown)}')
        for ref in refs:
            eid, _, field=ref.partition(':')
            binding_value(byid[eid],field or 'value')
        for phrase in forbidden_phrases:
            if phrase.casefold() in text.casefold():
                raise AgentError(f'Draft violates project claim constraint in {location}: {phrase}')
        for token in re.findall(r'\[@[^\]]*\]', text):
            if not CITE.fullmatch(token):
                raise AgentError(f'Malformed citation token in {location}')
        missing = set(citation_keys(text)) - bibkeys
        if missing:
            raise AgentError(f'Unresolved citations: {sorted(missing)}')
        # Every numeric expression outside bindings needs review; no semantic proof is claimed.
        bare = TOKEN.sub('', CITE.sub('', text))
        if strict_numbers and re.search(r'\d',re.sub(r'\b[A-Za-z][A-Za-z0-9_.-]*\b','',bare)):
            raise AgentError(f'Unbound numerical expression in {location}; use evidence tokens including :lo/:hi')
        if re.search(r'\d', bare):
            issues.append({'severity': 'manual', 'code': 'unbound_number', 'message': location})
        if 'TODO' in text or 'unknown' in text:
            issues.append({'severity': 'manual', 'code': 'missing_information', 'message': location})
        for sentence in re.split(r'(?<=[.!?])\s+', text):
            refs = TOKEN.findall(sentence)
            used = [ref.split(':')[0] for ref in refs]
            if used:
                claims.append({'id': 'claim-' + digest([location, sentence])[:12], 'text': sentence,
                               'evidence_ids': used, 'location': location,
                               'numbers': {ref: binding_value(byid[ref.split(':')[0]],ref.split(':')[1] if ':' in ref else 'value') for ref in refs},
                               'qualifiers': {eid: byid[eid]['caveat'] for eid in used},
                               'status': 'linked_not_semantically_verified'})
    return claims, issues
