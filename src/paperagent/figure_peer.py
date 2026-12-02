"""Figure specialist: bounded declarative plans, never model-authored plotting code."""
from __future__ import annotations

import json
import math
import re
import textwrap
from importlib.resources import files
from pathlib import Path

from .core import AgentError, digest, write_json

MAX_PANELS = 32
MAX_ROWS = 12
MAX_EVIDENCE = 256
SCOPE = ('group', 'unit', 'regime', 'metric', 'split')


def load_memory():
    """Read attributed, versioned reference data; no external scripts are loaded."""
    return json.loads(files('paperagent').joinpath('knowledge/figure_memory.json').read_text())


def _issue(code, message):
    return {'severity': 'error', 'code': code, 'message': message}


def _scope(row):
    return tuple(str(row.get(key, 'unknown')) for key in SCOPE)


def _evidence_issues(evidence):
    if not isinstance(evidence, list) or not 1 <= len(evidence) <= MAX_EVIDENCE:
        return [_issue('figure_evidence', f'Expected 1–{MAX_EVIDENCE} evidence records')]
    issues, ids = [], set()
    for row in evidence:
        if not isinstance(row, dict):
            issues.append(_issue('figure_evidence', 'Evidence must be an object'))
            continue
        eid = row.get('id')
        if not isinstance(eid, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,127}', eid) or eid in ids:
            issues.append(_issue('figure_evidence', 'Invalid or duplicate evidence ID'))
            continue
        ids.add(eid)
        value, ci = row.get('value'), row.get('confidence_interval', 'unknown')
        finite = lambda v: type(v) in (int, float) and math.isfinite(v)
        if not finite(value):
            issues.append(_issue('figure_value', f'{eid}: finite numeric value required'))
        elif ci != 'unknown' and (not isinstance(ci, list) or len(ci) != 2 or
                                 not all(finite(v) for v in ci) or not ci[0] <= value <= ci[1]):
            issues.append(_issue('figure_interval', f'{eid}: invalid reported interval'))
        if not isinstance(row.get('unit'), str) or not row['unit'].strip() or len(row['unit']) > 100:
            issues.append(_issue('figure_unit', f'{eid}: explicit bounded unit required'))
        if type(row.get('decimals', 3)) is not int or not 0 <= row.get('decimals', 3) <= 8:
            issues.append(_issue('figure_precision', f'{eid}: decimals must be from zero to eight'))
    return issues


def default_plan(evidence):
    errors = _evidence_issues(evidence)
    if errors:
        raise AgentError('; '.join(i['message'] for i in errors))
    groups = {}
    for row in evidence:
        groups.setdefault(_scope(row), []).append(row)
    panels = []
    for scope, rows in groups.items():
        for start in range(0, len(rows), MAX_ROWS):
            chunk = rows[start:start + MAX_ROWS]
            title = scope[0] if scope[0] != 'unknown' else scope[3]
            if title == 'unknown':
                title = 'Reported observations'
            if len(rows) > MAX_ROWS:
                title += f' — part {start // MAX_ROWS + 1}'
            panels.append({'title': title[:160], 'unit': scope[1],
                           'evidence_ids': [r['id'] for r in chunk],
                           'caption': 'Points are supplied aggregate estimates. Horizontal intervals are shown only when supplied; no uncertainty was recomputed.'})
    plan = {'panels': panels, 'questions': []}
    errors = validate_plan(plan, evidence)
    if errors:
        raise AgentError('; '.join(i['message'] for i in errors))
    return plan


def validate_plan(plan, evidence):
    """A peer can reject misleading scope/units/coverage before rendering."""
    issues = _evidence_issues(evidence)
    if issues:
        return issues
    if not isinstance(plan, dict) or set(plan) != {'panels', 'questions'}:
        return [_issue('figure_plan', 'Expected only panels and questions; executable code and paths are forbidden')]
    panels, questions = plan['panels'], plan['questions']
    if not isinstance(panels, list) or not 1 <= len(panels) <= MAX_PANELS:
        return [_issue('figure_plan', f'Expected 1–{MAX_PANELS} panels')]
    if not isinstance(questions, list) or len(questions) > 32 or any(not isinstance(q, str) or len(q) > 1000 for q in questions):
        issues.append(_issue('figure_questions', 'Questions must be bounded strings'))
    byid, used = {r['id']: r for r in evidence}, []
    for index, panel in enumerate(panels):
        label = f'Panel {index + 1}'
        if not isinstance(panel, dict) or set(panel) != {'title', 'unit', 'evidence_ids', 'caption'}:
            issues.append(_issue('figure_panel', label + ': unexpected or missing fields'))
            continue
        for field, limit in (('title', 160), ('caption', 1000), ('unit', 100)):
            text = panel[field]
            if not isinstance(text, str) or not text.strip() or len(text) > limit or any(ord(c) < 32 and c != '\n' for c in text):
                issues.append(_issue('figure_text', label + ': invalid ' + field))
        ids = panel['evidence_ids']
        if not isinstance(ids, list) or not 1 <= len(ids) <= MAX_ROWS or any(not isinstance(e, str) or e not in byid for e in ids):
            issues.append(_issue('figure_ids', label + ': unknown, empty or oversized evidence selection'))
            continue
        used.extend(ids)
        rows = [byid[e] for e in ids]
        if len({_scope(r) for r in rows}) != 1:
            issues.append(_issue('figure_scope', label + ': mixed units, groups, metrics, regimes or splits'))
        if any(r['unit'] != panel['unit'] for r in rows):
            issues.append(_issue('figure_unit', label + ': axis unit differs from evidence'))
    if set(used) != set(byid) or len(used) != len(set(used)):
        issues.append(_issue('figure_coverage', 'Every evidence record must appear exactly once; do not cherry-pick or duplicate'))
    return issues


def _label(row):
    # Long labels are wrapped, never reduced to inaccessible microscopic text.
    label = str(row.get('label', row['id']))[:180]
    dataset = str(row.get('dataset', 'unknown'))[:100]
    if dataset != 'unknown' and dataset.casefold() not in label.casefold():
        label = dataset + ' · ' + label
    return '\n'.join(textwrap.wrap(label, 34))


def _draw(ax, panel, rows, index):
    palette = ('#0072B2', '#D55E00', '#009E73', '#CC79A7', '#E69F00', '#56B4E9')
    datasets = list(dict.fromkeys(str(r.get('dataset', 'unknown')) for r in rows))
    # Categorical positions and symbols, not colors alone, identify observations.
    for j, row in enumerate(rows):
        value, ci = row['value'], row.get('confidence_interval', 'unknown')
        err = None if ci == 'unknown' else [[value - ci[0]], [ci[1] - value]]
        color = palette[datasets.index(str(row.get('dataset', 'unknown'))) % len(palette)]
        ax.errorbar(value, j, xerr=err, fmt='o', color=color, ecolor=color,
                    markersize=5.2, capsize=3.0, elinewidth=1.4, capthick=1.1, zorder=3)
        ax.text(1.02, j, f'{value:.{row.get("decimals", 3)}f}',
                transform=ax.get_yaxis_transform(), va='center', ha='left', fontsize=9,
                color='#263445', clip_on=False)
    ax.set_yticks(range(len(rows)), [_label(r) for r in rows])
    ax.set_ylim(len(rows) - .4, -.6)
    ax.set_xlabel(panel['unit'], fontsize=10)
    title = '\n'.join(textwrap.wrap(panel['title'], 50))
    ax.set_title(f'{chr(65 + index % 26)}  {title}', loc='left', fontsize=11, fontweight='bold', pad=15)
    ax.xaxis.grid(True, color='#E4E8ED', linewidth=.7, zorder=0)
    ax.tick_params(axis='both', labelsize=9, length=0, pad=6)
    ax.spines[['top', 'right', 'left']].set_visible(False)
    ax.spines['bottom'].set_color('#AAB4C0')
    low = min(r.get('confidence_interval', 'unknown')[0] if r.get('confidence_interval', 'unknown') != 'unknown' else r['value'] for r in rows)
    high = max(r.get('confidence_interval', 'unknown')[1] if r.get('confidence_interval', 'unknown') != 'unknown' else r['value'] for r in rows)
    pad = (high - low) * .12 or max(abs(low) * .05, .1)
    ax.set_xlim(low - pad, high + pad)
    if low <= 0 <= high:
        ax.axvline(0, color='#748091', linewidth=.8, linestyle=(0, (3, 3)), zorder=1)
    ax.text(1.02, 1.02, 'Estimate', transform=ax.transAxes, fontsize=8, color='#637083')


def render_plan(out, evidence, plan):
    """Render safe plans to fixed filenames; return paths relative to out.

    Per-panel figures are paper-width originals; overview pages are inspection
    sheets and should not be shrunk into a manuscript as a single tiny panel.
    """
    issues = validate_plan(plan, evidence)
    if issues:
        raise AgentError('Figure plan rejected: ' + '; '.join(i['message'] for i in issues))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    out = Path(out)
    if out.is_symlink() or (out / 'figures').is_symlink():
        raise AgentError('Figure output directories cannot be symlinks')
    target = out / 'figures'
    target.mkdir(parents=True, exist_ok=True)
    byid = {r['id']: r for r in evidence}
    assets, panels, overviews = [], [], []
    def save(fig, stem):
        names = []
        try:
            for suffix in ('pdf', 'png'):
                name = f'figures/{stem}.{suffix}'
                path = out / name
                if path.is_symlink():
                    raise AgentError('Figure output file cannot be a symlink')
                kw = {'metadata': {'CreationDate': None, 'ModDate': None}} if suffix == 'pdf' else {'dpi': 180}
                fig.savefig(path, bbox_inches='tight', facecolor='white', **kw)
                names.append(name)
                assets.append(name)
        finally:
            plt.close(fig)
        return names
    # No LaTeX/mathtext execution from model labels, no external style downloads.
    with plt.rc_context({'font.family': 'DejaVu Sans', 'text.usetex': False,
                         'text.parse_math': False, 'pdf.fonttype': 42, 'axes.unicode_minus': True}):
        for i, panel in enumerate(plan['panels']):
            rows = [byid[eid] for eid in panel['evidence_ids']]
            height = max(2.6, sum(max(1, len(_label(r).splitlines())) for r in rows) * .34 + 1.6)
            fig, ax = plt.subplots(figsize=(7.2, height), layout='constrained')
            _draw(ax, panel, rows, i)
            name = f'figure-{i + 1}'
            save(fig, name)
            panels.append({'name': name, 'group': panel['title'], 'unit': panel['unit'],
                           'evidence_ids': list(panel['evidence_ids']), 'caption': panel['caption']})
        for start in range(0, len(plan['panels']), 4):
            chunk = plan['panels'][start:start + 4]
            rows_count = math.ceil(len(chunk) / 2)
            row_height = max(3.2, max(sum(max(1, len(_label(byid[e]).splitlines())) for e in p['evidence_ids']) for p in chunk) * .34 + 1.6)
            fig, axes = plt.subplots(rows_count, 2, figsize=(14.4, row_height * rows_count), squeeze=False, layout='constrained')
            for j, ax in enumerate(axes.flat):
                if j < len(chunk):
                    _draw(ax, chunk[j], [byid[e] for e in chunk[j]['evidence_ids']], start + j)
                else:
                    ax.set_axis_off()
            names = save(fig, f'overview-{start // 4 + 1}')
            overviews.append({'pdf': names[0], 'png': names[1]})
    manifest = {'version': 1, 'panels': panels, 'assets': assets, 'overviews': overviews,
                'plan_hash': digest(plan), 'evidence_hash': digest(evidence),
                'files': {name: digest((out / name).read_bytes()) for name in assets},
                'checks': [{'severity': 'manual', 'code': 'figure_visual_review',
                            'message': 'Inspect at final print size; factual captions and visual quality need peer review.'}]}
    write_json(out / 'figure-peer-manifest.json', manifest)
    return manifest
