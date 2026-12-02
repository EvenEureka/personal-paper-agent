import pytest
from paperagent.core import AgentError
from paperagent.peer_contracts import PEER_SCHEMAS, ROLE_PROMPTS, load_memory, load_writing_skill


def test_requested_writing_skill_is_packaged_with_provenance_and_rubric():
    skill = load_writing_skill()
    assert skill['provenance']['original_paper_verified'] is False
    assert skill['provenance']['venue_claim'] is None
    assert len(skill['rubric']['introduction_functions']) == 6
    assert 'failure_criterion_status' in skill['rubric']['claim_map_fields']
    assert 'Missing ablations' not in skill['instructions']  # no copied source evidence table
    assert 'post-hoc' in skill['instructions']
    assert 'top-conference acceptance' in skill['instructions']


def test_peer_resources_and_contracts_have_no_supervisor_or_executable_memory():
    assert set(ROLE_PROMPTS) == {'figures', 'writer', 'checker'}
    assert load_memory('writer')['version'] == 1
    with pytest.raises(AgentError, match='Unknown'):
        load_memory('../writer')
    contract=PEER_SCHEMAS['peer-signoff']
    assert contract['properties']['verdict']['enum'] == ['accept', 'revise', 'researcher']
    assert contract['additionalProperties'] is False
    assert 'researcher' in ROLE_PROMPTS['writer']
