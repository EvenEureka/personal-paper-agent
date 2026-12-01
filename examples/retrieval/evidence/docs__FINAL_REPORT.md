# When Do Retrieval Improvements Translate into Better Agentic RAG?

**Reranking in the loop: a controlled study on HotpotQA and MuSiQue**

Wanxin Huang, Yinuo Yang, Yiwen Lu — LLM course group project report

## Summary

A reranker is justified by a fixed-query result: same query, same candidates, better evidence in the top-k. A search
agent is not a fixed-query system. It reads what is returned, writes the next query, and decides when to stop. We
build a single-round pipeline and a three-round search agent from the same retriever, reranker and generator, and
measure what the reranker is worth in each. Two contrasts carry the report.

**1. HotpotQA: +8.9 F1 points in the single-round pipeline, +1.0 inside the agent.** On 500 held-out questions the
reranker raises single-round F1 by 0.089 [0.061, 0.119] and the agent's F1 by 0.010 [−0.004, 0.025]; the difference
between the two gains is −0.079 [−0.110, −0.050]. With the reranker retained, replacing BM25 with a hybrid
first stage yields a smaller F1 gain in the agent (+0.010 [−0.004, 0.025]) than in the single-round system (+0.052
[0.030, 0.075]) and reduces mean search rounds by 0.10 (Section 2.3, exploratory). The pre-registered analysis finds
greater shrinkage among questions whose first reranked pack contains all annotated support; the equal-weight
moderation contrast across both datasets is M = +0.232 [0.152, 0.312]. Among the 133 HotpotQA questions where only the
reranked first pack is complete, the base-ranking agent searches again and recovers full support in 87, while the
reranked agent stops after round 1 in 118. Across all 500 questions, reranking lowers mean search rounds from 1.78 to
1.51.

**2. MuSiQue: with round 1 already reranked, reranking the later rounds adds +5.4 F1 points with a mean search-round
change of −0.006.** On 250 questions with two replicates each, F1 rises by 0.054 [0.021, 0.089], and the mean
search-round difference is −0.006 [−0.034, 0.020]. Of the 500 paired branches, 60 score higher, 26 score lower and 414 are unchanged; 23 of the 60 go from
abstaining to a scored answer and 37 were answered both times. The price is 57 more query–passage pairs scored per
question and about 150 more generator input tokens. On HotpotQA the same change adds +0.010 [0.003, 0.019]: 59% of
its branches stop after round 1, and a stopped branch never sees a later-round pack.

**What this says about a reranker in an agent.** On HotpotQA, reranking's main agent-level benefit is fewer searches,
with most saved rounds coming from questions where only the reranked first pack completes the annotated support. On
MuSiQue, adding later-round reranking raises mean F1 and scoring cost, with a near-zero mean change in search rounds.

**Scope of the two numbers.** Under forced answering with internal knowledge permitted, HotpotQA's single-round gain
is +0.015 and the difference between gains is −0.012 [−0.034, 0.009]. The MuSiQue comparison pairs historical and new
continuations generated 17 days apart; comparing RR against fresh RB replicates on 100 questions gives +0.049
[−0.009, 0.106], with RR retaining historical cached requests. Coverage predicts moderation but does not identify its
mechanism. These experiments permit at most three searches per question.

Further results: the agent-level gain on MuSiQue (+0.061) and the moderation table (Section 2); the four reranking
schedules (Section 2.1); the hybrid first stage (Section 2.3); where the later-round gain appears, selection against order, the forced-answer check and a
selective-reranking rule (Section 2.2, exploratory); failure analysis by layer (Section 3).

## 1. Setup

**Systems.** S0 / S1: one retrieval round, base ranking / reranked. A0 / A1: a closed-loop agent with up to three
rounds; after each round a controller chooses `search(query)` or `finish`. Every system starts from the original
question and uses the same answerer and prompts. Controls: a wide single round (12 passages) and three pre-planned
queries, each with and without reranking, and a closed-book probe.

**Components.** BM25 top-40 → bge-reranker-v2-m3 over the same 40 candidates → 4 passages per round. Generator
gpt-6.1-terra (reasoning effort low). Nothing is trained or tuned.

**Data.** HotpotQA and MuSiQue-Ans. For each, one frozen index over every context paragraph of the benchmark, built
without supporting labels; the agent searches the whole index. Development used 100 training questions per dataset.
The hypothesis in finding 3 was formed on those and frozen, with its analysis, before the 500 held-out questions per
dataset were run (`docs/PROTOCOL_FROZEN.md`).

**Measures.** Official answer F1 (abstention scores 0); paired bootstrap over questions within strata, 95% intervals.
Interaction D = [F1(A1) − F1(A0)] − [F1(S1) − F1(S0)]. Coverage C = 1 if the round-1 reranked pack displays all
annotated support (B likewise for the base pack); computed from retrieval and gold only.

## 2. Results

**Table 1. Reranking effects (F1, n = 500 per dataset).**

| | S0 | S1 | A0 | A1 | single-round effect | agent effect | interaction D |
|---|---|---|---|---|---|---|---|
| HotpotQA | .524 | .613 | .794 | .804 | +0.089 [0.061, 0.119] | +0.010 [−0.004, 0.025] | −0.079 [−0.110, −0.050] |
| MuSiQue | .185 | .272 | .575 | .636 | +0.087 [0.056, 0.119] | +0.061 [0.029, 0.093] | −0.026 [−0.070, 0.016] |

At a fixed query the reranker does what it should: displayed supporting-sentence recall (pooled over sentences) rises
from 0.611 to 0.774 on HotpotQA and from 0.289 to 0.416 on MuSiQue, and full coverage from 30% to 56% and from 3% to 9%. It rarely hides
support the base pack showed (full coverage lost in 4 and 3 questions).

**Table 2. Interaction by round-1 coverage (pre-registered).**

| | D given C = 1 | D given C = 0 | contrast | D where only the reranked pack is complete |
|---|---|---|---|---|
| HotpotQA | −0.134 [−0.176, −0.095] (n = 281) | −0.009 (n = 219) | +0.125 [0.066, 0.184] | −0.294 (n = 133) |
| MuSiQue | −0.333 [−0.479, −0.197] (n = 45) | +0.004 (n = 455) | +0.338 [0.197, 0.488] | −0.455 (n = 33) |

Equal-weight contrast M = +0.232 [0.152, 0.312]; +0.226 under a supporting-document definition of coverage. The
dataset-level difference in Table 1 is largely a difference in how often one reranked round completes the evidence
(56% vs 9% of questions). The last column is descriptive. This is predictive moderation, not proof of mechanism, and on
MuSiQue C = 1 covers 45 questions, 39 of them two-hop.

**Table 3. What the reranker changes inside the loop.**

| | HotpotQA | MuSiQue |
|---|---|---|
| retrieval rounds, A0 → A1 | 1.78 → 1.51 (−0.264 [−0.314, −0.216]) | 2.62 → 2.41 (−0.208 [−0.252, −0.162]) |
| generator input tokens per question | −164 [−231, −99] | +164 [102, 228] |
| fork, round 1: action flip, reranked vs base pack | 0.220 | 0.078 |
| same, between replicates of one pack | 0.016 | 0.010 |
| flip direction, search→finish : finish→search | 214 : 6 | 70 : 8 |
| fork, round 1: final F1, reranked − base | +0.013 [−0.009, 0.037] | +0.016 [−0.014, 0.046] |
| fork, round 1: final EM differs, excess over replicates | +0.032 [0.008, 0.060] | +0.018 [−0.004, 0.044] |

Forks hold the history, query, and candidate pool fixed and swap only the displayed pack (250 questions, two
replicates). On HotpotQA, 79% of the saved rounds come from the 133 questions where only the reranked pack is complete:
there the agent under base ranking searched again and recovered full support in 87, while under reranking it stopped
after round 1 in 118. On MuSiQue the saving comes mostly from questions where neither pack is complete (the agent
reaches its round cap less often, 69.0% → 54.6%), and it does not reduce tokens, consistent with reranked packs being
about 80 tokens longer per round. On HotpotQA the final answer differs between fork branches slightly more often than
between replicates, with no reliable direction. The hosted model is not deterministic, so every fork contrast is read
against the replicate row; round-2 forks are not interpreted because replicates of one pack already differ there.

**Dependence on the answer policy (pre-registered sensitivity).** The answerer abstains when a hop is missing, and S0
abstains on 137 HotpotQA and 270 MuSiQue questions; the agent rarely does. Re-running only the answer step on the same
evidence with abstention forbidden gives, on HotpotQA, a single-round effect of +0.015 [−0.004, 0.034] and D = −0.012
[−0.034, 0.009]; on MuSiQue D = −0.044 [−0.085, −0.006]; M = +0.074 [0.014, 0.140]. Of S0's 137 HotpotQA abstentions,
72 become correct when an answer is forced. The interaction is not driven by closed-book answerability: on HotpotQA it
is −0.075 on questions the model answers closed-book and −0.083 on the rest.

**Secondary replication with an open-weight generator (pre-registered).** Qwen3-8B, served locally, on the four core
conditions and the same questions: HotpotQA single-round effect +0.068 [0.038, 0.099], agent effect +0.025
[−0.007, 0.057], D = −0.043 [−0.077, −0.010]; MuSiQue +0.066, +0.071, D = +0.005 [−0.027, 0.037]; M = +0.130
[0.054, 0.206] (HotpotQA contrast +0.066 [−0.004, 0.136], MuSiQue +0.193 [0.059, 0.331]). This model almost never
abstains (at most 10 of 500 questions in any condition), so its smaller interaction and smaller M sit between the two answer policies of the primary model
and point the same way.

### 2.1 Which round should be reranked? (add-on analysis, 2026-11-30)

**First-round reranking lowers mean search rounds; adding later-round reranking raises mean F1.** Table 3's forks reranked round 1 and continued in BM25 order. We add the other
two cells. Every branch starts from the same question, the same round-1 query and the same 40 candidates; the
controller then rewrites queries and stops as usual. A policy is named by two letters, round 1 then rounds 2–3:
B shows the BM25 order, R the reranked order. Same 250 questions per dataset, two replicates per question and policy,
4,000 branches in total (2,000 new), none missing or failed. The add-on protocol (`docs/TIMING_PROTOCOL.md`) named
MuSiQue F1(RR) − F1(RB) as the primary contrast before the new runs; BB and RB already existed.

**Table 4. Four reranking schedules (F1, n = 250 per dataset; per question: mean of two replicates).**

| | BB | RB | BR | RR | later rounds, RR − RB | round 1, RB − BB | interaction |
|---|---|---|---|---|---|---|---|
| MuSiQue F1 | .566 | .581 | .618 | .636 | +0.054 [0.021, 0.089] | +0.016 [−0.014, 0.047] | +0.002 [−0.034, 0.038] |
| HotpotQA F1 | .797 | .811 | .810 | .821 | +0.010 [0.003, 0.019] | +0.014 [−0.009, 0.037] | −0.003 [−0.020, 0.013] |
| MuSiQue search rounds | 2.60 | 2.44 | 2.56 | 2.43 | −0.01 [−0.03, 0.02] | −0.16 [−0.22, −0.11] | +0.036 [0.004, 0.070] |
| HotpotQA search rounds | 1.82 | 1.56 | 1.80 | 1.55 | −0.01 [−0.03, 0.01] | −0.27 [−0.33, −0.20] | +0.01 [−0.02, 0.04] |
| MuSiQue pairs scored | 0 | 40.0 | 62.3 | 97.2 | +57.2 [54.0, 60.4] | +40.0 | −5.1 [−7.2, −3.0] |
| HotpotQA pairs scored | 0 | 40.0 | 31.9 | 61.8 | +21.8 [18.3, 25.4] | +40.0 | −10.1 [−12.6, −7.7] |

**Later-round reranking adds +0.054 F1 on MuSiQue and +0.010 on HotpotQA.** On MuSiQue the +0.070 [0.034, 0.108] of
reranking every round over none (RR − BB) splits into +0.016 for RB − BB and +0.054 for RR − RB. RR − RB changes mean
search rounds by −0.006 [−0.034, 0.020] on MuSiQue and −0.012 [−0.030, 0.006] on HotpotQA, and raises generator input
by 150 and 34 tokens per question. The price is reranker work: 57 more query–passage pairs per question on MuSiQue and
22 on HotpotQA, on top of the 40 of round 1. Later-round reranking changes outcomes only in branches that continue:
59% of HotpotQA RB branches stop after round 1, against 13% on MuSiQue, and a stopped branch has the same answer under
RB and RR.

**First-round reranking lowers mean search rounds.** RB uses 0.16 fewer rounds than BB on MuSiQue and 0.27 fewer on
HotpotQA, with F1 differences of +0.016 [−0.014, 0.047] and +0.014 [−0.009, 0.037]. The F1 interaction is +0.002
[−0.034, 0.038] on MuSiQue and −0.003 [−0.020, 0.013] on HotpotQA: on MuSiQue the later-round estimate is +0.054 after
a reranked first round and +0.053 [0.020, 0.086] after a BM25-ordered one.

![Four contrasts between reranking schedules](../artifacts/timing/fig_timing.png)

**Figure 1. RR − RB raises mean F1; RB − BB lowers mean search rounds.** Mean paired
differences with 95% bootstrap intervals (5,000 stratified resamples of questions).

**How the cells pair, and the date control.** BB and RB are the 2026-11-13 fork branches; BR and RR were run on
2026-11-30. Stored completions are reused whenever a request is identical, so within a question and replicate RR and
RB share the round-1 decision exactly and differ only from the first later-round pack on (the pilot verified this on
160 branches before the full run). BB and RB were also run again on 11-30 for the first 100 questions of each dataset
with fresh replicates r2 and r3. Averaged over BB and RB, new minus old F1 is −0.006 [−0.039, 0.029] on MuSiQue and
−0.003 [−0.014, 0.008] on HotpotQA. RR against these fresh RB replicates gives +0.049 [−0.009, 0.106] on MuSiQue and
+0.013 [−0.014, 0.043] on HotpotQA.

### 2.2 Where the later-round gain comes from (exploratory follow-up, 2026-11-30)

Five follow-up analyses of RR − RB on the same branches (a branch is one question × replicate; 500 per policy and
dataset). RB and RR share round 1, so they also share the round-2 query and its 40 candidates. Full tables:
`artifacts/timing/followup_tables.md`.

**Table 5. RR − RB, taken apart (F1 differences unless stated; 95% intervals).**

| | MuSiQue | HotpotQA |
|---|---|---|
| branches that search again after round 1 | 86.8% | 41.2% |
| RR − RB in those branches, final answer | +0.063 [0.024, 0.103] | +0.024 [0.008, 0.045] |
| RR − RB in those branches, answering right after round 2 | +0.032 [−0.001, 0.063] | −0.003 [−0.042, 0.037] |
| round 2, selection: reranker's passages in BM25 order − BM25 pack | +0.038 [0.005, 0.069] | +0.026 [−0.011, 0.065] |
| round 2, order: reranked order − the same passages in BM25 order | −0.006 [−0.025, 0.012] | −0.029 [−0.063, −0.001] |
| round-3 BM25 top-40 recall of supporting documents absent after round 1, averaged over pairs where both trajectories reach round 3, RR − RB | −0.010 [−0.055, 0.036] (257 pairs) | +0.016 [−0.190, 0.217] (32 pairs) |
| RR − RB with a forced answer on the final evidence (all branches) | +0.032 [0.008, 0.059] | +0.003 [−0.011, 0.016] |
| BM25-gap rule − random choice of the same share | −0.016 [−0.035, 0.003] | −0.000 [−0.003, 0.003] |

**MuSiQue has more continuing branches and a higher point estimate of the gain among them.** A branch that stops
after round 1 is identical under RB and RR (360 such pairs, no answer differs), so the overall contrast is the share of
branches that search again times the gain in those branches: 0.868 × 0.063 = +0.054 on MuSiQue and 0.412 × 0.024 =
+0.010 on HotpotQA. The conditional gains differ by +0.038 [−0.004, 0.081].

**On MuSiQue, the round-2 selection contrast is positive, while the order contrast is near zero.** Among continuing
branches, answering on evidence accumulated through round 2 gives RR − RB = +0.032 [−0.001, 0.063], compared with the
saved final-answer contrast of +0.063 [0.024, 0.103]. In 420 of the 434 continuing branches, the accumulated evidence
through round 2 contains different displayed items after de-duplication. Showing the reranker's round-2 passages in
BM25 order gives +0.038 over the BM25 pack; putting them in reranked order adds −0.006. On HotpotQA the round-2
contrast is −0.003: selection +0.026 and order −0.029.

**The MuSiQue round-3 query-recall contrast is −0.010 [−0.055, 0.036].** Among 257 pairs where both trajectories search
a third time and a supporting document was absent after round 1, the mean fraction of those documents represented in
the BM25 top-40 is 53.0% under RR and 54.0% under RB.

**MuSiQue's observed gain includes fewer abstentions and higher scores on branches answered under both schedules.**
Abstention falls from 13.2% under RB to 8.6% under RR. The 23 transitions from abstention to an answer with positive
F1 contribute +0.0415; 37 branches answered under both schedules improve and contribute +0.0467; 23 worsen and
contribute −0.0278; and 3 transitions from a positive-F1 answer to abstention contribute −0.0060. The remaining 414
branches contribute zero, yielding +0.0544 overall. With the forced-answer rule of the main study applied to the final
evidence, RR − RB is +0.032 [0.008, 0.059], which is −0.022 [−0.052, 0.008] from the original contrast.

**The BM25-gap rule scores −0.016 [−0.035, 0.003] relative to random selection on MuSiQue.** The rule selects the RR
continuation when the normalized round-2 BM25 gap, (s4 − s5)/s1, is at or below its median among continuing branches
from the first 125 questions; evaluation uses the last 125 questions. On MuSiQue it reranks 47% of continuing branches
and reaches F1 0.608 at 66.7 scored pairs per question, between always-RB (0.592, 40.0) and always-RR (0.661, 96.0);
random choice of the same share gives 0.624. The later-round gain is +0.041 where the rule reranks and +0.115 where it
does not.

### 2.3 A hybrid first stage with reranking retained (exploratory add-on, 2026-11-30)

**A hybrid first stage improves single-round F1 more than agent F1 and reduces the agent's search rounds.**
Section 3 reports that most supporting paragraphs still missing after reranking were never among the BM25 candidates.
We therefore change where candidates come from and keep the reranker on in every cell: BM25 top-40, or a hybrid top-40
(BM25 and bge-base-en-v1.5 dense retrieval, each to depth 1,000, fused by reciprocal rank fusion), then the same
reranker and 4 passages per round. The agent's follow-up queries use the same first stage. We evaluate the 500 HotpotQA
questions from Table 1, generating all four cells on the same day in a fresh cache namespace; identical requests share
completions within this experiment, with none reused from the main study (`docs/HYBRID_PROTOCOL.md`).

**Table 6. Hybrid against BM25 first stage, reranker on (HotpotQA, n = 500).**

| | single round, BM25 | single round, hybrid | agent, BM25 | agent, hybrid | single-round effect | agent effect | difference |
|---|---|---|---|---|---|---|---|
| F1 | .615 | .667 | .796 | .806 | +0.052 [0.030, 0.075] | +0.010 [−0.004, 0.025] | −0.042 [−0.067, −0.018] |
| full support shown in round 1 | 56.2% | 67.6% | 56.2% | 67.6% | +11.4 points | +11.4 points | |
| full support shown in any round | 56.2% | 67.6% | 84.8% | 89.0% | +11.4 points | +4.2 points [2.2, 6.4] | |
| search rounds | 1 | 1 | 1.52 | 1.42 | | −0.096 [−0.130, −0.062] | |
| abstention | 19.0% | 14.6% | 1.0% | 0.4% | −4.4 points | −0.6 points | |

**The BM25-plus-reranker agent later displays 60 of the 81 supporting sentences newly shown by hybrid retrieval in
round 1.** The hybrid round-1 pack
shows 81 supporting sentences that the BM25 pack does not, and loses 7. The BM25 agent displays 60 of the 81 in a later
round and 21 never. In the 60 questions where only the hybrid pack is complete after round 1, single-round F1 rises by
0.357 and the agent's by 0.033, and the agent's rounds fall from 1.87 to 1.12; the BM25 agent reaches full support in
75% of them.

**The observed agent F1 gain is concentrated in the 28 questions where the hybrid agent displays supporting sentences
absent from the BM25 agent's entire trajectory.** The hybrid agent displays 35
supporting sentences, in 28 questions, that the BM25 agent never displayed (the reverse: 7 sentences in 5 questions).
On those 28 questions the agent's F1 rises by 0.217; on the other 472 it changes by −0.002.

**Both retrieval improvements yield smaller F1 gains in the agent than in the single-round system.** The reranker is worth +0.089 to the
single-round system and +0.010 to the agent (Table 1); the hybrid first stage is worth +0.052 and +0.010. The loop
itself is worth +0.181 F1 over a single round with BM25 candidates and +0.139 with hybrid candidates. Fresh BM25 F1 means are .615 versus
.613 in the main study for the single-round system, and .796 versus .804 for the agent.

## 3. Reading failures by layer

- **Why evidence is not found (retrieval).** The reranker repairs selection, not candidate generation. Under S1, 206 of
  233 missing HotpotQA supporting paragraphs were never in the top 40, and on MuSiQue 674 of 1,325 supporting paragraphs
  are not fully inside it (651 have no chunk in it). Most missing paragraphs share no title term with the question (68%
  and 74%): they are later-hop entities that the original question does not name.
- **Why searching again does not help (agent loop).** 35% of later searches on HotpotQA (135 of 388) and 53% on MuSiQue
  (429 of 811) add no support. By a title-matching heuristic, on HotpotQA these are mainly searches issued after support
  was already complete (44) or re-targeting a covered document (28); on MuSiQue 296 of 429 target a wrong or unnamed
  entity or a right one cut from the base top-4. A follow-up names the missing paragraph's title for 63% of missing
  paragraphs on HotpotQA and 26% on MuSiQue, and candidate recall is far higher when it does (0.93 and 0.78). Reranking does not cause wrong early stops: stops with
  support missing and a wrong answer fall from 7.2% to 4.2% on HotpotQA and are unchanged within noise on MuSiQue.
- **Why evidence is found and the answer is still wrong (evaluation).** On a random sample of 60 wrong answers per
  dataset labelled blind to condition by two LLM annotators (agreement 0.93 / 0.90, κ 0.89 / 0.87): HotpotQA errors are
  mostly right answers written differently (52%) and abstentions without support (21%), with 1% misreadings; MuSiQue
  errors are mostly abstentions without support (46%) and ambiguous or wrong gold answers (19%).
- **Which layer to change.** The failures point at query formulation and first-stage candidate generation, not at the
  reranker or the stop rule. We then tested two cheap controller-side changes on 300 development questions per dataset,
  under a selection rule fixed in advance (`docs/FIX_PROTOCOL.md`): a prompt rule that follow-up queries must name an
  entity already shown, and excluding already-shown passages from later rounds. Neither helped: the equal-weight F1
  change was −0.002 [−0.018, 0.014] and +0.004 [−0.010, 0.017], below the pre-set +0.010 threshold, so nothing was taken
  to the reserve sets. The baseline controller already names on-screen entities in most follow-ups. A fourth search
  round did more (+0.010 on HotpotQA, +0.028 [−0.000, 0.057] on MuSiQue) at 9–29% more input tokens. The entity
  rule did change behaviour (rounds fell by 0.057 and 0.063) without improving F1. These two changes failed; that does
  not show that no controller instruction could help.

## 4. Relation to prior work

Rerankers inside iterative systems have been reported to help a lot (Rerank Before You Reason), a little (Dissecting
Agentic RAG), or sometimes hurt (a MetaRAG reproducibility study); Bridge Evidence shows by document-deletion replay
that static usefulness does not predict usefulness to an agent. We did not find a matched reranker on/off comparison
under both a single-round system and a closed-loop agent, or forks that swap the whole pack and report the stop decision
separately. Our result offers one reconciling variable — whether a single reranked round completes the evidence — but
it rests on two benchmarks, one hosted generator and one open-weight replication.

## 5. Limitations

Both benchmarks are short-horizon tests of agentic search (2–4 hops, one to three searches, partly answerable
closed-book), so the stop and query decisions studied here are easier than in long-horizon search tasks (see the
companion report `docs/REPORT_SEARCH_AGENT.md`, where single-round systems score 0 and this design cannot be applied); benchmark-derived corpora that contain every gold paragraph; one primary generator, one prompt, one seed; a hosted model whose
version may change; the HotpotQA effect is mostly an abstention-policy effect; coverage is defined by annotation
(sentences on HotpotQA, paragraphs on MuSiQue) and is confounded with hop count on MuSiQue; forks cover 250 questions;
Table 4 compares continuations generated 17 days apart, and its control mixes possible backend drift with replicate
variability: the comparison of RR against fresh RB replicates (exploratory, 100 questions, RR still reusing cached
round-1 calls) gives +0.049 [−0.009, 0.106] on MuSiQue, so a positive later-round effect independent of generation date
is not established, and the interaction intervals do not establish equal later-round gains; Section 2.2 was chosen after
Table 4 was examined; its round-2 and forced answers are fresh completions, so comparisons with saved final answers do
not identify a mediated share of the gain; the round-3 analysis covers only pairs where both trajectories continue and
does not establish equivalent query quality; the forced rule also permits internal knowledge, and the selective rule is
a retrospective replay on already-examined questions using a rank-4/rank-5 score-gap proxy; Section 2.3 is an
exploratory add-on on questions already examined under BM25, with one dataset, one dense model, one fusion rule and one
draw per cell; its subgroup of questions with newly displayed support is defined by the outcomes of both agents and
does not attribute the gain causally; dense indexing and query-encoding cost is outside its matched comparison;
wrong-answer categories are LLM labels awaiting the team's own labels on the same
sheet; the wide and multi-query controls are not clean isolations; the two controller changes were tested on development
questions only.

## 6. Reproducibility

Code, frozen protocol, configurations, per-question outputs and the three analysis sections are in the project
repository (`docs/final/`). Each section's key numbers were recomputed by a different analyst with separate code from
the raw traces: all effect estimates, intervals, cell means, fork rates and costs reproduced; the differences found were
definitional (how multi-chunk paragraphs and title matches are counted) and are stated in the sections. Hosted-model cost of the confirmatory runs: $34.80. The reranking-schedule add-on (Section 2.1; `scripts/timing/`, `artifacts/timing/`) cost $6.79, including pilots and date-control repairs; its follow-up (Section 2.2; `scripts/timing/reanswer_cells.py`, `followup.py`) cost $4.93. Hosted-model generation for the hybrid first-stage study (Section 2.3; `scripts/hybrid/`, `artifacts/hybrid/`) cost $2.68, excluding dense indexing and query encoding. Separate code (`scripts/timing/recheck.py`) reproduced Section 2.1's F1 cell means, mean search rounds and RR − RB F1 estimates, with bootstrap intervals agreeing within the check's tolerance; for Section 2.2, a Codex reviewer independently recomputed continuation rates, conditional gains and their product identities, round-2 contrasts, selection and order contrasts, forced-answer contrasts, and transition counts and contributions from raw records; other reported values and intervals were checked against the saved summary.

## Appendix A. Earlier phase of the project: fact-checking on AVeriTeC

Before the study above, the team's project was Stance-Balanced Retrieval (SBR) for claim verification on AVeriTeC
(https://fever.ai/dataset/averitec.html). This appendix reports the results of that earlier phase
(`myproject/SBR_FactCheck`, analysis file `results/llm_analysis_all1000.json`). The reranking study itself was run
on AVeriTeC afterwards and is reported in Appendix B.

**Setup.** 1,000 AVeriTeC training claims (the official dev set was not used). Evidence: sentences from the AVeriTeC
knowledge store, fact-checking sites filtered out, BM25 top-30 passages, six passages shown. SBR re-selects the six so
that up to k = 3 passages of the minority stance (DeBERTa NLI) are included, with an adjusted prompt. Verifiers:
Qwen3-8B, 14B and 32B, one prompt each. Four labels (Supported, Refuted, Not Enough Evidence, Conflicting);
macro-F1 and accuracy; paired bootstrap.

**Table A1. AVeriTeC, n = 1,000 (macro-F1 / accuracy).**

| verifier | no evidence | retrieved, standard | retrieved, full SBR | gold evidence | SBR − standard, macro-F1 |
|---|---|---|---|---|---|
| Qwen3-8B | .312 / .448 | .317 / .357 | .314 / .374 | .558 / .727 | −0.002 [−0.029, 0.024] |
| Qwen3-14B | .340 / .521 | .299 / .360 | .325 / .390 | .574 / .754 | +0.026 (p = .024; .07 after Holm) |
| Qwen3-32B | .393 / .553 | .341 / .415 | .334 / .426 | .614 / .766 | −0.007 |

1. **SBR does not improve verification.** No reliable macro-F1 gain at any model size, and no trend with size (32B
   minus 8B effect −0.005 [−0.042, 0.033]). The one stable effect is on Refuted recall (+5.1 points [1.8, 8.3] for
   8B, similar for the others), paid for by Supported recall. A post-hoc minority-only quota was also null.
2. **The evidence is missing, not unbalanced.** A gold source URL is in the filtered store for 23% of claims, in the
   BM25 pool for 16% and in the six-passage pack for 7%. Gold evidence is worth +0.24 macro-F1 over retrieved
   evidence for 8B [0.203, 0.280] and a similar amount for the larger models.
3. **"Retrieval hurts" was mostly a prompt effect.** Retrieved-evidence accuracy is below no-evidence accuracy in
   Table A1, but the two prompts differ in whether the model may use its own knowledge. With that rule held equal
   (run on 8B and 14B), adding retrieved evidence changes accuracy by +2.4 [−1.1, 6.0] and +1.3 [−2.4, 4.8] points,
   and macro-F1 by +0.075 and +0.050 (intervals above zero); the "use only the supplied evidence" rule alone costs
   11.5 and 9.2 points.
4. **Retrieval helps when the pack is sufficient and hurts when it is not.** Split by an LLM rater's judgment of
   whether the pack suffices (Gemma-3-27B, shown the gold QA; not human-audited): +23.2 / +19.6 points on sufficient
   packs (362 claims), −12.9 / −11.6 on insufficient ones (310 claims).

**Limits.** One prompt per condition; NLI stance labels are noisy (38% of passages labelled "refutes" were off-topic
in an audit by the same LLM rater); the AVeriTeC knowledge store was built with annotator help and contains pages
found using gold questions and answers, so availability figures are upper bounds; no-evidence accuracy may reflect
memorised fact-checks of 2020–22 claims.

**Why the project moved on.** These results could say that evidence was insufficient but not which system layer to
change. That question — where a retrieval improvement goes inside a system that can search again — is the one the
main study answers, and finding 4 here (retrieval helps only when the shown evidence is sufficient) is the same
pattern as the coverage moderation in Table 2.

## Appendix B. The reranking study on AVeriTeC (aligned extension, reported on its own)

Run after the main study, under a protocol written and externally reviewed before any run
(`docs/AVERITEC_PROTOCOL.md`; full results `docs/averitec/results.md`). These numbers are **not pooled** with
HotpotQA and MuSiQue and do not enter M.

**Kept identical to the main study.** Chunker, BM25 settings and top-40, bge-reranker-v2-m3, 4 passages per round,
S0 / S1 / A0 / A1 with the same controller state and stop logic (at most three rounds), gpt-6.1-terra at effort low,
one shared answerer, evidence-only answer rule, bootstrap settings. One pooled index over the official dev knowledge
stores of all 500 claims (19.5 M chunks), so the agent has query-only access as in the QA study.

**Differences that could not be avoided.** The output is a four-way verdict (Supported, Refuted, Not Enough Evidence,
Conflicting), scored by verdict accuracy; "Not Enough Evidence" is a gold label and abstention is a separate flag
scored 0. The prompt states the task and corpus accurately and keeps the decision rules. The corpus is web pages
collected with annotator help, with fact-checking sites filtered by a rule frozen in advance. There are no annotated
supporting sentences, so the coverage moderator of Table 2 **is not measured**; a source-URL proxy is exploratory.
The official AVeriTeC score also requires adequate evidence, which is not scored here.

**Table B1. AVeriTeC dev, all 500 claims (305 Refuted, 122 Supported, 38 Conflicting, 35 NEE); verdict accuracy.**

| answer policy | S0 | S1 | A0 | A1 | single-round effect | agent effect | interaction D |
|---|---|---|---|---|---|---|---|
| evidence only (primary) | .372 | .426 | .490 | .498 | +0.054 [0.022, 0.086] | +0.008 [−0.022, 0.038] | −0.046 [−0.084, −0.010] |
| forced, own knowledge allowed | .554 | .570 | .586 | .600 | +0.016 [−0.014, 0.046] | +0.014 [−0.012, 0.040] | −0.002 [−0.036, 0.032] |
| Qwen3-8B, evidence only (secondary) | .612 | .612 | .658 | .644 | +0.000 [−0.036, 0.036] | −0.014 [−0.046, 0.018] | −0.014 [−0.052, 0.022] |

Closed-book forced accuracy of the primary model: 0.631 [0.594, 0.669]; always answering "Refuted": 0.610.

1. **The sign pattern of the main study appears.** The reranker raises single-round accuracy by 5.4 points; inside
   the agent the change is +0.8 points with an interval that includes zero; the agent's gain is smaller by 4.6 points
   [1.0, 8.4]. Macro-F1 gives D = −0.040 [−0.080, −0.002]. The protocol's table of allowed claims has no row for
   "single-round gain, agent gain unresolved, D below zero", so we state it as these numbers only.
2. **Fewer searches, same tokens.** Rounds fall from 2.22 to 2.16 (−0.07 [−0.12, −0.01]); voluntary stops rise from
   245 to 280 of 500; generator input tokens are unchanged (−1 [−118, +118]).
3. **The reranker changes the pack but barely changes source coverage.** Round-1 packs differ in 98% of claims, yet
   the share of annotated source URLs displayed is 0.048 vs 0.052, and a source is displayed for 8.2% vs 10.2% of
   claims (in the top-40 for 24.8%). This comparison is therefore reranker on/off; it is not a case of better
   evidence failing to transfer.
4. **The answer policy matters at least as much as retrieval.** With an answer forced and own knowledge allowed,
   every arm gains 10–18 points, the single-round effect is no longer resolved, and D is −0.002. Whether D itself
   depends on the policy is unresolved (difference +0.044 [−0.002, +0.088]). Under the evidence-only rule the
   dominant error is a Refuted claim judged "Not Enough Evidence" (164 / 139 / 106 / 101 of 305 in S0 / S1 / A0 / A1).
5. **Retrieval does not beat memory here.** Closed-book accuracy (0.631) is above every evidence-based arm under
   both policies and is not distinguishable from always answering "Refuted" (+0.021 [−0.016, +0.059]). Accuracy on
   this split is a weak measure of evidence use; macro-F1 and class recalls are in the full results.
6. **Exploratory.** D is −0.157 on the 51 claims whose reranked round-1 pack shows an annotated source and −0.033
   on the other 449; the difference is unresolved (+0.123 [−0.020, +0.268]).

**Limits.** One generator and one draw per arm; an annotation-assisted corpus; about 2% of displayed passages still
contain fact-check phrasing after the filter; claim text only (no speaker or date); the secondary model almost never
predicts NEE or Conflicting, so its accuracy sits near the majority baseline. Hosted-model cost: $12.92 (cap $15).
