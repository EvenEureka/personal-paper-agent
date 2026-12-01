# Reranking timing: first round vs later rounds (add-on analysis)

Written 2026-11-30, before any new branch was run. This is an add-on to the main study (`PROTOCOL_FROZEN.md`); the
main results and their pre-registration are unchanged.

## Question

Inside the same three-round agent, once round 1 has shown a reranked pack, what does reranking the later rounds add:
how much answer F1, how many fewer search rounds, and how many more query–passage pairs scored?

## Design

Round-1 same-state forks from the A0 reference traces (the existing `fork_runner`). Every branch starts from the same
question, the same round-1 query and the same frozen 40 BM25 candidates. Two factors:

| policy | round-1 pack | rounds 2–3 | source |
|---|---|---|---|
| BB | BM25 order | BM25 order | existing run, `F1:base`, continuation base |
| RB | reranked | BM25 order | existing run, `F1:rerank`, continuation base |
| BR | BM25 order | reranked | new run, `F1:base`, continuation rerank |
| RR | reranked | reranked | new run, `F1:rerank`, continuation rerank |

Unchanged from the main study: controller and answerer prompts (prompt hash `27af9fde…`), grounded answer rule,
`gpt-6.1-terra` at reasoning effort low, BM25 top-40 per round, 4 chunks shown per round, at most 3 rounds, the
controller rewrites queries and may stop early, official scorers.

## Sample

The first 250 questions of each final split in split-file order: the same questions as the existing fork runs
(`final500_terra_fork`, `mq_final500_terra_fork`; reference runs `final500_terra`, `mq_final500_terra`, condition A0).
Two replicates per question and policy (`#r0`, `#r1`). New formal branches: 2 datasets × 250 questions × 2 policies ×
2 replicates = 2,000. Existing branches reused: 2,000 (round-1 forks only; the round-2 forks of the old runs are not used).

## Pairing and the generation cache

The generation cache key is (request payload, sampling settings, replicate id); it contains no run id. A new branch
therefore reuses the stored completion of the old branch whenever the request is identical: the round-1 controller
call of RR equals that of RB for the same question and replicate, and so does the answer of a branch that stops after
round 1. RR and RB (and BR and BB) can differ only after the controller has chosen to search again. This is intended:
within a question and replicate the two members of a pair share everything up to the first later-round pack.

The old continuations were generated on 2026-11-13 and the new ones on 2026-11-30 by a hosted model whose revision
string is only `api:gpt-6.1-terra`. Round-1 cache hits cannot show whether the backend changed in between. A
**drift control** assesses old-to-new performance differences: for the first 100 questions of each dataset (split-file order) the old policies BB and
RB are run again now with four replicates (run ids `timing_{mq,hp}_terra_drift100`, continuation base). Replicates
r0 and r1 are served from the 11-13 cache; r2 and r3 are new completions. The control statistic is the mean F1 of
(r2, r3) minus the mean F1 of (r0, r1), pooled over BB and RB, with the same bootstrap. This control estimates
old-to-new differences under BB and RB, combining possible backend drift with replicate variability; it does not
bound drift in the primary contrast. The report presents this control alongside the primary contrast, whose interpretation remains subject to
possible backend drift. Replicates use the runner's own replicate keys (`<seed>#fork#r<i>`) and
never share completions with each other.

## Pilot (engineering and budget only)

First 20 questions per dataset, run ids `timing_{mq,hp}_terra_pilot20`, cap $1.00 each. Checks, none of which looks
at F1:

1. the question ids are the first 20 of the old fork run;
2. candidate hash and round-1 pack hash equal the old branch with the same round-1 treatment and replicate;
3. round-1 controller call: same request hash, served from the cache, and the full controller output (action and
   rewritten query) equal to the old branch; for branches that stop after round 1, same answer-call hash and answer;
4. every round ≥ 2 retrieval of a new branch has treatment `rerank`; every one of an old branch has `base`;
5. no `llm_error`; model id returned by the API recorded;
6. billed spend of the pilot (spend-guard total; cached tokens excluded), extrapolated to 1,000 branches per
   dataset, fits the cap below.

The checks are run by `scripts/timing/validate_pilot.py`, which exits non-zero on any failure; the job script stops
there, so the full run cannot start after a failed pilot.

If check 3 fails (the requests are no longer identical), nothing further is run under this protocol: a revision is
written first, with separate run ids for re-run BB/RB cells (branch names collide with BR/RR inside one run).
The full run starts automatically when the checks pass. The full run uses its own run id; the pilot questions are
served from the cache and are counted once, from the full run.

## Budget

Course ceiling $120, about $92 spent. Authorised for this analysis: pilot $1.00 + $1.00, full MuSiQue $7.00, full
HotpotQA $5.00, total ≤ $14.00, enforced by `generator.max_usd` in `configs/timing_*`. The old fork runs cost $5.65
(MuSiQue, 1,928 branches including round-2 forks); round-1 calls are now cached, so the expected cost is lower.
The drift controls are capped at $1.50 (MuSiQue) and $1.00 (HotpotQA), which brings the total to ≤ $16.50.

The spend guard restarts at zero in every invocation, so the total is enforced by a ledger
(`artifacts/timing/ledger.jsonl`): each submission records its cap before it starts and its billed spend when it
ends; a new submission is allowed only if finished spend + caps of unfinished jobs + its own cap ≤ $16.50. A run is
resubmitted at most twice.

The runner processes questions in sorted-id order, which on MuSiQue groups by hop count, so a run cut short by its cap
is not a random or split-order sample. If the budget cannot complete 250 questions, the analysis set is the largest
split-order prefix N for which every question has all 8 branches, obtained by re-running with `--limit N`, MuSiQue
first; N and the reason are reported. A question with an unrecoverable infrastructure failure in any branch stays in
the analysis with that branch scored as failed (F1 = 0), and the count is reported.

## Missing outputs

A branch whose trace ends with an infrastructure failure (`failure = llm_error` caused by an API error, a timeout or
the spend cap; `retrieval_error`) is re-run: the affected lines are moved to `traces_superseded/` in the run directory
and the same command is repeated with the same run id. A branch where the model itself refuses, abstains or returns
an unusable answer is kept and scored by the original rules. No branch is re-run because its answer was wrong.

## Analysis (fixed before the data)

Per question and policy, F1 is the mean of the two replicates. Bootstrap: 5,000 resamples of questions within strata
(HotpotQA: question type; MuSiQue: hop count), seed 20261112, one shared index for all policies and contrasts.

- **Primary contrast:** MuSiQue, F1(RR) − F1(RB). HotpotQA is the second dataset.
- Descriptive: the four cell means; RB − BB, BR − BB, RR − BR; the interaction (RR − RB) − (BR − BB).
- Intervals are 95% percentile intervals. Resampling within strata keeps each stratum at its sample share.
- Per cell: mean search rounds, query–passage pairs scored by the reranker as recorded in the trace
  (`rerank_pairs`; at most 40 per reranked round), generator input tokens. Cache hits and billed dollars are reported separately; costs are fork-scoped
  (round 1 loads its candidates from the reference run) and are not a deployment cost estimate.
- Audit: missing, duplicate and failed branches per cell; the identity (RR − RB) − (BR − BB) = (RR − BR) − (RB − BB)
  is checked numerically.

No stopping rule depends on F1. Intervals are reported whatever their width.

## Design review

Reviewed by Codex (thread `01a22b1a-f0f7-7923-856b-6b07a8015029`, 2026-11-30) before any paid run: verdict
GO-WITH-FIXES. Confirmed: no silent fallback to base (round 1 uses the frozen candidates with the branch treatment,
rounds 2–3 use the continuation); run id, `--rounds`, `max_usd`, config hash and git commit do not enter the cache
key; cache coupling does not bias RR − RB; the stratified paired bootstrap on replicate means is appropriate.
Fixes applied above: hash-level cache validation, the drift control, separate run ids for any re-run cells, the
cross-invocation ledger and retry bound, the split-order prefix rule, the validator gate, recorded `rerank_pairs`.

## Execution record (2026-11-30)

- Pilots: 80 branches per dataset, all checks passed (`artifacts/timing/pilot_check_{mq,hp}.json`); every round-1
  controller call was a cache hit with identical output. Model id returned by the API: `gpt-6.1-terra`.
- Full runs: 1,000 new branches per dataset, no failures, no missing branch; analysis set = 250 questions per dataset.
- Execution deviation: the first drift-control invocations hit their caps ($1.50 MuSiQue, $1.00 HotpotQA) with 36 and
  49 branches refused. The refused branches were moved to `traces_superseded/` and re-run once per dataset, each
  repair reserving $1.00 in the ledger. Cumulative drift-control spending reached $1.64 on MuSiQue and $1.13 on
  HotpotQA, above the stated drift allocations; total add-on spending was $6.7868 ($6.79), within the $16.50 ledger.
- Added after the data, descriptive only: the comparison of RR and BR against the control's fresh RB and BB replicates.
- Second and third Codex reviews (same thread; final verdict GO after the two protocol sentences on the drift
  control were reworded) of the results text: numbers confirmed against `artifacts/timing/summary.json`,
  no pairing or bootstrap bug found; wording changes applied (no claim of separate mechanisms, of equal gains from the
  interaction interval, or of a date-independent effect); target selection in `analyse.py` / `recheck.py` changed to
  the literal first 250 / 100 split-order questions, with the treatment audit made fatal (results unchanged).

---

# Follow-up analyses of the RB / RR contrast (written 2026-11-30, before any of them was run)

Five questions raised in review of Section 2.1. All use the 250 questions per dataset and the saved RB (old run) and RR
(new run) branches; a "branch" is one question × replicate (500 per policy and dataset). RB and RR share the round-1
pack, the round-1 controller call and therefore the round-2 query and its 40 BM25 candidates. All five are
exploratory: nothing here was pre-registered with the main study, and the report tags them so.
Bootstrap as before (5,000 stratified resamples of questions, seed 20261112, 95% percentile intervals); branch-level
quantities are summed within question first.

**F1. Opportunity vs gain given opportunity (no API).** A branch "continues" if RB has ≥ 2 rounds (identical for RR
by construction; checked). Report P(continue), the mean F1(RR) − F1(RB) over continuing branches (ratio of sums),
their product against the overall contrast, and the between-dataset difference of the conditional gain (independent
bootstraps). Check that every non-continuing pair has identical answers.

**F2a. Answer at the end of round 2 (paid).** For every continuing branch, under RB and under RR, the standard
answerer (same prompt, schema, model, settings) answers on the evidence accumulated through round 2 (round-1 pack +
that policy's round-2 pack, de-duplicated exactly as the runner does). All continuing branches are kept, whether or
not the trajectory went on to round 3. Statistic: paired F1(RR@2) − F1(RB@2) over continuing branches, and the same
scaled to all branches. Replicate key `<seed>#t2#r<i>`, shared by the two policies, so identical evidence gives one
completion.

**F2b. Round-3 queries on a fixed retriever (no API).** Pairs in which both RB and RR issue a round-3 query. Target:
gold supporting documents (the documents named in the gold supporting facts) of which no chunk is in the shared
round-1 pack; pairs with no such document are dropped and counted. For each side, the BM25 top-40 of its own round-3
query is read from the trace (same index, same retriever settings); a document counts as retrieved when any of its
chunks is in the top-40. Statistics: share of target documents retrieved (per pair, then averaged) and share of pairs
with at least one, RR − RB. Describes this subset only; no share of the F1 gain is attributed to it.

**F3. Where the F1 difference comes from (no API + paid).** Branch-level transition table RB → RR over four states:
abstained, answered with F1 = 0, answered with 0 < F1 < 1, answered with F1 = 1. Each cell: count and contribution to the
mean difference (sum of ΔF1 / 500); cells add up to the overall contrast. Paid part: the forced-answer prompt of the
main study (`prompts.FORCED_ANSWERER_SYSTEM`: abstention forbidden, own knowledge allowed) on the final evidence of
every RB and RR branch; statistic F1(RR) − F1(RB) under the forced rule and its difference from the original rule.
Replicate key `<seed>#ffinal#r<i>`.

**F4. Selection vs order (no API + paid).** At round 2 the two packs come from the same 40 candidates. Each
continuing branch is classed by the items the answerer would see after de-duplication against round 1 (chunk id,
title and displayed text): (1) same items, same order; (2) same items, different order; (3) different items. Counts and mean final ΔF1 per class.
Paid part: a third round-2 answer, SEL, which keeps RR's packed round-2 content and displays the newly introduced
items in BM25 order after the shared round-1 evidence, under the F2a setup and replicate key (it is not a re-run of
BM25-order packing). Selection effect = F1(SEL@2) − F1(RB@2); order effect = F1(RR@2) − F1(SEL@2); both over
continuing branches. Where SEL equals RR's or RB's evidence the completion is shared, so no extra call is made.

**F5. Rerank only when the display boundary is unclear (no API).** Decision point: round 1 reranked, the controller
has chosen to search, round-2 BM25 scores are known. Feature g = (s4 − s5) / s1 of the round-2 BM25 scores (ranks 4,
5 and 1). Rule: continue with reranking (take the RR branch) if g ≤ τ, otherwise continue in BM25 order (take the RB
branch). τ is the median of g over continuing branches of the development half (first 125 questions in split-file
order), per dataset; evaluation on the last 125. Compared on the evaluation half: always RB, always RR, the rule, and
random selection of the same fraction of continuing branches (exact expectation: RB + p·(RR − RB) over continuing
branches, with p re-estimated inside every bootstrap resample). Reported: F1, pairs scored, rule − random with interval. Descriptive: the same at the dev 25% and 75%
quantiles.

**Budget.** The follow-up is capped at $9.00 inside the existing $16.50 ledger ($6.79 spent + $9.00 ≤ $16.50): MuSiQue $5.50, HotpotQA $3.50, one
job per dataset, at most two resubmissions. Expected ≈ 3,600 answer calls. If a cap stops a job, the unfinished mode
is completed for the longest split-order prefix of questions only, and N is reported.

**What each follow-up can support (design review, Codex thread 01a22b1a…, 2026-11-30, before the paid run).**
F2a measures the answer-score difference on evidence accumulated through round 2, and F4 decomposes that contrast
along the sequence RB → SEL → RR; neither says how much of the final gain was caused by queries, selection or order.
F2b describes pairs in which both trajectories reach round 3. The forced-answer analysis measures the contrast under
a rule that forbids abstention and also permits internal knowledge, with fresh completions on both sides. F5 is a
retrospective replay of a one-time continuation rule on questions whose outcomes had already been examined; the
rank-4/rank-5 gap is a proxy for the display boundary (token caps and de-duplication also affect selection).
Review verdict: NO-GO until four driver defects were fixed (identical requests sent concurrently, unvalidated
resume, infrastructure failures written as records, follow-up cap outside the ledger); all four fixed before
submission, together with the analysis fixes (document-level F2b targets, hard failure on incomplete paid records,
independent bootstrap streams between datasets, resampled share in the random comparator, item-level F4 classes).

## Execution record, follow-up (2026-11-30)

- Zero-API analyses ran first (`followup.py --no-paid`), then the answer-step re-runs after the reviewer's GO:
  MuSiQue 2,302 records from 2,084 distinct requests ($3.42), HotpotQA 1,618 records from 1,239 ($1.51); no failure,
  no pending record, no resubmission. Follow-up total $4.93 of its $9.00 cap; add-on total $11.71 of $16.50.
- Results: `artifacts/timing/followup_summary.json`, `followup_tables.md`; raw records `artifacts/timing/followup/`.
- Results text reviewed by Codex (same thread): raw-record recomputation matched every number (one rounding fix,
  +0.042 → +0.041); bold finding sentences reworded to measured contrasts (no claim of a larger population gain per
  continuing branch, of a mediated share, of equal query quality, or that the rule cannot work).
