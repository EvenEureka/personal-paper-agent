# Validation report — 2026-12-01

This report records observed engineering checks, not paper quality, acceptance probability or claimed time savings.

## Results

| Check | Observed result |
| --- | --- |
| Test suite | **27 passed in 7.67 s**, pytest on Python 3.12.14 |
| Packaging | sdist and wheel built with isolated setuptools build environments |
| Clean installation | Wheel installed into a separate fresh venv; `pip check` and CLI help passed |
| Clean real-data workflow | inspect → draft → build → export passed using the installed wheel |
| Export portability | Rebuilt plots with exported Python source; standalone latexmk/BibTeX recompiled the exported PDF in a separate directory |
| Retrieval sample | **8 pages, 20 mapped evidence records, 13 linked claim records, 6 vector plots and 6 generated table files** |
| Primary sample data | All five JSON snapshot hashes match the supplied provenance; included source-report hashes also match |
| Second project | Unrelated synthetic thermal CSV, author Alex Rivera; PDF contains its temperature values and no original author/HotpotQA text |
| Real model calls | **0**; OPENAI_API_KEY, ANTHROPIC_API_KEY and GEMINI_API_KEY are absent |
| Provider contracts | OpenAI, Anthropic and Gemini tested with intercepted HTTP responses; these are not live requests |
| Collaboration | Mock writer → build → mock reviewer passes; repeat run reuses completed stages |
| GitHub | Owner created EvenEureka/personal-paper-agent and explicitly selected public visibility; write permission verified. Initial integration-only creation was unavailable. |
| Cloud/Actions | Dev Container and GitHub workflows authored; Codespaces image build and remote workflow execution have not been performed |

Both fixture projects successfully produced PDFs locally (2/2 deliberately selected fixtures, not an estimated general success rate). Failure-injection tests are separate from that count: provider timeout and actual invalid-LaTeX failure both recover without repeating a completed outline. Missing evidence, stale inputs, corrupted PDF/claim artifacts and budget exhaustion stop the relevant operation.

The last retrieval run recorded about 1.39 seconds summed across its most recent phase records; cached stages and previous attempts mean this is **not** full development time or a throughput benchmark. Full test-suite time is recorded above. No elapsed-time savings claim is made.

## Checks and human review

The sample report has **zero errors, zero warnings, six manual-review entries**: visual/venue review, academic review and four paragraphs containing unbound numeric characters. The latter include identifiers such as F1, BM25 and model-version names; the detector intentionally requests review rather than deciding those are validated experimental numbers. Manual-review entries are not counts of completed human interventions; actual researcher intervention time/count has not been measured.

All eight pages were rendered and inspected as a contact sheet. A floating-figure/reference ordering issue was corrected with standard float barriers and a reference-page break; no conference font or margin changes were made. No obvious clipping or overlap was observed at that review scale. Figures, bibliography and author checklist still need final author review at reading size. The official NeurIPS checklist is not generated or automatically answered.

## Test scope

- Numeric evidence mappings, stable IDs, unknown metadata, conflicts, nonfinite values and path containment.
- Data edits update the bound prose, figure and table; missing files prevent export.
- Unknown evidence/citation IDs fail closed. Prompt-like text is escaped and cannot execute TeX shell commands. Unsafe bibliography controls are rejected.
- Failed calls consume budget. Resuming preserves completed outline calls; raising budget does not invalidate content. Unknown prices cannot pass a dollar-budget gate.
- Both a simulated compile failure and an actual undefined LaTeX command recover. Corrupt PDF/claims cannot be exported.
- Export rebuild, fresh project isolation, stale generated-asset cleanup, CLI init refusal to overwrite, new run history on changed input and nonexistent run-ID diagnostics.
- Mock collaboration and API wire-format contracts for all three providers.

## Still unvalidated or unimplemented

Live writing/review quality and provider model-specific JSON compatibility; a second real independent project; external citation verification; semantic/causal claim checking; full raw-trajectory statistical reproduction; automatic visual repair; official checklist completion; field-level minimal incremental rebuilding; a general editable method-diagram planner; Chinese PDF typography; pixel-cat branding. API prices are user-supplied estimates rather than verified billing. The original first-draft PDF is not treated as scientific ground truth.

The code is a bounded workflow agent, not a general autonomous research agent. No papers were submitted, emails sent, paid experiments run, or paid model workflow dispatched. Public repository publication was subsequently authorized by the owner.

## v0.2 writing-loop validation

The `agent/codex/writing-loop` implementation adds bounded review/revision and immutable history. Local validation: **45 tests passed in 19.21 seconds**. New tests cover accepted edits, protected facts and questions, review schema validation, response caching after rejection, no-progress termination, round limits, shared-budget stop/resume, revision timeout, compile failure after acceptance, history tampering and export consistency. The original 27 tests remain included.

An installed v0.2 wheel completed `refine → resume → export` on a clean synthetic project. The run used five mock calls: outline, draft, review, revise, review; resume added zero calls. The exported configuration pins the final accepted draft for a credential-free rebuild. The original retrieval sample still builds. Initial GitHub main CI had already passed the original 27-test suite; the new PR CI additionally exercises refinement, resume and export.

These tests validate orchestration, guards and recovery. The mock edit changes only a development label; it is not evidence of model writing quality. OpenAI was selected as the intended live writer, but the current environment has no OPENAI_API_KEY or selected model ID, so live validation remains pending. No paid model calls were made.

## Live OpenAI validation and fixes

After the environment secret became available, the API connection returned HTTP 200. The requested `gpt-6.2-luna` returned `model_not_found`; the owner selected the available `gpt-6-luna` instead.

The initial `gpt-4.1-mini` attempt generated a draft and PDF but stopped on an invalid reviewer structure. Inspection also found an incorrect description of automated judging as human judging and grouped citations that the parser did not understand. That attempt is **not** a validated deliverable. These observations led to strict OpenAI stage schemas, durable response caching before validation, project-specific forbidden-claim phrases, and grouped-citation support.

The first Luna draft repeated literal measurements beside evidence tokens. Strict numeric binding and `{{id:lo}}` / `{{id:hi}}` interval tokens now prevent those stale copies. Initial draft validation permits at most one bounded repair attempt. Successful calls use reported token usage to release conservative reservations; failed/unknown calls retain their reservation.

The corrected Luna workflow generated a fresh draft from evidence (the researcher-written draft was removed from its input), compiled it, reviewed it, corrected missing USD-per-question units, rebuilt it and reviewed again. It stopped as **needs_researcher**, with four manual findings about scope/control conditions, interpretation and citations. No error/warning findings remained. The output is a **7-page working draft**, not a publication-ready paper: related-work citations and researcher decisions remain outstanding.

The Luna validation ledger contains **8 live calls**, including the preceding three-call Luna attempt. It reports **120,046 input tokens and 16,263 output tokens**. The call cap was explicitly raised from seven to eight to finish the last review after the budget stop; earlier stages were retained. The separate mini diagnostic attempt used three calls, 43,723 input tokens and 3,192 output tokens. USD cost is **unknown**, because no verified price table was configured; these figures are token usage, not an invoice.

Local regression suite after the live fixes: **52 passed in 20.33 seconds**. Tests additionally cover strict JSON review contracts, retaining invalid responses without duplicate paid requests, grouped citations, project-specific claim restrictions, confidence-bound tokens, stale literal result rejection, token reservation release and one-shot initial-draft repair. The original deterministic retrieval sample also rebuilt successfully. All seven live PDF pages were rendered and inspected as a contact sheet; no obvious clipping/overlap was observed at that scale, while the table/figure placement remains conservative and sparse.

## Harness delivery verification

The delivery harness now exposes an offline `verify-export` command and includes
an HTML gallery of rendered pages in new exports. Regression suite: **56 passed
in 19.36 seconds**. Tests cover missing/corrupt files, manifest tampering, path
escape rejection and advisory permissions without automatic access widening.
The existing live Luna bundle also passed: 73 manifest files and 7 rendered pages.
These are technical delivery checks, not evidence of improved scientific writing.
The controlled comparison protocol is in `HARNESS.md`; no comparative study has
yet been executed.

## Evaluation harness v0

Regression suite: **63 passed in 28.54 seconds**. Seven new tests cover four-arm
execution, prompt separation, independent repetition caches, frozen-input change
rejection, failure retention and explicit retry, live opt-in before dispatch,
interruption recovery and completed PDF integrity. A CLI mock study ran two
repetitions of four arms: **8/8 completed, 0 failed**. Total mock calls were direct
2, generic 8, full 10, no-revision 4. Repeating eval-run added **zero calls**, and
its summary matched the original exactly. All reviewer forms remain unrated.
No live model calls, human ratings or comparative quality conclusions were made
in this step. Technical completion is not a measure of factual correctness.

## Terminal onboarding

Regression suite: **69 passed in 27.92 seconds**. Six onboarding tests exercise
init → run → read-only status → latest-run resume → export, a new run after input
changes, missing credentials before dispatch, evidence addition without duplicate
overwrite, terminal requirements, and wizard model configuration without secrets.
After the final diagnostics/default-directory changes, the onboarding suite also
passed (6 tests). An actual PTY wizard created a synthetic mock project, then
`doctor`, `run`, `status` and `export` completed with five mock model calls and one
accepted revision. No paid calls or native Claude Code/Codex login reuse occurred.

## Result discovery and explicit import

Regression suite: **76 passed in 27.75 seconds**. Discovery/import tests cover
read-only scans, explicit selection, stale source hashes, atomic failure, duplicate
mappings, escaped JSON pointers, conflicting conditions, CSV validation, ambiguous
JSON, path restrictions and bounded scans. Status now includes current review
findings. A real CLI sequence scanned a synthetic CSV, imported two conditions,
ran five mock calls and produced a three-page PDF. Both imported numeric values
were found in extracted PDF text, and every page rendered. This verifies import
and orchestration, not scientific writing quality; no paid calls were made.

## 0.3.0 traceability and independent installation milestone

Regression suite: **83 passed in 35.00 seconds**. Seven traceability tests cover
read-only evidence/prose/asset queries, modified and missing inputs, budget versus
scope changes, saved-claim tampering, append-only researcher answers, stale-answer
rejection and historical queries without changing latest. Exports now contain
verified trace and researcher-question records.

A 0.3.0 wheel was installed with dependencies into a fresh virtual environment.
Outside the checkout, with PYTHONPATH unset, its CLI completed init --demo →
doctor → run → trace → questions → resume → export → verify-export. Five mock
calls produced a three-page PDF; resume added zero calls. All 55 manifest files
and all PDF pages passed verification. Restrictive export permissions were
reported as an advisory preview warning. `pip check` reported no broken
requirements. A copied export rebuilt with OPENAI_API_KEY, ANTHROPIC_API_KEY and
GEMINI_API_KEY removed: zero model calls and exactly matching extracted PDF text.

The accompanying docs/report.tex is a technical implementation report, not a
controlled writing-quality study. No new live or paid model calls were made.

## 0.3.1 native CLI adapters

Local regression suite: **92 passed in 39.43 seconds**. Nine additional tests
cover both native command contracts, missing binaries, subprocess timeout,
sanitized failures, unexpected Codex tool events, response caching, rejection of
unsupported dollar budgets, and full writing/revision/resume for both transports
using controlled subprocess responses. Real subprocess stdin and timeout are also
tested. These tests do not imply live subscription/account access.

Installed flag/version inspection used Codex 0.172.0-alpha.2 and Claude Code
2.1.334. The cloud Codex CLI reports a ChatGPT login, but two bounded structured
smoke requests failed with authentication/network diagnostics; neither produced
an accepted response. Token usage and any remote charge for those attempts are
unknown. Claude was installed in a scratch directory for CLI inspection; no live
Claude account call was made. See NATIVE_CLI.md for limits and configuration.

## 0.4.0 equal peers and user-requested writing skill

Local regression suite: **125 passed in 58.61 seconds**. New tests cover actual
vector figure rendering, complete evidence coverage and separated scopes, local
unit checks, strict three-role signoffs, same-artifact unanimity, the packaged
TrustMem-derived writing skill, full team PDF build, completed resume without new
calls, partial failure recovery, bounded budgets, input edits during calls,
provenance/artifact tampering and a figure-peer-triggered second round.

A copied retrieval project ran `team --rounds 1` with mock models. It produced
six evidence-bound panels, two overview sheets and a compiled manuscript using
five mock calls. All three signoffs referenced the same artifact hash. It ended
`needs_researcher`, preserving manual/visual work; resuming added zero calls.
The mock manuscript does not demonstrate the new writing skill's prose quality.
The first retrieval overview was visually inspected as a development check, not
as a model visual-review result. The runtime peer reviewers receive text, plans
and checks, not image pixels.

The 0.4.0 wheel built and installed into a separate virtual environment. Outside
the checkout, with PYTHONPATH unset, it reported version 0.4.0 and loaded all three
role memories plus the 9,911-character writing skill. Existing single-writer tests
remain passing. Team ordinary export integration is not implemented.

The user's complete TrustMem structural notes were read and transformed into
versioned skill/rubric resources. The original paper was not independently
verified, and its numbers/findings were not copied into new research. Figure and
writer reference libraries are limited curated resources, not comprehensive
learned memory. No live/paid provider calls or scientific quality comparisons
were made for this milestone. Three equal roles do not imply independent errors
or publication-level writing quality.

## 0.5.0 complete role skills and paper artifact contract

Regression suite: **137 passed in 57.57 seconds**. Every peer loads a complete
packaged SKILL.md/rubric, injected into real request construction and frozen in
run provenance. Tests inspect those actual payloads/system prompts, not only file
existence. The paper contract links bound sentences to original scalar/interval
pointers, source hashes, units and planned figure IDs and enters all three reviews.

New tests cover contract coverage, unknown IDs, provenance, interval pointers,
hash changes and read-only audit. An adversarial controlled-response case has all
three mock peers accept a manuscript omitting supplied evidence; the deterministic
coverage gate still blocks delivery. Another case changes source data after review
and audit reports stale. Corrupt contract files are rejected. This tests mechanical
constraints, not scientific quality or every possible unbound assertion.

A real CLI mock demo generated a paper, five role calls and three same-artifact
signoffs. `team-audit` returned its claim/figure/source links and retained
needs_researcher/manual review. No paid model call, new empirical claim or
matched quality comparison was performed. Figure/checker skills explicitly state
that text-only signoff cannot establish rendered-image quality. The differentiated
harness proposal is now partly executable; matched three-peer comparative efficacy
remains untested.

The 0.5.0 wheel was independently installed with no dependency changes. Outside
the source checkout and with PYTHONPATH unset, all three complete skills loaded
(figures 15,425; writer 12,175; checker 7,364 characters), and the installed
`team_audit.audit` returned the saved demo's two explicit claims and
needs_researcher status without a provider call.
