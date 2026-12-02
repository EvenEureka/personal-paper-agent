"""Bounded, read-only discovery and transactional explicit evidence selection."""
import csv
import math
from pathlib import Path
from .core import AgentError, config, digest, inspect_project, local, pointer, read_json, write_json

MAX_BYTES = 10_000_000
MAX_FIELDS = 1000
MAX_DEPTH = 50


def load_source(root, source):
    path = local(root, source)
    if path.suffix not in ('.json', '.csv'):
        raise AgentError('Scan supports JSON and CSV result files')
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise AgentError('Source must be a file no larger than 10 MB')
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES:
        raise AgentError('Source exceeds 10 MB')
    import json
    import io
    if path.suffix == '.json':
        def unique_pairs(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise AgentError('Duplicate JSON keys are ambiguous; fix the source first')
                result[key] = value
            return result
        try:
            data = json.loads(raw, object_pairs_hook=unique_pairs)
        except RecursionError:
            raise AgentError('Result nesting exceeds parser limit') from None
    else:
        reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise AgentError('CSV needs unique column names')
        data = list(reader)
        if any(None in row or any(v is None for v in row.values()) for row in data):
            raise AgentError('CSV rows must match the header width')
    return data, digest(raw)


def scan(root, source):
    data, fingerprint = load_source(root, source)
    candidates = []
    truncated = False
    def visit(value, locator='', depth=0):
        nonlocal truncated
        if depth > MAX_DEPTH:
            raise AgentError('Result nesting exceeds scan limit')
        if len(candidates) >= MAX_FIELDS:
            truncated = True
            return
        if isinstance(value, dict):
            for key, child in value.items():
                visit(child, locator + '/' + str(key).replace('~', '~0').replace('/', '~1'), depth+1)
                if truncated: break
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, locator + '/' + str(index), depth+1)
                if truncated: break
        elif not isinstance(value, bool) and value is not None:
            try:
                numeric = float(value)
            except (TypeError, ValueError):
                return
            if math.isfinite(numeric):
                candidates.append({'id': 'm_' + digest([source, locator])[:12],
                                   'pointer': locator, 'value': numeric})
    visit(data)
    return {'source': source, 'source_sha256': fingerprint, 'candidates': candidates,
            'truncated': truncated, 'applied': False,
            'note': 'Numeric fields may be seeds, counts or hyperparameters. Select only intended observations; units and scope are not inferred.'}


def import_evidence(root, source, selections, *, unit, dataset, condition, metric=None, expected_sha256=None):
    c = config(root)
    data, fingerprint = load_source(root, source)
    if expected_sha256 and fingerprint != expected_sha256:
        raise AgentError('Source changed since scan; scan again before importing')
    if not selections or len(set(selections)) != len(selections):
        raise AgentError('Select one or more unique JSON pointers')
    existing = {(m['source'], m['pointer']) for m in c['project']['metrics']}
    added = []
    for locator in selections:
        if (source, locator) in existing:
            raise AgentError('Source field already mapped; existing evidence was not changed')
        try:
            value = pointer(data, locator)
            if isinstance(value, bool) or not math.isfinite(float(value)):
                raise ValueError()
        except (KeyError, IndexError, TypeError, ValueError):
            raise AgentError('Selected pointer is not a finite numeric field: ' + locator) from None
        eid = 'm_' + digest([source, locator])[:12]
        name = metric or locator.rsplit('/', 1)[-1].replace('~1', '/').replace('~0', '~') or 'value'
        c['project']['metrics'].append({'id': eid, 'source': source, 'pointer': locator,
            'unit': unit, 'dataset': dataset, 'condition': condition, 'metric': name,
            'label': condition + ' / ' + name, 'group': name, 'scale': 1, 'decimals': 3,
            'caveat': 'Imported field; sample size, split and statistical interpretation require researcher verification.'})
        added.append(eid)
    report = inspect_project(Path(root), c)
    errors = [i for i in report['issues'] if i['severity'] == 'error']
    if errors:
        raise AgentError('Import conflict; configuration unchanged: ' + str(errors))
    # Reject edits that happened while we parsed and validated the mapping.
    if digest(local(root, source).read_bytes()) != fingerprint:
        raise AgentError('Source changed during import; configuration unchanged')
    write_json(Path(root) / 'paperagent.json', c)
    return {'added': added, 'source_sha256': fingerprint, 'evidence_count': len(c['project']['metrics']),
            'next': 'paperagent inspect; paperagent doctor; paperagent run'}
