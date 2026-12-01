# Reranking in the Loop

LLM course group project — Wanxin Huang, Yinuo Yang, Yiwen Lu.

We build a single-round RAG system and a closed-loop search agent from the same retriever, reranker and LLM, and
measure what a retrieval improvement is worth inside each. Two studies, two reports.

| | question | datasets | headline |
|---|---|---|---|
| **Report 1** | Does a reranker's gain carry over from a single-round system to an agent? | HotpotQA, MuSiQue, AVeriTeC | On HotpotQA the reranker adds +0.089 F1 to the single-round system and +0.010 to the agent; the attenuation is largest where the first reranked round already shows all annotated support, and the agent searches less. |
| **Report 2** | Where does a long-horizon search agent fail? | BrowseComp-Plus | In 19 of 25 pilot failures the gold document never entered a candidate list. Changing first-stage BM25 parameters raises accuracy from 0.52 to 0.60 on 150 development questions at 14% lower cost. |

**Full report (English, paper style):** https://eveneureka.github.io/reranking-in-the-loop/report.html — *When Does Better
Retrieval Help a Search Agent?* It adds three results from 2026-11-30 to the two reports above:

| add-on | where | headline |
|---|---|---|
| Hybrid first stage (BM25 + dense) | `docs/FINAL_REPORT.md` §2.3, `docs/HYBRID_PROTOCOL.md`, `artifacts/hybrid/` | HotpotQA, reranker on: +0.052 F1 for the single-round system, +0.010 for the agent; the BM25 agent later displays 60 of the 81 supporting sentences that hybrid retrieval adds to round 1. |
| Reranking schedules | `docs/FINAL_REPORT.md` §2.1–2.2, `docs/TIMING_PROTOCOL.md`, `artifacts/timing/` | With round 1 reranked, reranking the later rounds adds +0.054 F1 on MuSiQue (+0.010 on HotpotQA) at about the same number of searches. |
| BrowseComp-Plus confirmation | `docs/bcp/v2_confirmation.md`, `docs/BCP_PROTOCOL_V2.md`, `artifacts/bcp/v2_final.json` | 300 reserved questions: accuracy 0.443 → 0.593 (+0.150 [0.103, 0.200]) with changed BM25 parameters, 18% lower generator cost; a higher search limit gives +0.033 [−0.007, 0.073]. |

**Website (Chinese, plain-language versions of the two original reports):** https://eveneureka.github.io/reranking-in-the-loop/

## Start here

| you want to | read |
|---|---|
| understand the project in ten minutes | the website, or `docs/web/*.html` |
| write the course report | `docs/FINAL_REPORT.md` (Report 1, with Appendix A/B on AVeriTeC) and `docs/REPORT_SEARCH_AGENT.md` (Report 2): every number with its interval |
| know how a result may be worded | `docs/RESULT_TO_CLAIM.md`, and the licensed-claims table in `docs/averitec/results.md` |
| see why the experiments are designed this way | `docs/PROTOCOL_FROZEN.md`, `docs/AVERITEC_PROTOCOL.md`, `docs/BCP_PROTOCOL_V2.md`, `docs/bcp/design_review_codex.md` |
| look at the numbers behind a table | `artifacts/` (see the map below) |
| re-run something | Quick start below, then `docs/REPRODUCE.md` |

## Quick start (no API key, no GPU, no data download)

```bash
git clone https://github.com/EvenEureka/reranking-in-the-loop.git
cd reranking-in-the-loop
pip install -r requirements.txt        # Python 3.11

python -m pytest -q tests              # 223 passed, 11 skipped (the skips need the real data)
python scripts/quickstart_smoke.py     # runs S0 / S1 / A0 / A1 end to end on synthetic data with a scripted fake LLM
python scripts/regen_tables.py         # rebuilds the report tables from artifacts/: 12 of 12 identical to the shipped copies
```

`quickstart_smoke.py` is a plumbing check: it exercises the real runner, retrieval stack and scorer, and its scores
mean nothing. The three commands were verified from a copy of this snapshot with no project environment variables set.
`requirements.txt` pins the versions of the environment the project ran in; a fresh `pip install` of it has not been tested.

## The four systems

| | no reranker | reranker |
|---|---|---|
| single round: retrieve once, answer | S0 | S1 |
| agent: up to three rounds, decides to search again or stop | A0 | A1 |

Pipeline per round: BM25 top-40 → bge-reranker-v2-m3 (S1 / A1 only) → 4 chunks shown → controller chooses
`search(query)` or `finish` (A0 / A1 only) → one shared answerer. The quantity of interest is the interaction
`D = (A1 − A0) − (S1 − S0)`. BrowseComp-Plus uses the same controller and answerer with 5 documents per search and a
20-round cap.

## Repository map

```
agrag/            the package
  data/           dataset preparation, chunking (HotpotQA, MuSiQue, AVeriTeC, BrowseComp-Plus)
  retrieval/      BM25, reranker, packer, fixed-query replays
  agent/          runner (S0/S1/A0/A1), fork runner, forced re-answer, prompts, fake LLM for tests
  eval/           official scorers, paired bootstrap, pre-registered analysis, reports, LLM judge
configs/          one YAML per run; paths resolve against the checkout (${AGRAG_ROOT})
scripts/          drivers: final/ (Report 1), averitec/, bcp/ (Report 2), timing/ and hybrid/ (add-ons), analysis/, site/, *.sge
tests/            pytest suite
docs/             reports, protocols, analyses, reviews; docs/web/ = website sources
artifacts/        results (below)
```

Results shipped in `artifacts/` (27 MB):

| path | content |
|---|---|
| `final/prereg_{hotpot,musique,combined}.{json,md}` | Report 1 Tables 1–2: effects, interaction, moderation, per-question values |
| `final/loop/`, `final/retr/`, `final/qwen/`, `final/fix_stage1/`, `final/annotation/` | rounds, forks, retrieval-layer analysis, Qwen3-8B replication, fix test, error labels |
| `averitec/results.json`, `results_qwen.json`, `results_tables.md` | AVeriTeC: all arms, forced policy, closed-book, per-claim outcomes |
| `bcp/*.json`, `bcp/*_tables.md` | BrowseComp-Plus: premise, failure decomposition, screens, pilot, development run |
| `analysis/` | supporting analyses for Report 1 |
| `timing/summary.json`, `tables.md`, `followup_summary.json`, `followup_tables.md`, `per_question_*.csv`, `followup/` | reranking schedules (BB / RB / BR / RR) and the follow-up analyses; `followup/` holds the answer-step re-runs |
| `hybrid/summary.json`, `tables.md`, `premise.json`, `per_question.csv` | hybrid first-stage study on HotpotQA |
| `bcp/v2_final.json`, `v2_final_discordant_ids.json` | BrowseComp-Plus confirmation (ids, counts, rates) and the ids whose judgments differ between arms, for the blind human check |

Not in the repository: datasets and indexes (`data/`, about 115 GB), raw run traces (`artifacts/runs`, 1.4 GB) and
LLM caches. The analyses that read raw traces (`scripts/final/loop_final.py`, `retr_final.py`,
`agrag.eval.averitec_report`, the BrowseComp-Plus dev reports) need a re-run first; their outputs are shipped.

**BrowseComp-Plus text.** Question, answer, agent-query and document text of BrowseComp-Plus is excluded on purpose;
the shipped files hold ids, counts, rates and costs only. Keep it that way when you add files (`.gitignore` already
blocks the raw paths).

## Re-running the studies

`docs/REPRODUCE.md` lists the exact command sequence for each study (download → index → runs → analysis) with the
wall time and API cost of the original runs. In short:

| study | needs | hosted-model cost of the original runs |
|---|---|---|
| HotpotQA / MuSiQue | 1 GPU for the reranker, ~1 GB disk, API key | $34.80 |
| AVeriTeC | ~110 GB disk, ~330 GB RAM for the index build (~70 GB to load it), 1 GPU, API key | $12.92 |
| BrowseComp-Plus | ~4 GB disk, 22 GB RAM, 1 GPU, API key | about $25 |
| Qwen3-8B replications | 1 GPU with vLLM, no API | $0 |

The hosted generator is called through an OpenAI-compatible API. Put the key in the environment as `AGRAG_API_KEY`
(or in the file named by `AGRAG_ENV_FILE`, default `~/.agrag.env`); it is never written to configs, logs or traces.
Every paid command takes `--max-usd`; keep it. The `*.sge` scripts are written for an SGE cluster and one specific
queue; on another machine run the `python -m ...` commands inside them directly.

## Data and licences

HotpotQA (CC BY-SA 4.0), MuSiQue (CC BY 4.0), AVeriTeC (CC BY-NC 4.0) and BrowseComp-Plus (MIT; qrels copied from
github.com/texttron/BrowseComp-Plus with its licence file) belong to their authors. Result files quote text from the
first three.
