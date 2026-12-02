import copy
import pytest
from paperagent.core import AgentError
from paperagent.checker_peer import check_manuscript, validate_signoff, decision

EVIDENCE = [
    {'id': 'bcp', 'unit': 'percent'},
    {'id': 'cost', 'unit': 'USD per question'},
    {'id': 'delta', 'unit': 'percentage points'},
    {'id': 'f1', 'unit': 'F1 points'},
]
HASH = 'a' * 64


def manuscript(text):
    return {'abstract': '', 'sections': [{'heading': 'Results', 'text': text}], 'questions': []}


def signoff(verdict='accept', severity=None):
    return {'verdict': verdict, 'summary': 'Peer check.',
            'findings': [] if severity is None else [
                {'severity': severity, 'message': 'Needs attention.', 'evidence_ids': ['bcp']} ]}


def peers():
    return {role: dict(signoff(), artifact_hash=HASH) for role in ('figures', 'writer', 'checker')}


def test_detects_live_case_body_unit_omissions():
    draft = manuscript('Baseline accuracy is {{bcp}}. Generator cost per question is {{cost}}.')
    issues = check_manuscript(draft, EVIDENCE)
    assert [i['evidence_ids'] for i in issues] == [['bcp'], ['cost']]
    assert {i['code'] for i in issues} == {'missing_local_unit'}
    assert {i['severity'] for i in issues} == {'warning'}
    repaired = manuscript('Baseline accuracy is {{bcp}}%. Generator cost is ${{cost}} per question.')
    assert check_manuscript(repaired, EVIDENCE) == []


def test_units_are_local_and_percent_is_not_percentage_points():
    draft = manuscript('Measurements are percentages. Accuracy is {{bcp}}. '
                       'The difference is {{delta}} percent. '
                       'Accuracy is {{bcp}} percentage points.')
    assert len(check_manuscript(draft, EVIDENCE)) == 3
    assert check_manuscript(manuscript('Change {{delta}} percentage points; accuracy {{bcp}} percent.'), EVIDENCE) == []
    assert check_manuscript(manuscript('F1 changes by {{f1}} points ({{f1:lo}} to {{f1:hi}}).'), EVIDENCE) == []
    assert len(check_manuscript(manuscript('F1: {{f1}}.'), EVIDENCE)) == 1


def test_all_sections_and_abstract_checked_without_treating_ids_as_units():
    draft = manuscript('No quantitative statement; F1 and BM25 are names.')
    draft['abstract'] = 'Accuracy is {{percent_value}}.'
    evidence = [{'id': 'percent_value', 'unit': 'percent'}]
    issues = check_manuscript(draft, evidence)
    assert len(issues) == 1 and 'abstract' in issues[0]['message']
    assert check_manuscript(manuscript('No quantitative statement; F1 and BM25 are names.'), evidence) == []
    assert check_manuscript(manuscript('Unknown {{other}}.'), evidence) == []  # Core owns unknown refs.


@pytest.mark.parametrize('verdict,severity', [('accept', 'warning'), ('accept', 'manual'),
    ('revise', None), ('revise', 'manual'), ('researcher', None), ('researcher', 'warning')])
def test_reject_inconsistent_signoff(verdict, severity):
    with pytest.raises(AgentError):
        validate_signoff(signoff(verdict, severity), EVIDENCE)


def test_signoff_schema_unknown_ids_and_extra_authority_rejected():
    good = signoff('revise', 'warning')
    assert validate_signoff(good, EVIDENCE) == good
    bad = copy.deepcopy(good); bad['findings'][0]['evidence_ids'] = ['invented']
    with pytest.raises(AgentError, match='Unknown evidence'):
        validate_signoff(bad, EVIDENCE)
    bad = dict(good, override_other_peers=True)
    with pytest.raises(AgentError): validate_signoff(bad, EVIDENCE)
    bad = copy.deepcopy(good); bad['findings'][0]['message'] = ''
    with pytest.raises(AgentError): validate_signoff(bad, EVIDENCE)


def test_any_peer_can_block_and_manual_is_not_majority_overridden():
    assert decision(peers(), HASH)['status'] == 'accepted'
    for role in ('figures', 'writer', 'checker'):
        values = peers(); values[role] = dict(signoff('revise', 'warning'), artifact_hash=HASH)
        result = decision(values, HASH)
        assert result['status'] == 'revise' and result['findings'][0]['role'] == role
        values[role] = dict(signoff('researcher', 'manual'), artifact_hash=HASH)
        assert decision(values, HASH)['status'] == 'needs_researcher'


def test_stale_missing_extra_or_forged_signoffs_cannot_accept():
    bad = peers(); bad['writer']['artifact_hash'] = 'b' * 64
    with pytest.raises(AgentError, match='stale'): decision(bad, HASH)
    bad = peers(); del bad['checker']
    with pytest.raises(AgentError): decision(bad, HASH)
    bad = peers(); bad['supervisor'] = dict(signoff(), artifact_hash=HASH)
    with pytest.raises(AgentError): decision(bad, HASH)
    bad = peers(); bad['figures']['findings'] = signoff('revise', 'warning')['findings']
    with pytest.raises(AgentError): decision(bad, HASH)
    with pytest.raises(AgentError): decision(peers(), 'not-a-hash')
