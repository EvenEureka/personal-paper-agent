"""Native CLI adapters: isolated workdirs, existing CLI auth, no shell strings."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
from .core import AgentError
from .contracts import SCHEMAS

EXECUTABLES = {'codex-cli': 'codex', 'claude-cli': 'claude'}
MAX_OUTPUT_BYTES = 8_000_000


def command(provider, executable, directory, model, schema):
    if provider == 'codex-cli':
        return [executable, 'exec', '--ignore-user-config',
                '--skip-git-repo-check', '--ephemeral', '--sandbox', 'read-only',
                '--json', '--color', 'never', '--output-schema', str(directory/'schema.json'),
                '--output-last-message', str(directory/'response.json'), '--model', model,
                '-c', 'ask_for_approval="never"', '-c', 'web_search="disabled"',
                '--disable', 'shell_tool', '--disable', 'unified_exec', '--disable', 'apps',
                '--disable', 'browser_use', '--disable', 'computer_use',
                '--disable', 'multi_agent', '--disable', 'multi_agent_v2', '-']
    return [executable, '-p', '--safe-mode', '--setting-sources', '',
            '--settings', '{"disableAllHooks":true}', '--tools', '',
            '--disallowedTools', 'mcp__*', '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
            '--no-session-persistence', '--output-format', 'json', '--max-turns', '4',
            '--system-prompt-file', str(directory/'system.txt'),
            '--json-schema', json.dumps(schema), '--model', model]


def execute(args, prompt, directory, timeout):
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=out, stderr=err,
                                cwd=directory, start_new_session=True)
        try:
            proc.communicate(prompt.encode(), timeout=timeout)
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise
        if proc.returncode:
            err.seek(0); out.seek(0)
            diagnostic = (err.read(MAX_OUTPUT_BYTES) + out.read(MAX_OUTPUT_BYTES)).decode('utf-8',errors='replace').lower()
            categories = [name for name, words in {
                'authentication': ('unauthorized','authentication','401','403','not logged in'),
                'model_access': ('model_not_found','not supported','unsupported model'),
                'network': ('failed to connect','connection','stream disconnected','dns'),
                'cli_version': ('unexpected argument','unknown feature','unknown option'),
                'configuration': ('config','sandbox'),
            }.items() if any(word in diagnostic for word in words)]
            raise AgentError(f'Native CLI exited with code {proc.returncode} ({', '.join(categories) or 'unclassified'}). Check CLI login, model access and required flags; CLI output omitted to avoid exposing credentials.')
        if out.tell() > MAX_OUTPUT_BYTES:
            raise AgentError('Native CLI output exceeds 8 MB')
        out.seek(0)
        return out.read().decode('utf-8')


def invoke(stage, payload, settings, system_prompt):
    provider = settings['provider']
    executable = shutil.which(EXECUTABLES[provider])
    if executable is None:
        raise AgentError(f'Install {EXECUTABLES[provider]} and log in before using {provider}')
    model = settings.get('model')
    if not model:
        raise AgentError('Set an explicit model ID for native CLI generation')
    with tempfile.TemporaryDirectory(prefix='paperagent-cli-') as temporary:
        directory = Path(temporary)
        schema = SCHEMAS[stage]
        (directory/'schema.json').write_text(json.dumps(schema))
        (directory/'system.txt').write_text(system_prompt)
        prompt = json.dumps({'task': stage, 'input_data': payload}, ensure_ascii=False)
        if provider == 'codex-cli':
            prompt = system_prompt + '\nUse only the supplied data. Do not call tools.\n' + prompt
        try:
            stdout = execute(command(provider, executable, directory, model, schema), prompt,
                             directory, settings.get('timeout_seconds', 120))
        except subprocess.TimeoutExpired:
            raise AgentError('Native CLI timed out; process group stopped. Saved earlier responses remain reusable.') from None
        try:
            if provider == 'codex-cli':
                path = directory/'response.json'
                if not path.is_file() or path.stat().st_size > MAX_OUTPUT_BYTES:
                    raise ValueError('missing or oversized response')
                result = json.loads(path.read_text())
                events = [json.loads(line) for line in stdout.splitlines() if line.strip()]
                if any(e.get('type') in ('turn.failed', 'error') for e in events):
                    raise ValueError('failed turn')
                # Tool use is outside this writing adapter's contract.
                if any(e.get('item', {}).get('type') in ('command_execution','mcp_tool_call','web_search','file_change') for e in events):
                    raise ValueError('unexpected tool invocation')
                usage = next((e.get('usage', {}) for e in reversed(events) if e.get('type') == 'turn.completed'), {})
            else:
                envelope = json.loads(stdout)
                if envelope.get('is_error') or not isinstance(envelope.get('structured_output'), dict):
                    raise ValueError('missing structured result')
                result = envelope['structured_output']
                usage = envelope.get('usage', {})
            if not isinstance(result, dict):
                raise ValueError('not an object')
        except (ValueError, TypeError, OSError):
            raise AgentError('Native CLI did not return the expected structured result; no manuscript accepted. Check CLI version/model compatibility.') from None
        def token_count(name):
            value = usage.get(name)
            return value if type(value) is int and value >= 0 else None
        return result, {'input_tokens': token_count('input_tokens'),
                        'output_tokens': token_count('output_tokens'),
                        'model': model, 'cost_usd': None, 'transport': provider,
                        'usage_scope': 'CLI-reported; internal retries and subscription costs are not controlled',
                        'hard_token_limit_enforced': False}
