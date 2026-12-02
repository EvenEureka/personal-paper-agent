from pathlib import Path
import pytest
from paperagent.cli import main
from paperagent.core import read_json
from paperagent.onboarding import setup, status, doctor


def test_demo_end_to_end_and_readonly_status(tmp_path):
    root=tmp_path/'demo'
    assert main(['init',str(root),'--demo'])==0
    assert main(['run',str(root)])==0
    before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
    result=status(root)
    assert result['status']=='review_complete'
    assert result['pdf_hash_verified'] and result['model_calls']==5
    assert {str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}==before
    assert main(['resume','--project',str(root)])==0
    assert status(root)['model_calls']==5
    assert main(['export','--project',str(root),'--output',str(tmp_path/'delivery')])==0
    assert (tmp_path/'delivery/paper.pdf').exists()
    assert read_json(tmp_path/'delivery/trace.json')['records']
    assert read_json(tmp_path/'delivery/researcher-questions.json')['items']
    (root/'thermal.csv').write_text('strategy,kelvin\npassive,300.25\nactive,298.50\n')
    assert status(root)['inputs_changed']
    old=result['run_id']
    assert main(['run',str(root)])==0
    assert status(root)['run_id']!=old


def test_status_and_resume_before_run_do_not_create_state(tmp_path):
    setup(tmp_path,'neurips2026',demo=True)
    assert status(tmp_path)['status']=='not_started'
    assert main(['resume','--project',str(tmp_path)])==1
    assert not (tmp_path/'.paperagent').exists()


def test_doctor_never_exposes_key(tmp_path,monkeypatch,capsys):
    setup(tmp_path,'neurips2026',demo=True)
    assert main(['configure',str(tmp_path),'--provider','openai','--model','test-model'])==0
    monkeypatch.setenv('OPENAI_API_KEY','secret-test-value')
    assert main(['doctor',str(tmp_path),'--json'])==0
    assert 'secret-test-value' not in capsys.readouterr().out
    assert 'secret-test-value' not in (tmp_path/'paperagent.json').read_text()
    monkeypatch.delenv('OPENAI_API_KEY')
    assert main(['run',str(tmp_path)])==1
    assert not (tmp_path/'.paperagent/runs').exists()


def test_add_evidence_and_duplicate_no_overwrite(tmp_path):
    assert main(['init',str(tmp_path)])==0
    (tmp_path/'results.json').write_text('{"score": 0.9}')
    args=['add-evidence',str(tmp_path),'--id','score','--source','results.json',
          '--pointer','/score','--unit','ratio','--dataset','test','--metric','accuracy','--condition','baseline']
    assert main(args)==0
    before=(tmp_path/'paperagent.json').read_bytes()
    assert main(args)==1
    assert (tmp_path/'paperagent.json').read_bytes()==before
    assert read_json(tmp_path/'paperagent.json')['project']['metrics'][0]['id']=='score'


def test_demo_refuses_overwrite_and_interactive_requires_tty(tmp_path,monkeypatch):
    (tmp_path/'thermal.csv').write_text('existing')
    assert main(['init',str(tmp_path),'--demo'])==1
    assert not (tmp_path/'paperagent.json').exists()
    monkeypatch.setattr('sys.stdin.isatty',lambda:False)
    assert main(['init',str(tmp_path),'--interactive'])==1
    assert not (tmp_path/'paperagent.json').exists()


def test_wizard_records_model_but_never_requests_key(tmp_path,monkeypatch):
    monkeypatch.setattr('sys.stdin.isatty',lambda:True)
    answers=iter(['Title','Author','Question','Methods','Limits','anthropic','test-model'])
    monkeypatch.setattr('builtins.input',lambda:next(answers))
    assert main(['init',str(tmp_path),'--interactive'])==0
    c=read_json(tmp_path/'paperagent.json')
    assert c['project']['title']=='Title'
    assert c['model']['provider']=='anthropic'
    assert c['collaboration']['reviewer']['model']=='test-model'


def test_status_includes_researcher_review_findings(tmp_path):
    from paperagent.core import write_json
    setup(tmp_path,'neurips2026',demo=True)
    folder=tmp_path/'.paperagent/runs/test-run'
    folder.mkdir(parents=True)
    (tmp_path/'.paperagent/latest').write_text('test-run')
    write_json(folder/'run.json',{'status':'needs_researcher','calls':[],'stages':{}})
    findings=[{'severity':'manual','message':'Clarify the held-out split','evidence_ids':[]}]
    write_json(folder/'review.json',{'findings':findings})
    assert status(tmp_path)['review_findings']==findings
