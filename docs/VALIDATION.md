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
