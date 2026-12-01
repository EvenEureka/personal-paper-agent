# Reproducing the runs

Legend: **[verified]** = re-run from this snapshot. **[original]** = the command used in the original runs, not
re-run for this release. Wall times and USD figures are from the original logs. The job scripts (`scripts/*.sge`)
target an SGE cluster with a queue named `gpu@@tarikan_lab`; elsewhere, run the `python ...` part directly with the
same arguments (`cpu.sge ARGS` = `python ARGS`; `api_run.sge CFG SPLIT RUN CONDS [extra]` =
`python -m agrag.agent.runner --config configs/CFG.yaml --split SPLIT --run-id RUN --conditions CONDS [extra]` followed by
`python -m agrag.eval.report ...`; `api_py.sge "A" "B"` = `python A`, then `python B`).

## Setup

```bash
cd reranking-in-the-loop && mkdir -p logs
pip install -r requirements.txt            # plus transformers==5.13.0 torch==2.11.0 for real data and the reranker
export AGRAG_ROOT=$PWD AGRAG_PY=$(which python) AGRAG_HF_HOME=/path/to/hf_cache
export AGRAG_VLLM_ENV=/path/to/conda/envs/vllm     # only for local Qwen3-8B (SERVE=1)
export AGRAG_API_KEY=...                           # hosted generator; or put the export line in ~/.agrag.env
# every qsub below: run from the repo root, with -V so the AGRAG_* variables reach the job
```

Other switches: `SERVE=1` (gpu.sge starts vLLM and sets `LLM_BASE_URL` / `LLM_MODEL`), `USE_API=1` (load the key file
in cpu.sge / gpu.sge), `ONLINE=1` (lift `HF_HUB_OFFLINE`), `AGRAG_HEAVY=1` (heavy tests; they need `data/`).

## Free checks [verified]

```bash
python -m pytest -q tests          # 223 passed, 11 skipped without data/
python scripts/quickstart_smoke.py
python scripts/regen_tables.py     # 12/12 identical
```

## HotpotQA / MuSiQue (Report 1)

1. **Datasets and models into `$AGRAG_HF_HOME`.** The original cache was already populated; these equivalent calls were not run.
   ```bash
   python -c "from huggingface_hub import snapshot_download as s; s('hotpotqa/hotpot_qa', repo_type='dataset', revision='1908d6afbbead072334abe2965f91bd2709910ab', allow_patterns=['distractor/*']); s('dgslibisey/MuSiQue', repo_type='dataset', revision='c8f4f8c9465fb69d31a8eae894c3fd509c4ca321'); s('Qwen/Qwen3-8B')"
   ```
   HotpotQA 345 MB, MuSiQue 260 MB, Qwen3-8B 16 GB.
2. **Reranker** [original, ~1 min; bge-reranker-v2-m3, 2.2 GB]
   ```bash
   qsub -V -v ONLINE=1 -N dl_rr -o $PWD/logs/dl_rr.log scripts/cpu.sge scripts/dl_reranker.py
   ```
3. **Corpus, splits, gold, index** [original, ~1 min each; HotpotQA corpus 627 MB + index 191 MB, MuSiQue 157 MB]
   ```bash
   qsub -V -N A_prepare -o $PWD/logs/A_prepare.log scripts/cpu.sge -m agrag.data.prepare --config configs/pilot.yaml
   qsub -V -N A_bm25    -o $PWD/logs/A_bm25.log    scripts/cpu.sge -m agrag.retrieval.bm25 --config configs/pilot.yaml
   # MuSiQue: the same two with --config configs/mq_pilot.yaml
   ```
4. **Confirmatory runs** [original; 1 GPU for the reranker + 8 slots; 15 min / $7.96 and 18 min / $10.55]
   ```bash
   qsub -V -N F_hp -o $PWD/logs/F_hp.log scripts/api_run.sge final_hp_terra final500 final500_terra S0,S1,A0,A1,S0w,S1w,MQ0,MQ1,CBf
   qsub -V -N F_mq -o $PWD/logs/F_mq.log scripts/api_run.sge final_mq_terra mq_final500 mq_final500_terra S0,S1,A0,A1,S0w,S1w,MQ0,MQ1,CBf
   ```
5. **Extra closed-book draws and forks** [original; 9 / 14 min, $4.24 / $6.64]
   ```bash
   qsub -V -N F_hp_cb -o $PWD/logs/F_hp_cb.log scripts/api_py.sge \
     "-m agrag.agent.runner --config configs/final_hp_terra.yaml --split final500 --conditions CBf --seeds 1,2 --run-id final500_terra_cbf" \
     "-m agrag.agent.fork_runner --config configs/final_hp_terra_fork.yaml --ref-run final500_terra --ref-condition A0 --run-id final500_terra_fork --rounds 1,2 --treatments base,rerank --replicates 2 --limit 250"
   # MuSiQue: final_mq_terra[_fork].yaml, mq_final500, mq_final500_terra_cbf, mq_final500_terra_fork, ref-run mq_final500_terra
   ```
6. **Forced re-answer** [original; 3 / 5 min, $2.29 / $3.12]
   ```bash
   qsub -V -N RA_hp -o $PWD/logs/RA_hp.log scripts/api_py.sge \
     "-m agrag.agent.reanswer --config configs/final_hp_terra_forced.yaml --src-run final500_terra --conditions S0,S1,A0,A1 --run-id final500_terra_forced"
   # MuSiQue: final_mq_terra_forced.yaml, mq_final500_terra[_forced]
   ```
   Steps 4–6 total $34.80.
7. **Analysis** [original; `scripts/cpu.sge` unless marked, each under 1 min]
   ```bash
   -m agrag.eval.report --config configs/final_hp_terra.yaml --run-id final500_terra_cbf --split final500 --no-chunks
   -m agrag.eval.report --config configs/final_hp_terra_fork.yaml --run-id final500_terra_fork --split final500
   scripts/final/retr_final.py analyze --dataset hotpot --run final500_terra --gold data/gold/final500.jsonl --config configs/final_hp_terra.yaml --coverage-out artifacts/final/coverage_hotpot.jsonl --out-dir artifacts/final/retr
   # gpu.sge:
   -m agrag.retrieval.e1_run --config configs/final_hp_terra.yaml --queries artifacts/final/retr/fu_q_hotpot.jsonl --out artifacts/final/retr/fu_e1_hotpot.jsonl --settings standard
   # then retr_final.py analyze again with --fu-e1 artifacts/final/retr/fu_e1_hotpot.jsonl
   scripts/final/loop_final.py --dataset hotpot --run final500_terra --fork-run final500_terra_fork --cbf-run final500_terra_cbf --gold data/gold/final500.jsonl --chunks data/corpus/chunks.jsonl --coverage artifacts/final/coverage_hotpot.jsonl --out artifacts/final/loop/final500_terra
   -m agrag.eval.judgment_sheet build --dataset hotpot --run final500_terra --gold data/gold/final500.jsonl --out artifacts/final/annotation/hotpot
   # the same for MuSiQue (mq_final500_terra, data/musique/...)
   scripts/analysis/eval_final_driver.py prereg --reference-m 0.135
   scripts/analysis/eval_xcheck_retr.py --out artifacts/final/crosscheck_E_on_R.json
   scripts/final/crosscheck_A_on_E.py
   scripts/analysis/eval_xcheck_titles.py
   scripts/final/xcheck_loop_R.py
   ```
8. **Qwen3-8B replication** [original; gpu.sge, 1 GPU (96 GB) + 16 slots, 4 min each, no API]
   ```bash
   SERVE=1 qsub -V -N Q_hp -o $PWD/logs/Q_hp.log scripts/gpu.sge -m agrag.agent.runner --config configs/pilot.yaml --split final500 --conditions S0,S1,A0,A1 --run-id final500_qwen
   # MuSiQue: configs/mq_pilot.yaml --split mq_final500 --run-id mq_final500_qwen
   -m agrag.eval.report --config configs/pilot.yaml --run-id final500_qwen --split final500
   -m agrag.eval.prereg --dataset hotpot --run final500_qwen --gold data/gold/final500.jsonl --coverage artifacts/final/coverage_hotpot.jsonl --config configs/pilot.yaml --out artifacts/final/qwen/prereg_hotpot.json
   -m agrag.eval.prereg --combine artifacts/final/qwen/prereg_hotpot.json artifacts/final/qwen/prereg_musique.json --out artifacts/final/qwen/prereg_combined.json
   ```
9. **Controller-fix study** [original; 7 / 10 min, $3.93 / $6.32]
   ```bash
   qsub -V -N FX1_hp -o $PWD/logs/FX1_hp.log scripts/api_py.sge \
     "-m agrag.agent.runner --config configs/fix_hp_terra.yaml --split diag300 --conditions A1,A1e,A1x,A1ex,A1t4 --run-id diag300_fix" \
     "-m agrag.eval.report --config configs/fix_hp_terra.yaml --run-id diag300_fix --split diag300"
   # MuSiQue: fix_mq_terra, mq_diag300, mq_diag300_fix
   scripts/final/fix_stage1.py --hotpot-run diag300_fix --musique-run mq_diag300_fix      # cpu.sge
   ```

## AVeriTeC (Report 1, Appendix B)

1. **Download** [original, 7 min]
   ```bash
   qsub -V -v ONLINE=1 -N av_dl -o $PWD/logs/av_dl.log scripts/cpu.sge scripts/averitec/download.py
   ```
2. **Build** [original; 46 min for dev; about 110 GB under `data/averitec`; the pooled index build peaked near 330 GB RAM]
   ```bash
   qsub -V -pe smp 32 -N av_build -o $PWD/logs/av_build.log scripts/cpu.sge scripts/averitec/build.py configs/av_dev_terra.yaml corpus,splits,gold,index
   # diagnostics without the fact-check filter: build.py configs/av_dev_nofilter.yaml corpus,index
   # training-claim check: build.py configs/av_train_terra.yaml corpus,splits,gold,index
   ```
   The training-claim check reads the knowledge store of 30 training claims from `AGRAG_SBR_KB_TRAIN`, a file from the
   team's earlier phase that is not in this repository. It is only a prompt and cost check; the dev run does not need it
   (pass your own forecast file or cap).
3. **Training-claim check** [original, ~$0.59]
   ```bash
   qsub -V -N av_tr -o $PWD/logs/av_tr.log scripts/api_py.sge \
     "-m agrag.agent.runner --config configs/av_train_terra.yaml --split av_train30 --conditions S0,S1,A0,A1 --run-id av_train30_terra --max-usd 1.0" \
     "-m agrag.agent.runner --config configs/av_train_terra.yaml --split av_train30 --conditions CBf --seeds 0,1,2 --run-id av_train30_terra_cbf --max-usd 0.3" \
     "-m agrag.agent.reanswer --config configs/av_train_terra.yaml --src-run av_train30_terra --run-id av_train30_terra_forced --max-usd 0.5" \
     "-m agrag.eval.averitec_report analyse --config configs/av_train_terra.yaml --split av_train30 --main av_train30_terra --forced av_train30_terra_forced --cbf av_train30_terra_cbf --out artifacts/averitec/train30_results.json"
   # cpu.sge: scripts/averitec/premise.py
   #          scripts/averitec/forecast.py configs/av_train_terra.yaml av_train30_terra av_train30_terra_forced av_train30_terra_cbf artifacts/averitec/premise.json
   ```
4. **Dev run: S0/S1/A0/A1, forced re-answer, closed-book ×3** [original; 21 min, $12.34]
   ```bash
   qsub -V -l m_mem_free=24G -N av_dev -o $PWD/logs/av_dev.log scripts/api_py.sge \
     "scripts/averitec/dev_driver.py --cap-total 15 --spent-before 0.589325 --forecast artifacts/averitec/forecast.json"
   ```
5. **Analysis** [original; cpu.sge]
   ```bash
   scripts/averitec/spend.py configs/av_dev_terra.yaml av_train30_terra:loop av_train30_terra_cbf:loop av_train30_terra_forced:forced av_dev500_terra:loop av_dev500_terra_forced:forced av_dev500_terra_cbf:loop
   -m agrag.eval.averitec_report analyse --config configs/av_dev_terra.yaml --split av_dev500 --main av_dev500_terra --forced av_dev500_terra_forced --cbf av_dev500_terra_cbf --out artifacts/averitec/results.json
   scripts/averitec/merge_results.py
   scripts/averitec/behaviour_counts.py
   scripts/averitec/results_tables.py artifacts/averitec/results.json        # [verified]
   ```
6. **Qwen3-8B replication** [original; 12 min, no API]
   ```bash
   SERVE=1 qsub -V -N av_qwen -o $PWD/logs/av_qwen.log scripts/gpu.sge scripts/averitec/run_qwen.py
   ```

## BrowseComp-Plus (Report 2; about $25 hosted in total)

Do not publish question, answer, query or document text from this benchmark.

1. **Download** [original, 1 min; the qrels in `artifacts/ext/` come from BrowseComp-Plus commit 046949032b]
   ```bash
   qsub -V -v ONLINE=1 -N bcp_dl -o $PWD/logs/bcp_dl.log scripts/cpu.sge scripts/bcp/download.py
   ```
2. **Build** [original; 12 min, peak RSS 22 GB, `data/bcp` 4.1 GB]
   ```bash
   qsub -V -pe smp 16 -N bcp_build -o $PWD/logs/bcp_build.log scripts/cpu.sge scripts/bcp/build.py configs/bcp_terra.yaml
   ```
3. **Audits** [original]
   ```bash
   scripts/bcp/audit_rerank.py configs/bcp_terra.yaml          # gpu.sge
   scripts/bcp/check_dups.py configs/bcp_terra.yaml
   scripts/bcp/audit_bm25.py configs/bcp_terra.yaml "k1=1.5,b=0.75;stemmer=porter"   # -pe smp 16, 6 min
   ```
   The last one builds `artifacts/bcp_audit/bm25_k11.5_b0.75`, which arm M of `bcp_v2_luna` requires.
4. **Premise runs** [original, api_py.sge; $1.96 / $0.34 smoke, $6.33 terra pilot, $1.21 luna pilot]
   ```bash
   "-m agrag.agent.runner --config configs/bcp_terra.yaml --split bcp_smoke10 --conditions CBf,S0,S1,A0,A1 --run-id bcp_smoke10_terra --max-usd 2.0"
   "-m agrag.agent.runner --config configs/bcp_luna.yaml  --split bcp_smoke10 --conditions CBf,S0,S1,A0,A1 --run-id bcp_smoke10_luna  --max-usd 1.0"
   "-m agrag.agent.runner --config configs/bcp_terra.yaml --split bcp_pilot40 --conditions CBf,S0,S1,S0w,S1w,A0,A1 --run-id bcp_pilot40_terra --limit 20 --max-usd 7.0"
   "-m agrag.agent.runner --config configs/bcp_luna.yaml  --split bcp_pilot40 --conditions CBf,S0,S1,S0w,S1w,A0,A1 --run-id bcp_pilot40_luna --max-usd 3.0"
   ```
5. **Judge and report, per run** [original]
   ```bash
   qsub -V -N judge -o $PWD/logs/judge.log scripts/api_py.sge \
     "-m agrag.eval.judge --config $CFG --run-id $RUN --split $SPLIT" "-m agrag.eval.report --config $CFG --run-id $RUN --split $SPLIT"
   ```
6. **Premise analysis and failure decomposition** [original]
   ```bash
   -m agrag.eval.bcp_premise summary --runs terra=artifacts/runs/bcp_pilot40_terra luna=artifacts/runs/bcp_pilot40_luna --out artifacts/bcp/premise
   scripts/bcp/loop_premise.py --runs bcp_smoke10_terra bcp_smoke10_luna bcp_pilot40_terra bcp_pilot40_luna --out artifacts/bcp/loop_premise.json
   scripts/bcp/failure_decomp.py --phase rerank200      # gpu.sge, 8 min
   scripts/bcp/failure_decomp.py --phase analyse
   scripts/bcp/failure_decomp.py --phase tables         # [verified]
   scripts/bcp/phrase_replay.py
   ```
7. **Stage-1 arms and Stage-0 screens** [original, $1.37]
   ```bash
   scripts/api_run.sge bcp_stage1_luna bcp_smoke10 bcp_smoke10_s1 A1,A1r,A1x,A1s,A1xs,A1k10,A1T30 --max-usd 2
   scripts/bcp/dump_arms.py --run bcp_smoke10_s1 --arms A1 A1r A1x A1s A1xs A1k10 A1T30
   scripts/bcp/stage1_report.py --split bcp_smoke10 --arms A1=bcp_smoke10_s1 A1r=bcp_smoke10_s1 A1x=bcp_smoke10_s1 A1s=bcp_smoke10_s1 A1xs=bcp_smoke10_s1 A1k10=bcp_smoke10_s1 A1T30=bcp_smoke10_s1 --out artifacts/bcp/smoke10_arms.json --md artifacts/bcp/smoke10_arms.md
   scripts/bcp/stage0_screens.py                        # gpu.sge, 6 min
   ```
8. **V2 pilot and development run** [original]
   ```bash
   scripts/api_run.sge bcp_v2_luna bcp_pilot40 bcp_v2_pilot20 B1,B2,M1,M2,C1 --limit 20 --max-usd 2.9     # $1.59; then judge, scripts/bcp/v2_pilot_report.py
   scripts/api_run.sge bcp_v2_luna bcp_dev150 bcp_v2_dev150 B1,M1,C1 --max-usd 9.4                        # 27 min, $9.39, hit the cap
   #   resumed: scripts/bcp/dev_resume.py prepare; the same command with --max-usd 1.90 ($0.97); scripts/bcp/dev_resume.py verify
   scripts/api_run.sge bcp_v2_luna bcp_dev150 bcp_v2_dev150_rep30 B2,M2 --limit 30 --max-usd 1.5          # $1.29
   scripts/bcp/dev_m200_replay.py --run bcp_v2_dev150 --arm B1 --split bcp_dev150                         # gpu.sge, 23 min
   scripts/bcp/v2_dev_report.py
   ```
   The split `bcp_final300` was not used by any agent run until the confirmation of 2026-11-30 (below).

## Known gaps

- A few recorded files came from one-off scripts that are not in the repository: `artifacts/averitec/premise_counts.json`,
  `artifacts/averitec/trajectory_picks.json`, and the LLM label files `artifacts/final/annotation/*/labels_llm_{A,B}.csv`.
- A config hash recorded in a run depends on the checkout path, so runs started from a new location cannot resume the
  original runs (which are not shipped).

## Add-ons of 2026-11-30

All three reuse the runs above (their raw traces under `artifacts/runs/` are not shipped, so the analysis scripts need a
re-run of those first). `scripts/timing/run.sge "<python args>" ...` runs the given invocations in order and stops at
the first failure. Every paid command is capped (`generator.max_usd` in the config, or `--max-usd`).

1. **Reranking schedules** (`docs/TIMING_PROTOCOL.md`, $6.79, then $4.93 for the follow-up)
   ```bash
   python -m agrag.agent.fork_runner --config configs/timing_mq_terra_full.yaml --ref-run mq_final500_terra --ref-condition A0 \
       --run-id timing_mq_terra_full250 --rounds 1 --treatments base,rerank --continuation rerank --replicates 2 --limit 250
   # HotpotQA: configs/timing_hp_terra_full.yaml, --ref-run final500_terra, --run-id timing_hp_terra_full250
   python scripts/timing/analyse.py && python scripts/timing/recheck.py && python scripts/timing/figure.py
   python scripts/timing/reanswer_cells.py --dataset musique --config configs/timing_mq_terra_followup.yaml   # and hotpot
   python scripts/timing/followup.py
   ```
2. **Hybrid first stage** (`docs/HYBRID_PROTOCOL.md`, $2.68). Needs dense chunk embeddings at
   `artifacts/cache/dense_analysis/bge.npy` (written by `scripts/analysis/retr_firststage.py`).
   ```bash
   python scripts/hybrid/premise.py && python scripts/hybrid/check_stack.py          # no LLM call
   python -m agrag.agent.runner --config configs/hybrid_hp_terra.yaml --split final500 --conditions S1b,A1b --run-id hybrid_hp_b --max-usd 2.8
   python -m agrag.agent.runner --config configs/hybrid_hp_terra.yaml --split final500 --conditions S1h,A1h --run-id hybrid_hp_h --max-usd 2.8
   python scripts/hybrid/analyse.py
   ```
3. **BrowseComp-Plus confirmation** (`docs/BCP_PROTOCOL_V2.md`, addendum of 2026-11-30; $21.58). The split
   `bcp_final300` has now been used once, by this run.
   ```bash
   python -m agrag.agent.runner --config configs/bcp_v2_luna.yaml --split bcp_final300 --conditions B1,M1,C1 --run-id bcp_v2_final300 --max-usd 26
   python scripts/bcp/final_gate.py traces --run bcp_v2_final300 --split bcp_final300
   python -m agrag.eval.judge --config configs/bcp_v2_luna.yaml --run-id bcp_v2_final300 --split bcp_final300 --max-usd 0.5
   python scripts/bcp/final_gate.py judged --run bcp_v2_final300 --split bcp_final300
   python scripts/bcp/v2_dev_report.py --run bcp_v2_final300 --rep-run none --split bcp_final300 --out artifacts/bcp/v2_final.json
   ```
   The last command reads the budget ledger (`scripts/timing/ledger.py`); reserve and close an entry named
   `bcp_final_run1` around the run.

The paper-style report page is generated by `python scripts/site/build_course_report.py`, then
`python scripts/site/build_site.py . https://github.com/EvenEureka/reranking-in-the-loop`.
