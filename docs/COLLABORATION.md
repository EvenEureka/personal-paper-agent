# GitHub and cloud collaboration

Repository: https://github.com/EvenEureka/personal-paper-agent . The owner explicitly chose public visibility, including the bundled example aggregates and structured draft. Keep credentials and local run caches out of Git. Remote workflow results must be verified separately from local tests.

## GitHub setup

1. The owner has created the public repository and granted the Codex GitHub integration access.
2. Push this repository. CI runs tests and the real-data deterministic paper build on pushes/PRs; it needs no model keys.
3. Under Settings → Environments, create `model-runs` and configure required reviewers. Add the relevant API keys as environment secrets. GitHub plan restrictions may affect required reviewers on private repositories; check those before paid use.
4. Manually dispatch `Writer and reviewer collaboration`, choosing writer and reviewer provider/model IDs. The default is mock. Live dispatch may incur provider charges. There is no scheduled paid workflow, PR-secret access or automatic external posting.
5. Download workflow artifacts. Human review decides whether suggested changes enter the manuscript or source code. The workflow has only `contents: read` and cannot merge or push.

The workflow invokes real API clients; it is not remote control of existing Claude/Gemini chats. Credentials/model IDs are required for live use. A writer produces structured text and a reviewer produces advisory findings; both share the immutable evidence schema and a run budget. The manual workflow now invokes `refine`, with at most two revision rounds and seven calls. Guarded revisions and unresolved researcher questions are included in its artifacts.

## Cloud development

`.devcontainer/devcontainer.json` builds an environment with Python and TeX Live. Open in a new GitHub Codespace or other Dev Containers host, then activate `.venv`. For an existing Codex Cloud environment, select the repository through its environment settings and use the same README install commands. The repository controls reproducible dependencies and CI jobs; it does not change Codex account permissions or claim to provision all cloud infrastructure.

The Debian image/tag and Actions major-version tags should be pinned to approved digests before a production multi-user deployment. This MVP keeps them readable; no claim of bit-for-bit infrastructure reproducibility is made.

## Coding agents

Use independent worktrees/branches, one owner per file, and PR review:

```sh
git worktree add ../paper-claude -b agent/claude/provider-tests
git worktree add ../paper-gemini -b agent/gemini/evidence-review
```

`AGENTS.md`, `CLAUDE.md` and `GEMINI.md` share the evidence rules. Suggested tasks: Codex maintains the runner, Claude develops provider tests on its branch, Gemini audits claim mappings on another. These are workflow conventions, not claims that those external agents were started during this delivery. No unrequested external messages are sent.

## Local offline collaboration rehearsal

Copy `examples/thermal` to a new directory. In its config add:

```json
"collaboration": {"reviewer": {"provider":"mock", "model":"mock-v1", "max_output_tokens":1000}}
```

Run `paperagent collaborate PATH`. Inspect `.paperagent/runs/RUN_ID/review.json` and `run.json`. Three mock calls represent outline, draft and review; they do not measure writing quality.
