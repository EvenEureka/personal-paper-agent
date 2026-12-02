"""Read-only audit of the paper-specific artifact contract, independent of model votes."""
import re
from pathlib import Path
from .core import AgentError, config, digest, input_snapshot, read_json
from .team import _verify_files


def audit(project, run_id=None):
    root = Path(project).resolve()
    if run_id is None:
        latest = root / '.paperagent/latest'
        if not latest.is_file():
            raise AgentError('No saved team run')
        run_id = latest.read_text().strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]+', run_id):
        raise AgentError('Invalid team run ID')
    path = root / '.paperagent/runs' / run_id
    if not path.resolve().is_relative_to(root) or not (path/'team.json').is_file():
        raise AgentError('No saved team run at this ID')
    board = read_json(path/'team.json')
    if digest(board.get('frozen')) != board['frozen_hash']:
        raise AgentError('Saved team provenance changed')
    state = read_json(path/'run.json')
    results = state.get('team_results', {})
    if not results:
        return {'run_id':run_id, 'status':'incomplete', 'deliverable':False,
                'reason':'No complete jointly reviewed round; resume or inspect failed stages'}
    if any(not str(k).isdigit() or not 1 <= int(k) <= 3 for k in results):
        raise AgentError('Invalid saved round IDs')
    index = max(map(int, results))
    folder = path / f'team/round-{index:03}'
    result_file = folder/'result.json'
    if not result_file.is_file() or digest(result_file.read_bytes()) != results[str(index)]:
        raise AgentError('Saved team decision changed')
    result = read_json(result_file)
    _verify_files(folder, result['files'])
    contract_path = folder/'paper-contract.json'
    if not contract_path.is_file():
        raise AgentError('This older team run has no paper contract; create a new run')
    contract = read_json(contract_path)
    unsigned = {k:v for k,v in contract.items() if k != 'contract_hash'}
    if digest(unsigned) != contract['contract_hash']:
        raise AgentError('Paper contract changed')
    from .checker_peer import decision
    votes = read_json(folder/'signoffs.json')
    consensus = decision(votes,result['artifact_hash'])
    expected_artifact_hash = digest({'files': result['artifact_files'],
                                    'snapshot': board['frozen']['snapshot'],
                                    'checks': read_json(folder/'checks.json')})
    if expected_artifact_hash != result['artifact_hash']:
        raise AgentError('Reviewed artifact identity is inconsistent')
    changes = []
    try:
        current = input_snapshot(root, config(root))
        old = board['frozen']['snapshot']
        for name in sorted(set(old['sources']) | set(current['sources'])):
            if old['sources'].get(name) != current['sources'].get(name):
                changes.append(name)
        if current['config'] != old['config']:
            changes.append('paperagent.json')
    except (AgentError, OSError, ValueError, KeyError):
        changes.append('Current inputs unavailable or invalid')
    status = 'stale' if changes else result['status']
    if status == 'revise':
        status = 'blocked'
    return {'run_id':run_id, 'round':index, 'status':status,
            'deliverable':status == 'accepted', 'scientific_validation':False,
            'visual_review_performed':False, 'changed_inputs':changes,
            'artifact_hash':result['artifact_hash'], 'peer_verdicts':consensus['verdicts'],
            'contract':contract, 'findings':result['findings'],
            'skill_names':{r:s['name'] for r,s in board['frozen']['role_skills'].items()}}
