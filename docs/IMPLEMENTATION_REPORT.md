# Personal Paper Agent 0.3.0 — implementation report

Historical 0.3.0 snapshot. Version 0.3.1 adds native CLI adapters; see
[NATIVE_CLI.md](NATIVE_CLI.md) for implementation and live-validation limits.

Report status: implementation and engineering validation, not a claim of superior
scientific writing. Prepared 2026-12-01 in the user's America/Indianapolis timezone.
Version 0.3.0 is built locally and proposed in PR #1; it is not published to PyPI.

## 1. Product and implementation boundary

Personal Paper Agent is a terminal application combining user-selected language
models with an external paper-writing harness. It turns completed experiment
observations and researcher-supplied context into an editable paper working draft,
PDF, figures, evidence links, revision history and a rebuildable export.

The application owns tool execution, input constraints, schemas, budgets,
validation, recovery and artifact acceptance. Models generate structured writing
or review proposals. They do not execute imported code. This is a bounded workflow
agent, not a general autonomous scientist. Neither successful compilation nor a
positive model review establishes scientific correctness or submission readiness.

The repository is public at https://github.com/EvenEureka/personal-paper-agent.
Implementation work is on `agent/codex/writing-loop` and PR #1. Merge requires CI
and human review. An open-source license still needs an owner decision; public
source availability alone is not an OSI license. No star count or adoption outcome
is promised.

## 2. Architecture

| Module | Implemented responsibility | Boundary |
|---|---|---|
| `cli.py` | Terminal commands, JSON results, stderr stage progress, error exit codes | No full-screen TUI |
| `onboarding.py` | Wizard/demo, provider configuration, doctor, read-only status, explicit metric addition | Doctor does not contact providers |
| `importing.py` | JSON/CSV numeric discovery and selected transactional mapping | One file at a time; no semantic result classification |
| `core.py` | Paths, snapshots, reported observations, numeric/CI binding, citations, escaping | No universal claim entailment checker |
| `contracts.py` | Stage-specific draft/outline/review schemas | Strict OpenAI JSON schemas; other adapters also depend on validation |
| `providers.py` | OpenAI, Anthropic, Gemini and mock adapters | API keys from environment; no native CLI-login reuse |
| `runner.py` | Stage hashes, response cache, budgets, refinement, export | Single-project writer lock; not a distributed scheduler |
| `revision.py` | Revision preservation constraints and diffs | Numeric preservation is not semantic equivalence |
| `traceability.py` | Saved evidence/prose/asset links, conservative impact, questions, recorded answers | Explicit-token claims only; no page-level claim map |
| `render.py` | Deterministic plots/tables, escaped TeX, compilation and page checks | English/Latin typography validated; no automated visual repair |
| `delivery.py` | Export manifest verification and page-image fallback | App-specific preview access is not guaranteed |
| `evaluation.py` | Isolated four-arm trials, frozen inputs, usage/failure records, reviewer packets | No independent quality scores or statistical analysis yet |

Flow: declared inputs → evidence inspection → outline → draft → binding checks →
render/compile → review → bounded proposed revision → preservation checks →
render/review → working-draft export. Manual findings yield `needs_researcher`.
Researcher answers become new context and invalidate the old draft rather than
silently rewriting scientific conclusions.

## 3. CLI inventory

Project arguments default to the current directory for project-facing commands.
Run IDs are optional for resume/export, which use the latest saved run if omitted.

| Command | Purpose |
|---|---|
| `init [PROJECT] [--demo] [--interactive]` | New project, no overwrite; synthetic zero-key demo or TTY setup |
| `configure [PROJECT] --provider NAME --model ID` | Set writer and reviewer to a model; preserve budgets |
| `doctor [PROJECT] [--json]` | Check local tools, evidence and credential presence without network calls |
| `scan [PROJECT] --source FILE` | List finite numeric candidates and source hash, read-only |
| `import-evidence [PROJECT] --source FILE --select POINTER ...` | Import explicitly selected fields with required units/scope |
| `add-evidence [PROJECT] ...` | Add one named explicit metric mapping |
| `inspect [PROJECT]` | Inspect evidence values, provenance and problems |
| `run [PROJECT]` | End-to-end pipeline; uses bounded refinement when a reviewer is configured |
| `draft [PROJECT]` | Outline and structured draft |
| `build [PROJECT]` | Generate figures, TeX and PDF |
| `check [PROJECT]` | Verify current build and collect technical/manual checks |
| `review [PROJECT]` | Structured review of current draft |
| `collaborate [PROJECT]` | Draft/build/review without automated revision |
| `refine [PROJECT]` | Bounded review/revision loop |
| `status [PROJECT] [--json]` | Read stages, usage, PDF status and researcher findings without mutation |
| `resume [RUN_ID] --project PROJECT` | Continue saved target; do not create a run when none exists |
| `trace [PROJECT] [--evidence ID] [--run-id ID]` | Source/value → bound sentences → generated assets |
| `impact [PROJECT] [--run-id ID]` | Changed/missing inputs and affected linked claims |
| `questions [PROJECT] [--run-id ID]` | Draft questions plus matching review findings |
| `answer [PROJECT] --id ID --text TEXT` | Append researcher clarification as new context, not verified resolution |
| `export [RUN_ID] --project PROJECT --output DIRECTORY` | Rebuildable working-draft bundle; refuses overwrite |
| `verify-export DIRECTORY` | Independent file hash and PDF-render verification |
| `eval-init SPEC --output DIRECTORY` | Freeze evaluation inputs and initialize independent trials |
| `eval-run DIRECTORY [--live] [--retry-failed]` | Execute/resume trials; live calls require an explicit flag |
| `--version` | Print installed version |

Ordinary command results use JSON. Progress is written to stderr. Doctor/status
also have a human-readable default. Failure is nonzero; Ctrl-C is 130. Impact
staleness is a reported condition rather than a command execution failure.

## 4. Installation and first run

Python 3.11+, Linux/macOS and TeX Live are required; Windows uses WSL. TeX Live
needs latexmk, LaTeX extra packages and recommended fonts. Install from the checkout
or a locally built wheel; the package has not been uploaded to PyPI.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
paperagent init ./demo --demo
paperagent doctor ./demo
paperagent run ./demo
paperagent trace ./demo
paperagent export --project ./demo --output ./demo-paper
paperagent verify-export ./demo-paper
```

For a real project use `init --interactive`, supply actual observations and
methods, and choose an explicitly enabled model ID. API credentials go into
`OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or `GEMINI_API_KEY`. They are not requested by
the wizard or stored in run records. Chat subscriptions and Claude Code/Codex
login sessions are not automatically API access.

The new-project budget is seven calls, 300,000 conservatively reserved tokens,
two revision rounds and zero automatic network retries. This is a ceiling, not an
expected bill. Different tasks may need different limits; configuration changes
must be explicit. Unknown token prices produce unknown dollar cost.

## 5. Evidence, claims and researcher control

Each mapped observation has a source locator, source checksum, declared dataset,
metric, unit and condition. Available intervals are copied from source fields,
not estimated from aggregate values. Missing metadata remains unknown.

Numeric discovery skips booleans and nonfinite values; it does not know whether a
number is an outcome, random seed or hyperparameter. Explicit selection and units
remain required. Scans reject ambiguous JSON keys/CSV headers, malformed CSV rows,
unsupported file types and path escapes, and have size/depth/candidate bounds.
Imports validate the combined configuration and refuse conflicts or overwrites.

The trace index currently covers sentences containing evidence tokens, using
existing content-derived claim IDs and section locations. IDs can change after a
sentence is rewritten; a stable semantic claim identity is future work. Tables
and figures are linked through the verified figure plan. Unbound claims and
causal interpretations still need independent review.

Impact reports compare saved source/configuration hashes with current files.
Changes invalidate conservatively by file; context/configuration changes flag the
whole draft. Missing source files are reported without destroying old provenance.
Budget-only changes do not invalidate research inputs. Trace/question commands
reject altered saved draft/evidence/review artifacts rather than treating them as
trusted provenance.

Researcher answers are recorded with the source run/revision/question. They are
context, not external validation. Answering does not mark a question scientifically
resolved. Multiple answers can be entered before a new run; changes to experiment
inputs require rebuilding before answering old questions.

## 6. Failure recovery and cost boundaries

Runs live under each project's `.paperagent/runs/`. Completed stage inputs and
outputs are hashed. Successful structured model responses are saved before
validation; identical requests can reuse them within the same run. New evaluation
trials have independent caches, while resume reuses existing calls.

A request that succeeded remotely but did not reach durable local storage remains
a possible duplicate-charge window. This implementation does not guarantee
exactly-once remote execution. Failed/unknown calls retain conservative budget
reservations. No unconditional budget expansion or infinite repair loop exists.

Accepted revisions retain originals, candidates, diffs and review lineage.
Changed inputs or mismatched artifacts block stale exports. `run` on changed
inputs creates a new run. Direct Python callers must arrange their own project
lock. Filesystem/hash controls are not a hostile multi-user sandbox.

## 7. Delivery contents

An export contains PDF, editable TeX/BibTeX, template, generated figures/tables,
page images, HTML gallery, evidence and claim records, reviews and revision
history, inputs, engine code, rebuild instructions and a hash manifest. Version
0.3 adds `trace.json` and `researcher-questions.json`.

The accepted final draft is pinned in researcher mode for credential-free rebuild.
PDF parsing/rendering and file integrity are checked independently. A valid PDF
can still fail to display in a particular client. Permissions are reported rather
than automatically widened for all research files.

## 8. Observed validation and research limits

- Current regression suite: **83 tests passed in 35.00 seconds**.
- Before this milestone, an isolated CLI evaluation ran eight mock trials across
  four arms; all completed and resume added zero calls. This is an orchestration
  test, not a quality comparison.
- This milestone built a 0.3.0 wheel and installed it, with dependencies, into a
  fresh virtual environment. The installed binary reports `paperagent 0.3.0`.
- The installed binary completed the demo with five mock calls; resume added
  zero calls. The 3-page export passed 55 manifest-file checks and page rendering.
  A credential-free rebuild used zero model calls and produced identical extracted
  PDF text. `pip check` found no broken requirements. Details are in docs/VALIDATION.md.
- Earlier live OpenAI validation produced a seven-page working draft with
  gpt-6-luna, ending with four manual researcher findings. Its eight-call Luna
  ledger reported 120,046 input and 16,263 output tokens; dollar cost was unknown.
  See docs/VALIDATION.md for the failed mini diagnostic and scope of that evidence.
- No new paid model calls were made in this milestone.

The evaluation runner supports direct writing, a generic review loop, the full
harness and a no-revision ablation. It freezes inputs and records failures and
resource use. Reviewer forms remain blank until independently rated. There is no
controlled demonstrated improvement over a strong baseline, no independent
held-out multi-project study and no real-world acceptance or star-count result.

## 9. Remaining implementation and release work

1. Stable semantic claim ledger, scope-aware comparisons, complete claim coverage
   and field-level dependency invalidation.
2. Verified literature metadata and passage-level citation support.
3. Independent annotations/adjudication, statistics, stronger baseline calibration,
   held-out projects and study-level budget/deadline enforcement.
4. Native CLI backends, additional provider validation and richer terminal UX.
5. Chinese typography, automatic layout assessment and constrained repair.
6. More flexible repository ingestion, evidence metadata editing and improved
   researcher-decision resolution workflow.
7. Dependency locking across TeX/Python, broader OS testing, release automation and
   a selected license before a genuine public open-source release.
8. A research paper with validated comparative claims. The accompanying technical
   report is an honest system/engineering report, not that completed study.

See docs/research/HARNESS_DESIGN.md for the researched design and planned
comparisons, docs/EVALUATION.md for evaluation limitations, and docs/QUICKSTART.md
for executable usage. All remaining work is explicitly separate from shipped CLI
behavior.
