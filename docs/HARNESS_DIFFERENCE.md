# What the paper harness adds to specialist skills

A writing skill describes how to write. A multi-agent library routes messages to
specialists. This harness additionally decides which paper artifacts are valid,
what each decision reviewed, when an edit invalidates it, and what can be resumed
or delivered. Those are executable product behaviors, not properties obtained by
naming three agents. They use ordinary engineering techniques; this document makes
no claim that they are unique inventions or improve scientific writing by default.

## Equal roles, explicit shared objects

The figures, writer and checker peers each load a versioned role skill and a
curated reference-memory bundle. A deterministic scheduler handles their work;
there is no master LLM. Equal authority means each peer can reject the same draft
bundle, not that they may overwrite one another's files or run without limits.

The shared paper contract connects these objects:

```text
source snapshot and field pointer
            ↓
evidence ID, value, unit, scope, supplied uncertainty
            ↓                         ↓
bound manuscript claim         figure-plan panel
            ↓                         ↓
section location               rendered vector/PNG asset
            └─────────────┬───────────┘
                   checks + artifact hash
                         ↓
               three role review records
                         ↓
            revise / needs researcher / acceptance gate
```

The graph covers explicit evidence bindings and declared figure membership. It is
not a complete extraction of every scientific claim. A binding can preserve a
number while its sentence draws a wrong conclusion; a panel can be technically
valid while its comparison is scientifically weak. Missing semantic relationships
must remain unknown rather than being invented by the graph builder.

## Behavior beyond message delegation

| Mechanism | What code enforces | What it does not establish |
|---|---|---|
| Paper contract | Explicit evidence, bound claim, section and panel relationships can be inspected together | Complete claim coverage, entailment or valid causal interpretation |
| Evidence-driven rendering | Numeric marks and supplied intervals come from mapped observations; invalid IDs or incompatible panel units/scopes are rejected | Attractive design or a fair experimental comparison merely because a plot compiles |
| Frozen role skills | The role instruction/rubric and reference data used by a run are recorded and included in its provenance | A comprehensive literature memory, fine-tuning or guaranteed compliance with every semantic instruction |
| Same-artifact review | Each role's signoff is attached to the same artifact hash; changed saved artifacts invalidate reuse | Three independent human opinions or immunity to correlated model mistakes |
| Equal veto | A reject/researcher decision cannot be outvoted by the other two; deterministic errors cannot be waived by unanimous model agreement | Proof that an accepted working draft is scientifically correct |
| Review ledger | Findings, role, target artifact and decision remain inspectable across rounds | Automatic resolution of a scientific question by changing its wording |
| Bounded revisions | Fixed rounds and shared call/token budgets; protected factual content is checked during revision | Exactly-once remote execution, native-CLI billing control or unconstrained self-improvement |
| Recovery | Durable model responses, stage hashes and round records permit safe reuse; stale inputs/signoffs block continuation | That every crash is free of duplicate-charge risk |
| External evaluation | Frozen trials can retain failures, usage and reviewer packets separately from model consensus | A completed or independent scientific quality evaluation |

Current team reviews receive text, figure specifications and deterministic checks,
not image pixels. Visual review remains an explicit human task. The ordinary
single-writer workflow's export verifier must not be confused with complete team
export support; team recovery uses `team --run-id` as documented in
[PEER_WORKFLOW.md](PEER_WORKFLOW.md). Legacy trace/impact are conservative at file
level, not minimal field-level dependency rebuilding.

The new paper contract and review ledger are engineering artifacts, not new
experiments. The latest validation record must say which behaviors were tested;
adding a document or schema alone is not evidence that the complete path ran.

## A concrete failure that the harness should catch

Suppose a writer reports a supplied accuracy as an unqualified number, a figure
labels it as percentage points, and a checker reviewed the previous draft. A
message-only workflow can retain three plausible-looking outputs. Here, the unit
checks and panel contract expose inconsistent meaning, and the artifact hash
prevents reusing the checker's old signoff. The run asks for revision or researcher
input. This example is a behavioral requirement, not a measured quality result.

Conversely, all three peers could agree on an unsupported causal interpretation
whose numbers and hashes are consistent. The current code cannot prove that claim
false. That is why acceptance, visual review and independent scientific evaluation
are separate concepts.

## Falsifiable comparison, not a three-agent success story

The key baseline is **generic multi-agent cooperation using the same three roles,
role skills, models, input evidence, rendering capability and maximum budgets**.
Do not compare a well-funded three-peer harness only with one cheap API call and
attribute all improvement to the harness.

Freeze the following before evaluation: held-out projects, eligible input files,
model versions/settings, prompts/skills, call/token limits, revision opportunities,
randomized order, rating rubric and failure policy. Give the generic baseline the
same accessible evidence and renderer; remove the contract/hash/veto enforcement
under test, not basic scientific writing advice or safe text escaping. Report
actual resource use as well as ceilings. Different actual token use is a measured
trade-off, not an assumed match. Include failed and blocked runs in denominators.

| Hypothesis | Measurement | Observation that fails to support it |
|---|---|---|
| Contracts reduce evidence/units errors | Independent claim-level source audit, with missing claims counted | No lower error burden, or apparent gain only from omitting results |
| Hash-bound review prevents stale acceptance | Predetermined mutations of draft, evidence or plotted assets after review | A stale signoff still permits completion |
| Equal veto improves defect handling | Seeded supported defects and false-alarm rate, plus unresolved-run rate | Defects remain accepted, or excessive blocking cancels any practical benefit |
| The full workflow helps researchers | Blind manuscript ratings and measured correction time at reported cost | No useful reduction in correction effort or quality gain at acceptable cost |

Add ablations for contract checks, hash/veto gates and role skills without silently
changing other settings. Distinguish fault-injection engineering tests from real
writing-quality experiments. Independent evaluators need the same evidence packet
and must not be replaced by these same three producing peers. Annotate ambiguous
claims, adjudicate disagreements, report uncertainty and disclose correlated data,
shared examples/checkpoints and any model-selection tuning.

The existing four-arm evaluator does not yet execute this matched generic-three-
peer protocol. This is the planned falsification study, not a reported outcome.
No superiority, acceptance-rate improvement or time saving is established by the
current implementation or by the presence of these three roles.
