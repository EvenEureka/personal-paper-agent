# Retrieval writing case: direct LLM versus harness

Executed 2026-12-02 UTC on development example `examples/retrieval`, using
OpenAI `gpt-6-luna`, one trial per arm. This is an exploratory, unblinded developer
case analysis, not evidence of general writing superiority. No ratings or
independent review results have been invented.

## Protocol

The existing evaluation runner froze declared inputs, code/prompt hashes and
removed the prewritten draft. Both arms received the same normalized evidence,
context, profile and bibliography keys, and shared the structured output interface,
figures/tables and PDF renderer. Direct used one draft call; full used the domain
outline/draft/validation/repair workflow, with review and at most one revision
planned. Each trial had a ceiling of seven calls, 300,000 tokens, no retries and
10,000 requested output tokens per call. Trial order was randomized with seed 42.
These are development inputs, not held-out data. Additional calls and prompts are
confounded with harness features; this does not isolate individual mechanisms.

## Observed results (including failure)

| Measure | Direct | Harness |
|---|---:|---:|
| Actual API calls | 1 | 3 (outline, draft, repair) |
| Reported input tokens | 13,791 | 44,316 |
| Reported output tokens | 3,421 | 5,963 |
| Original trial status | Failed at PDF compilation | Failed at PDF compilation |
| Original elapsed seconds | 27.16 | 43.57 |
| Evidence-token occurrences in abstract/body | 0 | 48 |
| Distinct bound evidence IDs | 0 | 20 of 20 |
| Researcher questions in draft | 3 | 4 |
| Pages after renderer-only recovery | 8 | 8 |

Both original trials failed on Unicode minus U+2212 in model prose. The shared
escaping function now emits a controlled math-minus macro, preserving the sign
and escaping model-authored TeX. A real compilation regression test covers this.
The two already-generated drafts were rendered into separate recovery directories
with the same fix, without additional model calls or text edits. Original trial
results, frozen plan and failed logs remain unchanged. Recovery is **not** a
completed full-harness trial: neither model review nor protected revision ran.
Dollar cost is unknown (no verified prices configured), not zero. Reported token
usage is complete for these four completed API calls.

## Concrete paper differences

Both drafts reproduce the main HotpotQA single-round contrast as 8.9 F1 points
and the agent contrast as 1.0, with intervals 6.1–11.9 and −0.4–2.5 respectively.
Both avoid interpreting an interval crossing zero as a clear positive effect.
The harness draft stores these as `{{hotpot_S}}`, `{{hotpot_A}}` and endpoint
bindings: the renderer obtains values from declared source pointers. The direct
draft writes literal values. Literal values being unbound does not mean they are
wrong; bindings being present do not prove the surrounding interpretation.

Both drafts acknowledge automated BrowseComp-Plus judging, pending human
adjudication, aggregate-only evidence, and timing/backend drift limitations.
Thus this run does not demonstrate that the harness uniquely prevents those
errors. The harness explicitly calls C1 an additional-budget, non-cost-matched
control. However, its BrowseComp-Plus body omits percent units for accuracy and
USD units for per-question generator cost. The direct body supplies both. The
shared generated tables do label units, but this does not repair ambiguous prose.
The harness's deterministic validators accepted that omission; evidence binding
alone is insufficient. This was an unblinded inspection, not an exhaustive
factual audit or a numerical quality score.

## What this establishes and what remains

This case establishes inspectable evidence linkage and exposes a real shared
rendering defect. It establishes neither superior writing nor reliable full-loop
completion. Next evaluation should use a new frozen plan after the renderer fix,
complete review/revision, add equal-budget generic review and ablations, and use
multiple held-out projects with independent claim-level assessment. Unit clarity
needs explicit checking; manuscript coverage and semantic interpretation need
independent assessment. No repeated paid trials were run to select a winner.

Reproduction: create a spec pointing to `examples/retrieval` with arms
`["direct", "full"]`, repetitions 1, seed 42, the model and limits above, then:

```sh
paperagent eval-init SPEC.json --output NEW_DIRECTORY
paperagent eval-run NEW_DIRECTORY --live
```

New model samples are not guaranteed to reproduce wording or outcomes. Original
live artifacts remain outside Git; only this aggregate implementation record is
committed.
