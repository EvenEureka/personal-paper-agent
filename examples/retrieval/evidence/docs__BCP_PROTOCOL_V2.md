# BrowseComp-Plus protocol, version 2 (supersedes `docs/BCP_PROTOCOL.md`)

Written 2026-11-13 after an external design review by Codex (gpt-6-astra, xhigh; verdict RUN WITH CHANGES; record in
`docs/bcp/design_review_codex.md`). Version 1 was never run on `bcp_dev150`. Setting unchanged: official corpus and
judge prompt, k = 5 documents per search shown as their first 512 tokens, T = 20, controller w1, answerer p1,
generator gpt-6-luna (effort low), judge gpt-6.1-terra.

## What the review changed

- Version 1's A1x bundled two changes (skip shown documents; candidate depth 50 → 200). The replay shows depth does
  most of the work (3 newly exposed failures without skipping, 4 with). Dropped from the paid study, with A1xs.
- The stall notice (A1s) is a narrow variant of RAAC and is not in the main study. Its `bcp_smoke10` traces are
  reported descriptively only.
- The pilot points one layer earlier: changing BM25 parameters alone puts 4 of luna A1's 13 never-in-candidates
  failures into the top-50 at unchanged queries. Query–retriever matching is the layer to test, and it can be
  screened for free first.
- A +0.04 threshold is below what 150 or 300 questions can resolve (about 0.09 and 0.06). Seven arms on the
  development split was poor use of it. Replicates are needed on both sides, not only the baseline.
- k = 10 and T = 30 are not cost-matched to anything; they are "more budget" controls and are reported with actual cost.

## Stage 0 — free screens on `bcp_pilot40` logged queries (all 40 trajectories, successes included)

Each screen replays the logged queries and reports: gold newly in the top-50, gold newly displayed, gold exposure
**lost**, and whether the answer-bearing passage is visible (string heuristic, labelled as such).

| screen | change |
|---|---|
| R | BM25 k1 = 1.5, b = 0.75, then the existing reranker over M = 50, k = 5 |
| P | quoted phrases as a soft boost with bag-of-words fallback (never a hard filter) |
| W | display the 512-token window chosen by the query instead of the document prefix (chosen without gold) |

Before any screen outcome is examined, P's phrase parsing, boost weight, fallback and M = 50 candidate construction,
and W's tokenizer, window scoring and tie-breaking are frozen in code and committed.

For R and P, compute newly gold-exposed questions minus questions losing gold exposure across all 40 luna A1
trajectories. Pass requires net gain ≥ 3 and loss of gold exposure on at most one baseline-correct question. The
passing screen with the largest net gain is selected; ties go to R. W is eligible only when neither R nor P passes;
the same thresholds (≥ 3 net gain, ≤ 1 baseline-success loss) are then applied to answer-string visibility, explicitly
a heuristic, rather than to gold-document display. If nothing passes, no paid study is run and that is the result.
This is an exploratory screen, not evidence of an accuracy effect.

## Paid arms

| arm | definition |
|---|---|
| B | current A1 |
| M | B with the selected mechanism, nothing else changed |
| C | B with T = 30: an additional-budget control, not cost-matched |

1. **Pilot** (20 pre-specified pilot questions: the first 20 of `bcp_pilot40`): two fresh draws each of B and M, one
   of C. Purpose: check the mechanism fires as intended in live runs, and measure cost and run-to-run disagreement.
2. **Development** (`bcp_dev150`): B, M, C once each; B and M repeated on a pre-specified 30-question subset (first 30
   in split order). Reported: the chain candidate inclusion → document displayed → answer passage visible → judged
   correct, rounds, cap stops, tokens, USD, reranker pairs.
3. **Advance rule** (a resource-allocation rule, not a significance test): the first draw on all 150 questions is
   used; repeats are a stability analysis. Advance only if the selected screen's exposure metric improves and
   accuracy(M) − accuracy(B) ≥ max(0.06, 2.8·sqrt(d/300)), where d is the fraction of questions whose binary
   correctness differs between B and M. Otherwise the development result is reported as inconclusive and
   `bcp_final300` stays unused.
4. **Confirmation** (`bcp_final300`, once): B, M, C. Primary M − B; secondary M − C; paired bootstrap over questions
   (5,000 resamples, seed 20261112), 95% intervals, with actual cost per question. Higher accuracy than C is claimed
   only if the 95% lower bound for M − C exceeds zero. "Non-inferior accuracy within three points at lower generator
   cost" is claimed only if that bound exceeds −0.03 and the paired 95% upper bound for cost(M) − cost(C) is below
   zero. The margin is a stated willingness to trade three points for savings, not a power calculation: at equal true
   accuracy, 300 questions have roughly 27% power to establish it, and an inconclusive result is accepted as such.

## Other controls

Fresh draws never replay the generation cache (distinct cache namespace per draw). Judge: a blind human check of
treatment-discordant judgments is owed by the team before any claim; the 40/40 check so far was by another LLM.
Scope of any claim: gpt-6-luna, one benchmark.

## Budget (hard caps)

Pilot $3, development $11, confirmation $22, contingency $4: $40, replacing the $25 stated in `docs/BCP_REAIM.md`.
Confirmation funds are reserved before development starts. Project total stays under $120. Projected completion cost
is checked before each split is opened. A cap-interrupted stage is incomplete: missing trajectories are neither scored
as failures nor selectively dropped.

## Addendum, 2026-11-13 — after Stage 0 and the pilot, before `bcp_dev150` is opened (external review round 3: GO WITH EDITS)

Stage 0 selected R (BM25 k1 = 1.5, b = 0.75 with the existing reranker): gold newly displayed on 4 of 40 questions,
lost on 0. Arm M = B + R.

**Prior exposure and scope.** All 830 questions contributed to earlier aggregate BM25 parameter comparisons
(`docs/BCP_NOTES.md`). Development and confirmation are prospective closed-loop evaluations, not data untouched by
retrieval diagnostics. P's specification followed inspection of a related phrase analysis and is exploratory. The
study tests BM25 parameter sensitivity against additional search allowance; it does not establish retrieval-method
novelty or superiority to optimized sparse or dense retrieval. B uses the benchmark's official BM25 parameter values;
it is a benchmark reference, not an optimized sparse baseline. With queries fixed, changing BM25 parameters exposed
gold on four additional questions; this establishes sensitivity to retrieval parameters, not exclusive responsibility
of the retriever.

**Development reporting.** Report paired accuracy and generator-cost differences for M − B, M − C and C − B regardless
of advancement. Report exposure gains and losses separately. For C, distinguish evidence first exposed by round 20
from evidence first exposed in rounds 21–30, and report the latter rounds' incremental cost. Because the remaining
budget is visible to the controller, these are descriptive trajectory measurements, not causal estimates of appending
ten rounds to B. The reranked M = 200 replay is reported as a descriptive depth reference.

**Trace retention.** Preserve reconstructible model-visible histories, per-round queries, candidate ranks and scores,
displayed text, per-call usage / cache / latency records, and immutable model, prompt and index versions, including
C's state after round 20. Additional retrieval replays are descriptive and cannot trigger reselection.

## Addendum, 2026-11-30 — Confirmation on `bcp_final300`, before the split is opened

**Decision.** Development met the advance rule (d = 0.187, threshold 0.070, gain +0.080, gold displayed 102 → 111;
`docs/bcp/v2_development.md`). The confirmation was not run on 2026-11-13 for budget and scope reasons. On 2026-11-30
the project owner raised the hosted-model budget and asked for the confirmation. It is run as specified in "Paid arms", item 4, with all three arms. Nothing about the arms changes.

**Arms and run.** B1, M1, C1 of `configs/bcp_v2_luna.yaml` (gpt-6-luna, effort low; B = official BM25 parameters +
reranker, T = 20; M = B with BM25 k1 = 1.5, b = 0.75; C = B with T = 30), all 300 questions of `bcp_final300`, one
draw per arm, run id `bcp_v2_final300`. Cache namespaces as in Development; the questions are new, so no completion
is replayed. Judge: gpt-6.1-terra, same prompt and settings as Development.

**Code changes since Development** (neither changes an arm): `agrag/agent/llm.py` now sends an identical request once
when several callers issue it at the same time; `agrag/retrieval/stack.py` gained a hybrid first-stage variant that
these arms do not use (the `k15b75` variant path is unchanged; test suite 224 passed).

**Analysis (unchanged from item 4).** Primary M − B accuracy; secondary M − C; paired bootstrap over questions, 5,000
resamples, seed 20261112, 95% intervals. Report actual cumulative generator spend and actual spend per question,
alongside paired uncached-equivalent trajectory-cost contrasts using the Development definition. The claims about C
keep their stated conditions (lower bound of M − C above zero for "higher accuracy"; above −0.03 with the cost upper
bound below zero for non-inferiority at lower cost). Reported in addition, descriptive: for each contrast the questions
rescued (reference wrong, arm right) and lost, how many rescued questions display a gold document absent from the
reference arm's whole trajectory (compared as sets of displayed gold-document ids), mean search rounds with interval, the exposure chain, cap stops, and C's rounds 21–30.
Script: `scripts/bcp/v2_dev_report.py --run bcp_v2_final300 --rep-run none --split bcp_final300 --out
artifacts/bcp/v2_final.json`.

**Prior exposure.** As stated in the 11-13 addendum, all 830 questions entered earlier aggregate BM25 parameter
comparisons; `bcp_final300` has had no closed-loop agent run. The result is reported as a prospective closed-loop
confirmation on questions not previously run by any agent.

**Budget.** Development cost $0.0230 per question and arm on average ($10.36 for 450 trajectories); projected
confirmation generator cost $20.7. Generator cap $26.00 (the $22 confirmation allowance plus the $4 contingency),
judge cap $0.50. Judging runs only after `scripts/bcp/final_gate.py traces` confirms 900 trajectories (the exact 300
ids, unique, per arm; no infrastructure failure), and the report only after `final_gate.py judged` confirms 900
resolved, current judgments; the report itself refuses to compute any outcome otherwise. If the generator cap
interrupts the run, it is completed once, in the same run and cache namespaces, by one further invocation capped at
$6.00, using `scripts/bcp/dev_resume.py prepare|verify bcp_v2_final300 bcp_final300 final300_resume_backup`
(budget-refused traces removed, every kept line verified byte-identical); no outcome is computed in between. A stage that is still incomplete after that is reported as incomplete: missing
trajectories are neither scored as failures nor dropped selectively.

**Still owed by the team before any claim:** the blind human check of treatment-discordant judgments. The sheet of
discordant question ids is produced with the report; question, answer, query and document text stay out of the
repository.

**Design review (Codex, same thread, before the split was opened).** Arms identical to Development (resolved
configuration differs only in the spend cap); the 300 ids are unique and disjoint from pilot and Development; no
Development completion can replay; the single-flight change alters no payload or hash and has no deadlock path; the
`k15b75` path is unchanged. First verdict NO-GO for three blockers, all fixed above: outcome estimates possible on an
incomplete stage, the stock wrapper running evaluation after a cap stop, and a resume script hard-wired to
Development. Also fixed: document-level definition of "newly displayed gold", cumulative billed cost, no advance-rule
output on the confirmation split.

**Execution record (2026-11-30).** One runner invocation, not interrupted: 900 trajectories, no failure, generator
$21.35 of the $26 cap; trace gate OK; judge $0.22; judgment gate OK (900 resolved); ledger closed before the report.
Results in `docs/bcp/v2_confirmation.md`. No deviation from the addendum.
