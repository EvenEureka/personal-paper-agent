# Native Claude Code and Codex backends (0.3.1)

Use your installed CLI and its existing authentication instead of supplying a new
API key to Paper Agent:

```sh
# First install the official CLI and log in using its documented login flow.
# On the same machine where Paper Agent runs:
paperagent configure ./my-study --provider codex-cli --model YOUR_ENABLED_CODEX_MODEL
# or:
paperagent configure ./my-study --provider claude-cli --model YOUR_ENABLED_CLAUDE_MODEL
paperagent doctor ./my-study
paperagent run ./my-study
```

Both the writer and reviewer use the configured backend. No API key is required
by Paper Agent for these provider names. Authentication and model access remain
the CLI's responsibility; an expired login or unavailable model still fails. An
installed CLI is not proof of a valid subscription or free execution. The cloud
computer's login is independent of your laptop's login.

## Implementation

Codex uses `codex exec` with structured output schema, JSON events and a final
response file. It runs in an empty temporary directory, in read-only sandbox,
with user configuration ignored and shell, unified execution, apps, browser,
computer and multi-agent features disabled. Web search is disabled. Authentication
still uses the CLI's normal auth store. Custom provider routing configured only
in the ignored user config is not supported by this initial adapter. Existing
execution-policy rules and managed constraints are not bypassed.

Claude uses print mode, JSON schema and `structured_output`. Built-in tools are
disabled, MCP tools denied, customizations suppressed with safe mode, hooks disabled,
and an empty strict MCP configuration selected. Session persistence is disabled.
We intentionally do not use bare mode: current Claude documentation says that
mode does not use subscription login. Managed CLI policies may impose additional
constraints. No dangerous permission-bypass flag is used.

The harness invokes argument arrays, never a shell command string. Research input
is sent on stdin, not embedded in command arguments. System/schema files live in
a temporary directory. Returned structured content enters the existing validation,
revision and response-cache flow. Raw CLI stdout/stderr are not put in run records
on failure. Errors expose exit code and broad diagnostic categories. Timeout and
cancellation kill the local process group. These controls are not an OS-level
hostile-code sandbox for arbitrary third-party executables.

## Budgets and compatibility

`max_calls` limits harness invocations, not hidden internal model turns or retries.
Wall-clock timeout bounds each subprocess. Native programs do not expose the same
hard output-token ceiling as our API adapters: `max_output_tokens` is not enforced
inside them. Reported token usage is retained when present; missing usage remains
unknown and conservative reservations stay in the ledger. Extra CLI/system context
means reservations are not a guarantee of a strict native token cap. Dollar
budgets (`max_usd`) are rejected for native providers rather than pretending to
control subscription/API billing. Use an API provider when this enforcement is
required. There is no automatic fallback from CLI to API billing.

The flags require recent CLI versions. Unsupported flags fail closed; the adapter
does not retry with weaker settings. Local parameter checks used Codex
`0.172.0-alpha.2` and Claude Code `2.1.334`; this is not a promise of support for all
versions. Configure an explicit model actually enabled in your CLI account.

## What was actually validated

- Protocol tests cover argument construction, structured output for both CLIs,
  missing binaries, timeout, sanitized authentication failures, unexpected Codex
  tool events, cached responses and rejection of unsupported dollar budgets.
- Real local subprocess stdin and timeout behavior are exercised by tests.
- Codex reports a ChatGPT login in this cloud environment, but two bounded smoke
  requests returned authentication/connection errors before a structured response.
  They were retained as failed attempts; token usage and any remote cost are unknown.
  No successful live Codex generation is claimed.
- Claude Code was installed into a scratch directory and its version/help checked.
  No Claude account was authenticated for a live generation test. No successful
  live Claude call is claimed.

Account-level end-to-end validation is still required. Mocked subprocess output
is not evidence that a particular user's CLI subscription will accept the request.

## References

- [Claude programmatic operation](https://code.claude.com/docs/en/headless)
- [Claude CLI flags](https://code.claude.com/docs/en/cli-reference)
- [Codex non-interactive mode](https://developers.openai.com/codex/noninteractive/)

For the installed Codex version, local `codex exec --help` and `codex features list`
were used to verify the invoked flags and feature names.

Native providers are not yet accepted by the four-arm evaluation spec, which
currently supports API/mock comparisons. Production `run`, `refine`, `review`,
`resume` and exports use the new transports through the common runner.
