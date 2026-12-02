# Evaluation harness v0: isolated trials

This is an executable technical pilot, not evidence of writing superiority.

```sh
paperagent eval-init evaluations/mock.json --output deliverables/eval-mock
paperagent eval-run deliverables/eval-mock
# Resume: completed trials are reused, interrupted trials resume.
paperagent eval-run deliverables/eval-mock
# Explicitly retry failed trials with the same frozen budgets:
paperagent eval-run deliverables/eval-mock --retry-failed
```

`eval-init` freezes declared project files, effective configurations, code and
prompt hashes; removes prewritten project drafts; creates randomized trial order
and opaque IDs. Every repetition gets a fresh project and response cache. Paths
in `projects` resolve relative to the spec. The original projects are untouched.
The same directory cannot be reinitialized: use a fresh output for independent
repetitions. Only resume reuses calls. Changes to code, plan or frozen input
require a new evaluation. Checksums detect accidental changes, not a malicious
operator replacing both content and its checksum.

All four arms receive the same normalized evidence, context, profile and
bibliography. This evaluates writing/orchestration, not automatic raw-data import.
All use the same structured output interface, escaping renderer and generated
plots/tables. The latter are shared infrastructure, not a baseline achievement.

| Arm | Behavior |
|---|---|
| `direct` | One draft call; no outline, repair or review |
| `generic` | Draft then bounded review/revise with neutral baseline prompt; no protected-section or numeric-binding gate |
| `full` | Existing outline/draft/repair/build/review/protected-revise pipeline |
| `no_revision` | Existing outline/draft/repair/build, without review/revision |

Direct/generic prompts allow literal measurements and optional evidence tokens.
They do not inherit the production system prompt. Invalid output remains a
failure; it is not silently repaired by the full harness. Rendering still rejects
unsafe or unrenderable structures. The generic loop can terminate on manual-only
findings, and may end at the revision cap without a final review; its completed
status means a technically renderable candidate, not review approval. All arm
outcomes must be independently scored. Review policies remain a treatment
variable; no claim is made that this is an optimized strongest baseline yet.

`summary.json` retains every trial, including failures, usage, unknown costs and
attempt durations. Failed calls may lack actual usage; `usage_incomplete` marks
that, so reported tokens must not be treated as a complete bill. Resume adds
elapsed time to attempt history; paid calls are cumulative within the trial.
An exception type is stored for unexpected failures without copying possible
provider secrets. Interrupts persist state and are not scientific failures.
The process returns nonzero if any trial failed; success does not imply quality.

Only distribute `reviewer/` to reviewers. Each opaque directory contains the PDF
and a blank annotation form. Keep `plan.json`, `trials/`, `summary.json` and the arm
mapping separate. Forms contain null values, never fabricated ratings. Opaque
names remove explicit labels but do not guarantee blindness: wording, mock labels
or layout can reveal a condition. Mock texts remain visibly marked as mock.
Independent research evidence and author rubric must be supplied to reviewers
through a separate, equally available packet; it is not yet generated here.

For live use, create another spec selecting an enabled provider/model and explicit
budgets, then run `eval-run DIRECTORY --live`. This acknowledges possible API
costs; credentials are only environment variables. The current comparison fixes
writer and reviewer to the same model/settings. Calls and token ceilings apply
per trial, so multiply them by projects × arms × repetitions when planning total
cost. No global study-level dollar cap or overall wall-clock deadline exists yet;
request/compile timeouts and per-trial budgets do apply. Never treat an unset
price as free. This development step ran only mock trials.

Not implemented: separate claim-guard ablation, external-system baseline,
annotation ingestion/adjudication, independent factual grader, statistics,
held-out project collection, study-level budgets and a calibrated strong generic
baseline. See the design RFC before interpreting results or starting a
confirmatory study. Existing examples are development fixtures, not held-out data.
