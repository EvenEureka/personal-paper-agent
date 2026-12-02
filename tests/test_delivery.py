import json
import pymupdf
import pytest
from paperagent.core import AgentError, digest
from paperagent.delivery import verify_delivery
from paperagent.cli import main


def bundle(tmp_path):
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), 'Working draft')
    doc.save(tmp_path / 'paper.pdf')
    (tmp_path / 'manifest.json').write_text(json.dumps({'paper.pdf': digest((tmp_path / 'paper.pdf').read_bytes())}))
    return tmp_path


def test_delivery_valid_and_tampered(tmp_path):
    root = bundle(tmp_path)
    assert verify_delivery(root)['pages'] == 1
    assert main(['verify-export', str(root)]) == 0
    with (root / 'paper.pdf').open('ab') as f:
        f.write(b'changed')
    assert main(['verify-export', str(root)]) == 1
    assert verify_delivery(root)['issues'][0]['code'] == 'hash_mismatch'


def test_delivery_missing_and_invalid_pdf(tmp_path):
    root = bundle(tmp_path)
    (root / 'paper.pdf').unlink()
    assert not verify_delivery(root)['passed']
    (root / 'paper.pdf').write_bytes(b'not a pdf')
    (root / 'manifest.json').write_text(json.dumps({'paper.pdf': digest(b'not a pdf')}))
    assert verify_delivery(root)['issues'][0]['code'] == 'pdf_render_failed'


def test_delivery_rejects_escape(tmp_path):
    root = bundle(tmp_path)
    (root / 'manifest.json').write_text(json.dumps({'paper.pdf': 'unused', '../outside': 'unused'}))
    with pytest.raises(AgentError, match='escapes'):
        verify_delivery(root)


def test_delivery_permissions_are_advisory(tmp_path):
    root = bundle(tmp_path)
    (root / 'paper.pdf').chmod(0o600)
    result = verify_delivery(root)
    assert result['passed']
    assert any(i['code'] == 'preview_permissions' for i in result['issues'])
    assert (root / 'paper.pdf').stat().st_mode & 0o777 == 0o600
