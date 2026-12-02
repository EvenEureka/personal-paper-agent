from __future__ import annotations
import os
import re
import shutil
import subprocess
from importlib.resources import files
from pathlib import Path
from .core import AgentError, TOKEN, CITE, citation_keys, escape, number, write_json


def text_tex(text, byid):
    # Escaping precedes insertion of our own safe macros. No model-authored TeX executes.
    chunks, pos = [], 0
    pattern = re.compile(TOKEN.pattern + '|' + CITE.pattern)
    for m in pattern.finditer(text):
        chunks.append(escape(text[pos:m.start()]))
        if m.group(1):
            eid, _, field=m.group(1).partition(':')
            chunks.append(escape(number(byid[eid],field or 'value')))
        else:
            chunks.append(r'\citep{' + ','.join(citation_keys(m.group(0))) + '}')
        pos = m.end()
    chunks.append(escape(text[pos:]))
    return ''.join(chunks)


def figures(out, evidence, profile):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    groups = {}
    for e in evidence:
        # Units are never silently combined on a common axis.
        groups.setdefault((e.get('group','Results'), e['unit']), []).append(e)
    plan = []
    (out/'figures').mkdir(exist_ok=True)
    for old in (out/'figures').glob('figure-*.*'):
        if old.suffix in ('.pdf','.png'):
            old.unlink()
    for i, ((group, unit), rows) in enumerate(groups.items()):
        name = f'figure-{i+1}'
        fig, ax = plt.subplots(figsize=(6.5, max(2.2, len(rows)*.35)))
        for j,e in enumerate(rows):
            ci=e['confidence_interval']; v=e['value']
            err = None if ci == 'unknown' else [[v-ci[0]],[ci[1]-v]]
            ax.errorbar(v,j,xerr=err,fmt='o',capsize=3,color=profile.get('plot_color','#286b94'))
        ax.set_yticks(range(len(rows)),[e.get('label',e['id']) for e in rows])
        ax.set_xlabel(unit); ax.set_title(group); ax.invert_yaxis()
        ax.spines[['top','right']].set_visible(False)
        fig.tight_layout()
        fig.savefig(out/'figures'/f'{name}.pdf',bbox_inches='tight')
        fig.savefig(out/'figures'/f'{name}.png',dpi=150,bbox_inches='tight')
        plt.close(fig)
        plan.append({'name':name, 'group':group,'unit':unit,'evidence_ids':[e['id'] for e in rows]})
    return plan


def render(out, c, evidence, draft, root, *, panel_plan=None):
    out.mkdir(parents=True,exist_ok=True)
    for old in out.glob('figure-*-table.tex'):
        old.unlink()
    byid={e['id']:e for e in evidence}
    if panel_plan is None:
        plan=figures(out,evidence,c['profile'])
    else:
        from .figure_peer import render_plan
        manifest=render_plan(out,evidence,panel_plan)
        write_json(out/'figure-peer-manifest.json',manifest)
        plan=manifest['panels']
    style=files('paperagent').joinpath('templates/neurips_2026.sty')
    (out/'neurips_2026.sty').write_bytes(style.read_bytes())
    bib=c['project'].get('bibliography')
    if bib:
        # BibTeX is data but may contain arbitrary TeX. Fail closed on control sequences.
        raw=(root/bib).read_text()
        if any(cmd not in {'\"', "'", '`', '^', '~', '&', '%', '_', '#', '$', '{', '}', 'url', 'textit', 'emph', 'textbf'} for cmd in re.findall(r'\\([A-Za-z]+|.)', raw)) or '^^' in raw:
            raise AgentError('Bibliography contains unsafe TeX control sequences')
        (out/'references.bib').write_text(raw)
    else:
        (out/'references.bib').write_text('% No verified references supplied.\n')
    mode=c['template'].get('mode','preprint')
    author='Anonymous authors' if mode=='anonymous' else c['project'].get('authors','TODO authors')
    tex=[r'\documentclass{article}',r'\PassOptionsToPackage{numbers,compress}{natbib}',
         r'\usepackage'+('[preprint]' if mode=='preprint' else '')+r'{neurips_2026}',
         r'\usepackage[utf8]{inputenc}',r'\usepackage[T1]{fontenc}',
         r'\usepackage{graphicx,booktabs,hyperref,url,placeins}',
         r'\title{'+escape(c['project'].get('title','Working draft'))+'}',
         r'\author{'+escape(author)+'}',r'\begin{document}',r'\maketitle',
         r'\begin{abstract}',text_tex(draft['abstract'],byid),r'\end{abstract}']
    for section in draft['sections']:
        tex += [r'\section{'+escape(section['heading'])+'}',text_tex(section['text'],byid)]
    tex += [r'\section{Evidence tables and figures}',
            'Reported aggregate intervals are reproduced from the inputs, not recomputed from raw trajectories.']
    for p in plan:
        rows=[byid[eid] for eid in p['evidence_ids']]
        tab=[r'\begin{tabular}{p{.46\linewidth}rrr}\toprule',r'Measure & Value & Lower & Upper \\\midrule']
        for e in rows:
            ci=e['confidence_interval']
            bounds=['--','--'] if ci=='unknown' else [f'{x:.{e.get("decimals",3)}f}' for x in ci]
            tab.append(escape(e.get('label',e['id']))+' & '+number(e)+' & '+' & '.join(bounds)+r' \\')
        tab += [r'\bottomrule\end{tabular}']
        (out/f'{p["name"]}-table.tex').write_text('\n'.join(tab))
        tex += [r'\begin{table}[htbp]\centering',r'\caption{'+escape(p['group']+' ('+p['unit']+').')+'}',
                r'\input{'+p['name']+'-table.tex}',r'\end{table}',
                r'\begin{figure}[htbp]\centering',r'\includegraphics[width=\linewidth]{figures/'+p['name']+'.pdf}',
                r'\caption{'+escape(p.get('caption',p['group']+'. Intervals are shown only where supplied.'))+'}',r'\end{figure}',r'\FloatBarrier']
    if bib and (CITE.search(draft['abstract']) or any(CITE.search(s['text']) for s in draft['sections'])):
        tex += [r'\clearpage',r'\bibliographystyle{plainnat}',r'\bibliography{references}']
    tex += [r'\clearpage\appendix\section{Researcher review}',
            'This working draft is not submission ready. Evidence links do not prove scientific correctness. '
            'Review author information, references, methods, claims, and the official venue checklist.']
    for q in draft.get('questions',[]):
        tex += [escape(q)+r'\par']
    tex += [r'\end{document}']
    (out/'paper.tex').write_text('\n\n'.join(tex)+'\n')
    write_json(out/'figure-plan.json',plan)
    return plan


def compile_pdf(out, timeout=120, max_attempts=1):
    if not shutil.which('latexmk'):
        raise AgentError('Missing latexmk. Install TeX Live: latexmk texlive-latex-extra texlive-fonts-recommended')
    env=dict(os.environ,openin_any='p',openout_any='p')
    cmd=['latexmk','-pdf','-pdflatex=pdflatex -no-shell-escape %O %S',
         '-interaction=nonstopmode','-halt-on-error','paper.tex']
    # latexmk handles bounded reference passes; retry count is explicit, never an endless repair loop.
    for attempt in range(max_attempts):
        try:
            p=subprocess.run(cmd,cwd=out,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                             timeout=timeout,text=True)
        except subprocess.TimeoutExpired as e:
            (out/'compile.log').write_text('Compilation timed out\n'+str(e.stdout or ''))
            raise AgentError('LaTeX timeout; compile.log preserved') from e
        (out/'compile.log').write_text(p.stdout)
        if p.returncode==0 and (out/'paper.pdf').is_file():
            return
    raise AgentError('LaTeX compilation failed; see compile.log. Fix inputs then resume.')


def pdf_checks(out, page_limit=None):
    import pymupdf
    issues=[]
    doc=pymupdf.open(out/'paper.pdf')
    (out/'pages').mkdir(exist_ok=True)
    for old in (out/'pages').glob('*.png'):
        old.unlink()
    page_details=[]
    for i,page in enumerate(doc):
        text=page.get_text()
        page_details.append({'page':i+1,'characters':len(text)})
        if not text.strip():
            issues.append({'severity':'warning','code':'blank_page','message':str(i+1)})
        for block in page.get_text('blocks'):
            box=pymupdf.Rect(block[:4])
            if not page.rect.contains(box):
                issues.append({'severity':'warning','code':'text_outside_page','message':str(i+1)})
        page.get_pixmap(matrix=pymupdf.Matrix(1,1)).save(out/'pages'/f'{i+1:03}.png')
    if page_limit and len(doc)>page_limit:
        issues.append({'severity':'warning','code':'page_limit','message':f'{len(doc)} > {page_limit} (total PDF pages)'})
    log=(out/'paper.log').read_text(errors='replace') if (out/'paper.log').exists() else ''
    for needle,code in [('Overfull','overfull_box'),('undefined','undefined_reference')]:
        if needle in log:
            issues.append({'severity':'warning' if code=='overfull_box' else 'error','code':code,'message':needle+' in LaTeX log'})
    issues.append({'severity':'manual','code':'visual_review','message':'Inspect rendered pages for overlaps, legends, tables, font readability and venue checklist.'})
    return {'pages':len(doc),'page_details':page_details,'issues':issues}
