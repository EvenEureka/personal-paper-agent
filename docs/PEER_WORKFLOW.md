# Three equal paper specialists

This workflow implements the user's requested figures, writer and checker roles.
There is no supervising LLM. A deterministic scheduler manages versions, budgets,
hand-offs and acceptance; it does not give one role final editorial authority.
Each role can block the exact same proposed artifact bundle. Unanimity is required;
there is no majority override or silent conflict resolution.

## Protocol and commands

The `team` command is separate from the existing single-writer workflow:

```sh
paperagent team ./my-project --rounds 1
# A generating API/native backend requires explicit live opt-in:
paperagent team ./my-project --rounds 1 --live
# Continue a saved team run using its printed identifier:
paperagent team ./my-project --rounds 1 --run-id TEAM_RUN_ID --live
```

Configured model settings and project budget apply. Use a mock project for the
first command when no live call is intended. Ordinary `resume` and `export` are
not yet team-run interfaces. Do not infer that integration or live account access
has passed merely because the command is documented; see the current test report.

Each bounded round (one to three) uses up to five role requests: a figure plan,
a manuscript draft, then separate figures/writer/checker signoffs. All three
signoffs assess the same frozen artifact hash and have equal veto rights. Subsequent
rounds receive the prior draft and feedback; they cannot invent experiments to
resolve a rejection. Existing shared call/token budgets can stop the run before
its requested round count. Paid/native failures are not a reason to expand the
budget automatically. Calls may be sequential for budget/cache consistency;
equal authority does not require concurrent network execution.

The model reviewers receive text, figure specifications and available checks.
This is **not visual inspection of rendered pixels** and not three independent
human reviewers. Technical peer consensus cannot certify scientific validity,
venue readiness or layout quality; visual/manual checks remain visible and can
require researcher attention. A manual finding or researcher verdict is not
silently overridden by two accept votes.

## Responsibilities

| Peer | Creates or owns | Can reject |
|---|---|---|
| Figures | Evidence-linked panel grouping, captions, units and scientific visual communication | Misleading comparisons, unsupported caption claims, unclear units or scope |
| Writer | Argument structure, clear prose, evidence-bound results and limitations | Unclear contributions, unsupported interpretation, text/figure inconsistency |
| Checker | Independent comparison with evidence and deterministic check findings | Numeric/scope/unit defects, unsupported methods, missing validity qualifications |

Models propose structured text or plans. The deterministic renderer draws actual
evidence values; model-authored Python, TeX or shell scripts never execute.
Signoff schemas require accept/revise/researcher plus structured findings. A role
prompt or an accept response does not establish top-conference quality.

## Memory and the requested writing skill

Role memory lives in packaged, versioned `knowledge/*_memory.json` records. It is a
small curated reference library with sources and limitations, not "all good papers",
not model fine-tuning, and not an automatically accumulated database of user data.
Memory is supplied as reference data; it cannot authorize tools or override the
fixed task constraints. New reusable rules require reviewed repository changes.
No raw paper images are copied into this starter library.

The writer also loads the explicitly requested
[trustmem-writing skill](../src/paperagent/skills/trustmem-writing/SKILL.md) and its
[structured rubric](../src/paperagent/skills/trustmem-writing/rubric.json). These
are derived from the user's `TRUSTMEM_FLOW` notes, including the notes' criticism
of weak experiments. The original paper was not independently verified here, and
no conference/venue attribution or source result is imported into new writing.

The enforced writing remit is:

- **Problem → two-directional gap → insight → design → evidence.** A missing
  causal explanation and a hidden intermediate failure are hypotheses unless
  project evidence establishes them.
- **Six introduction functions:** setting/question, supplied motivating example,
  gap, insight, component-to-gap mapping, supported results preview.
- **Related-work taxonomy:** each supported category ends with a fair contrast;
  missing verified literature stays a question.
- **Auditable methods:** define analysis units and fixed components; connect each
  component to its gap and relevant experiment.
- **Claim/experiment map:** claim, baseline, fairness, metric/unit/denominator,
  failure criterion, evidence, uncertainty and open gaps. Proposed failure criteria
  must not be described as preregistered facts.
- **Results:** task, result, uncertainty, interpretation; show unfavorable findings
  and missing controls, not only winning cells.
- **Consistency and validity:** reuse evidence bindings for headline values,
  preserve source/recomputed/figure-estimated/inferred distinctions, and discuss
  threats to core claims rather than replace limitations with future work.

These are generation/review requirements, not a claim that deterministic code
proves their semantic fulfillment. The draft schema remains abstract/sections/
questions; the claim map may be expressed in prose and questions rather than a
separate machine-verifiable ledger. Missing ablations, baselines, measurement
validation and statistical details must be exposed, never invented to fill slots.

The general writing reference library includes the official
[NeurIPS checklist](https://neurips.cc/public/guides/PaperChecklist) for scoped
claims and transparent limitations, and
[Simon Peyton Jones's author-hosted resource](https://www.microsoft.com/en-us/research/academic-program/write-great-research-paper/)
for explicit contributions, evidence and reader-focused explanation. These were
opened on 2026-12-02. Their advice does not become scientific evidence for a user's
paper, and current venue instructions still require separate verification.

## Validation boundaries

Mock and controlled-response tests can establish routing, equal-veto handling,
artifact consistency, budget behavior and deterministic rendering. They cannot
show that multiple models write better, that agreement is independent, or that
all three peers actually inspected a visual artifact. A credible quality study
still needs matched inputs, fair resource accounting, failure retention, stronger
baselines and independent annotations across held-out projects.

## Per-role models and saved artifacts

By default all roles inherit `model` in `paperagent.json`. Optional `team` entries
merge per-role provider/model settings, for example:

```json
"team": {
  "figures": {"provider": "openai", "model": "YOUR_ENABLED_MODEL"},
  "writer": {"provider": "claude-cli", "model": "YOUR_ENABLED_MODEL"},
  "checker": {"provider": "openai", "model": "YOUR_ENABLED_MODEL"}
}
```

This configuration does not authenticate those providers, increase budgets, or
claim their live operation was verified. All roles share the configured budget.
A new run freezes input hashes, role models, installed reference memories and the
writing skill. Resume permits an explicitly changed budget but rejects changed
research inputs, role settings, code, skill or round count. It checks stored
provenance and round artifacts before reusing signoffs; changes during execution
also block completion. Finished resumes add no model calls.

Each round stores its draft, claim links, figure plan, PDF/TeX/vector plots,
checks, each role's signoff and the aggregate decision. Signoffs refer to the same
artifact hash. A working draft with manual/visual checks remains
`needs_researcher`; exhausted actionable revisions are `blocked` and the CLI exits
nonzero. Unit omissions in protected methods/limitations require researcher input,
since the revision guard does not silently rewrite those sections.

## Complete skills and independent paper audit (0.5)

All three peers now load their complete packaged procedure and rubric:
`scientific-figures`, `trustmem-writing`, and `paper-checker`. Instructions are
actually included in the role request, not merely linked in documentation. All
procedures, rubrics and reference memories are frozen with the run. Changing any
of them invalidates resume; it does not silently upgrade old approvals.

Before review, `paper-contract.json` links explicit bound sentences and section
locations to evidence IDs, original value/interval pointers, units, file hashes
and planned figure IDs. Its identity is included in the reviewed artifact hash.
Each peer receives this contract. Invalid evidence/figure references fail closed;
missing source provenance and unmentioned declared evidence produce non-waivable
checks. Unmentioned evidence is a request to resolve coverage, not permission to
invent a result or pad prose. An explicit inclusion-policy editor is not yet built.

```sh
paperagent team-audit ./my-project
paperagent team-audit ./my-project --run-id TEAM_RUN_ID
```

This independent read-only command makes no model calls and does not update
`latest`. It checks saved provenance, artifact files, the contract identity and
peer signoffs, then compares current research inputs with the saved snapshot.
It returns JSON containing the contract, peer verdicts, findings, changed inputs
and a `deliverable` flag. Staleness is a reported condition, not a command error;
consume `status` and `deliverable` in scripts. Corrupt artifacts are command errors.
An old 0.4 run lacks the contract and requires a new run for this audit.

The contract builder records supplied source hashes; runtime/audit perform the
freshness checks. Source links do not prove semantic entailment or verify the
original experiment. These controls catch accidental corruption and stale files,
not an attacker deliberately rewriting every file and its hashes. Visual review
still requires a separate human/vision path. See [HARNESS_DIFFERENCE.md](HARNESS_DIFFERENCE.md)
for implemented differences and a proposed matched generic-multi-agent evaluation.
