"""Offline delivery checks, independent of run state and model credentials."""
from pathlib import Path
import pymupdf
from .core import AgentError, digest, read_json


def verify_delivery(destination):
    root = Path(destination).resolve()
    manifest = read_json(root / 'manifest.json')
    if not isinstance(manifest, dict) or 'paper.pdf' not in manifest:
        raise AgentError('Invalid delivery manifest: paper.pdf is required')
    issues = []
    for name, expected in manifest.items():
        path = (root / name).resolve()
        if Path(name).is_absolute() or not path.is_relative_to(root):
            raise AgentError('Manifest path escapes delivery directory')
        if not path.is_file():
            issues.append({'severity': 'error', 'code': 'missing_file', 'file': name})
        elif digest(path.read_bytes()) != expected:
            issues.append({'severity': 'error', 'code': 'hash_mismatch', 'file': name})
    pages = 0
    try:
        with pymupdf.open(root / 'paper.pdf') as doc:
            if doc.needs_pass or doc.is_repaired or not len(doc):
                raise ValueError('Encrypted, repaired or empty PDF')
            for page in doc:
                page.get_pixmap(matrix=pymupdf.Matrix(1, 1), alpha=False)
                pages += 1
    except Exception:
        issues.append({'severity': 'error', 'code': 'pdf_render_failed'})
    # Report restrictive traversal without widening access to research files.
    paths = [root / 'paper.pdf', root, *root.parents]
    restricted = [str(p) for p in paths if p.exists() and
                  (p.stat().st_mode & (0o005 if p.is_dir() else 0o004)) !=
                  (0o005 if p.is_dir() else 0o004)]
    if restricted:
        issues.append({'severity': 'warning', 'code': 'preview_permissions',
                       'message': 'A preview service using another OS identity may lack access.',
                       'paths': restricted})
    return {'passed': not any(i['severity'] == 'error' for i in issues),
            'pages': pages, 'manifest_files': len(manifest), 'issues': issues,
            'scientific_validation': False, 'client_preview_verified': False}


def write_gallery(destination):
    root = Path(destination)
    pages = sorted((root / 'pages').glob('*.png'))
    content = '\n'.join(
        f'<figure><img src="pages/{p.name}" alt="Page {i}" loading="lazy">'
        f'<figcaption>Page {i}</figcaption></figure>' for i, p in enumerate(pages, 1))
    (root / 'preview.html').write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Paper page images</title><style>'
        'body{background:#eee;font-family:sans-serif;margin:2rem auto;max-width:1000px}'
        'figure{margin:1rem 0}img{width:100%;background:white}figcaption{text-align:center}'
        '</style><h1>Working draft</h1><p>Rendered page images. '
        'Scientific and visual review remain required.</p>' + content + '</html>')
