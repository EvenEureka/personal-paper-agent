# Hybrid first stage: does a better candidate pool help the agent, or only the single-round system?

Written 2026-11-30, before any paid run. Add-on to the main study; reserve splits stay untouched.

## Question

On HotpotQA, 206 of 233 supporting paragraphs still missing after single-round reranking were never in the BM25
top-40. A better first stage can supply them; so can the agent, by searching again. Do the two fix the same questions?

## Design

The reranker stays on in every cell (BM25 or hybrid top-40 → bge-reranker-v2-m3 → 4 passages per round, 1,536 tokens).
Two factors:

| first stage, every round | single round | agent, up to three rounds |
|---|---|---|
| BM25 top-40 | S1b | A1b |
| hybrid top-40 | S1h | A1h |

Hybrid = BM25 top-1,000 and dense top-1,000 (bge-base-en-v1.5 over the same chunks, cosine) fused by reciprocal rank
fusion (k = 60), top 40 (`agrag.retrieval.stack.HybridSearcher`, config `configs/hybrid_hp_terra.yaml`). Fusion depth
1,000 was chosen on the development questions below over depth 40. Prompts, controller, answerer, model
(`gpt-6.1-terra`, effort low), answer rule and scorer are those of the main study. The agent's follow-up queries go
through the same first stage as its first query.

All four cells are generated now, in one generation-cache namespace (`cache_ns: hy1`): no completion of an earlier run
is replayed, so the cells are not separated by date. The BM25 cells run first (run `hybrid_hp_b`), then the hybrid
cells (run `hybrid_hp_h`), so a hybrid request identical to a BM25 request reuses its completion.

## Premise (development questions, no LLM call; `scripts/hybrid/premise.py`, `artifacts/hybrid/premise.json`)

400 HotpotQA development questions (pilot100 + diag300), original question, 966 supporting sentences.
- Candidates: BM25 top-40 holds 799, hybrid 873 (78 recovered, 4 lost).
- Display: 59 of the 78 recovered reach the reranked top-4. The round-1 pack shows 829 against 778 (61 new, 10 lost);
  full support in round 1 for 291 questions against 251 (46 gained, 6 lost).
- Against the saved BM25 agent (A1): of the 61 newly shown sentences, the agent displayed 45 in a later round and 16
  never. The 16 fall in 14 questions; the saved agent's answer had F1 below 1 in 6 of them. Of the 46 questions that gain
  full support in round 1, the agent reached full support later in 34.
- `scripts/hybrid/check_stack.py`: the production hybrid stage reproduces the shown supporting sentences question by
  question (0 mismatches of 400), returns identical candidates and packs when the 400 requests are issued twice from 16
  threads, and its stored embeddings match re-encoded chunks (minimum cosine 0.99997).

Prediction written before the run: hybrid raises single-round F1; inside the agent the F1 gain is smaller and search
rounds fall.

## Sample, measures, analysis (fixed before the run)

HotpotQA `final500` (500 questions, one draw per cell). This is an exploratory add-on on the previously examined
final500 questions. The hybrid configuration and analysis are fixed before new generation; this is not an independent
confirmatory test. Paired stratified bootstrap over questions (question type), 5,000 resamples, seed
20261112, 95% percentile intervals.

- Primary, four separate estimates (no joint test): single-round effect F1(S1h) − F1(S1b); agent effect
  F1(A1h) − F1(A1b); their difference D_h = agent effect − single-round effect, computed inside each resample from one
  shared bootstrap index for all four cells; search rounds A1h − A1b.
- Secondary: share of questions with full annotated support in the round-1 pack (b vs h); supporting sentences shown
  by A1h that A1b never displayed, and the F1 change on the questions that contain them against the rest; abstention
  per cell; generator input tokens; reranker pairs scored; exact matches. Comparisons grouped by support uniquely
  displayed by A1h are descriptive outcome-defined subgroup analyses, not causal attribution of the F1 effect.
- Consistency: F1(S1b), F1(A1b) against the main study's S1 (.613) and A1 (.804) on the same questions (fresh draws).

## Budget and failures

Initial allocation: $2.80 per run (`--max-usd`), $5.60 for the two runs; the main study's S1 + A1 on these questions
cost $1.87. Cumulative ceiling including retries: $6.00 (ledger sub-cap `hybrid*`; every retry reserves its cap against
what is left). A trace that ends in an infrastructure failure (`llm_error` from an API error, timeout or the spend
cap; `retrieval_error`) is moved to `traces_superseded/` and re-run with the same command, at most twice. A question is
complete when all four cells have a trace without an infrastructure failure; model failures (schema, length) are kept
and scored 0. If infrastructure failures remain after the retries or the ceiling, the analysis uses the longest
split-order prefix of complete questions, and N is reported.

## Not claimed

One dataset, one dense model, one fusion rule, one draw. Dense indexing and query-encoding cost is reported
separately and is not part of the matched comparison (the same candidate and passage caps: up to 40 candidates
reranked and up to 4 passages shown).

## Design review

Codex (thread 01a22b1a…, 2026-11-30, before any paid run): NO-GO on the first draft for one blocker: identical
generation requests issued concurrently (an agent that stops after round 1 and the single-round cell) could receive
different completions. Fixed in `agrag/agent/llm.py` (one flight per request hash). Also applied: deterministic dense
tie order, full embedding / chunk-id / model identities in the search-cache key with an alignment check, per-question
and concurrent stack checks, and the wording above (exploratory status, separate primary estimates, outcome-defined
subgroups, retry and completeness rules).

## Execution record (2026-11-30)

The runs completed all 2,000 traces without failures and spent $2.68 on hosted generation ($1.59 BM25 cells, $1.09
hybrid cells), within the $5.60 initial allocation; no retry was needed. The separate dense-indexing and
query-encoding cost report specified above remains outstanding. Results: `artifacts/hybrid/summary.json`, `tables.md`,
`per_question.csv`. Codex recomputed the cell means, effects, D_h, rounds, round-1 counts, unique-support counts and
the "only hybrid complete" row from the raw traces; all matched. Wording changes from that review were applied to
Section 2.3 of the report.
