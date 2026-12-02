# personal-paper-agent-harness

The system is an LLM plus an external, domain-specific harness. The existing
`paperagent` CLI is the entry point; this name describes its architecture, not a
new upstream dependency. Model adapters generate structured proposals. The
harness owns evidence access, schemas, tool execution, state, budgets, validation,
revision acceptance, recovery and delivery. Models do not execute imported code.

Pipeline: inputs → evidence inspection → outline → draft → deterministic checks
→ PDF build → review → bounded revision → delivery verification. Manual research
questions stop at `needs_researcher`; a working draft is not a scientific approval.
GitHub controls code versions and CI; it is not the runtime harness itself.

Implemented: project isolation, input/output hashes, explicit claim bindings,
provider adapters, schema contracts, durable response cache, call/token budgets,
limited retries, immutable revision history and credential-free export rebuilds.
`verify-export DIRECTORY` independently checks manifest integrity and renders every
PDF page, without loading project state or invoking a model. Exports include
`preview.html` and page PNGs as a PDF-viewer fallback. Permission warnings are
advisory: the harness does not automatically expose research files to other OS
users. Successful rendering cannot guarantee that a particular app preview works.
Manifests detect changes, not malicious replacement of both files and manifest.

## Evaluation protocol: hypothesis, not a result

Hypothesis: with the same model and completed experiment inputs, the harness
reduces unsupported numerical claims and unusable deliveries, without unacceptable
loss of writing quality or increases in human effort and cost.

Compare paired runs on held-out projects:

- A: direct LLM writing, given the same evidence/context and output requirements.
- B: the same LLM with the complete harness.
- C (ablation): the same harness without iterative review/revision, retaining
  evidence and rendering checks. Additional guard ablations can follow.

Freeze model ID, input snapshots, prompts, provider settings, allowed information,
call/token ceilings, wall-clock limits and evaluation rubric before collecting
results. Record actual usage; a shared ceiling does not imply equal consumption.
The direct baseline receives a documented deterministic compilation opportunity
and its logs; do not intentionally handicap it with incompatible output formats.
Report both final quality and resource use. Run multiple independent repetitions
per project and retain failures/timeouts in the denominator. Predeclare project
selection, primary outcome and sample-size rationale before confirmatory runs.
Keep development examples separate from held-out evaluation projects.

Primary outcome: unsupported or incorrect quantitative claims per adjudicated
quantitative claim, assessed against source evidence by reviewers blind to arm.
Also report projects with any such error, so fewer claims cannot masquerade as
better grounding. Check omissions of required results and coverage separately.

Secondary outcomes: valid citation keys AND independently verified citation
support; clean PDF compilation and page rendering; independent blind ratings of
clarity, coherence and methodological fidelity; researcher correction time and
edit count; API token/cost use, elapsed time, failure and recovery rates. Harness
self-checks are diagnostic measurements, not the independent quality judge.

Randomize presentation order and hide model/harness labels in review copies.
Use at least two reviewers with disagreement adjudication. Analyze paired project
results and uncertainty at the project level; pages and claims within a paper are
not independent experiments. Publish failures, trade-offs and confidence intervals,
not only selected successful PDFs. Claim superiority only for measured outcomes.

Current evidence: one live OpenAI project and synthetic regression fixtures.
There is no controlled baseline, held-out multi-project study, blinded judgment,
or demonstrated causal improvement yet. Claude/Gemini adapters are implemented
but their live comparative performance has not been established. An initial isolated trial runner and opaque reviewer packets now exist; see
EVALUATION.md. Independent annotation ingestion, adjudication and statistical
analysis remain to implement. The protocol is not a completed quality experiment.

## Research-based design RFC

See [research/HARNESS_DESIGN.md](research/HARNESS_DESIGN.md) for primary sources,
closest prior work, current-code gaps, proposed claim ledger and execution
contracts, strong baselines, fault studies and implementation acceptance criteria.
It distinguishes implemented features from proposed work and makes no superiority
claim from the existing single-project live run.
