# BrowseComp-Plus V2 Confirmation on `bcp_final300` — complete

2026-11-30. Protocol `docs/BCP_PROTOCOL_V2.md`, "Paid arms" item 4 and the 2026-11-30 addendum. Run `bcp_v2_final300`
(B1, M1, C1 on all 300 questions, one draw each), config `configs/bcp_v2_luna.yaml`. Numbers:
`scripts/bcp/v2_dev_report.py --run bcp_v2_final300 --rep-run none --split bcp_final300` → `artifacts/bcp/v2_final.json`.
Generator gpt-6-luna (effort low), judge gpt-6.1-terra. 900 trajectories, no failure; 900 resolved judgments; no
generation-cache hit (no completion replayed from Development). The run was not interrupted and not resumed.

These 300 questions had previously contributed to aggregate BM25 parameter comparisons, but had not been run by an
agent.

| arm | accuracy | gold document shown | searches | cap stops | USD / question |
|---|---|---|---|---|---|
| B (official BM25 parameters + reranker, T = 20) | 0.443 (133 / 300) | 0.640 | 13.9 | 164 | 0.0202 |
| M (B with BM25 k1 = 1.5, b = 0.75) | 0.593 (178 / 300) | 0.773 | 11.9 | 124 | 0.0166 |
| C (B with T = 30) | 0.477 (143 / 300) | 0.660 | 19.1 | 157 | 0.0344 |

| contrast | accuracy difference [95%] | USD / question difference [95%] |
|---|---|---|
| M − B (primary) | +0.150 [+0.103, +0.200] | −0.0036 [−0.0048, −0.0025] |
| M − C (secondary) | +0.117 [+0.070, +0.163] | −0.0178 [−0.0202, −0.0155] |
| C − B | +0.033 [−0.007, +0.073] | +0.0142 [+0.0121, +0.0162] |

- M against B: 54 questions rescued (B wrong, M right), 9 lost, 124 both right, 113 both wrong. In 50 of the 54
  rescued questions M displays a gold document absent from B's whole trajectory. Gold displayed: gained on 50
  questions, lost on 10. Searches per question −1.99 [−2.62, −1.41].
- M against C: 46 rescued, 11 lost. C against B: 23 rescued, 13 lost.
- C, rounds 21–30: gold first displayed on 13 questions, 7 answered correctly; generator cost of those rounds $4.20.
  Descriptive: the controller sees its remaining budget.
- Under the automated judge, M exceeds C by 11.7 points [7.0, 16.3], satisfying the protocol's numerical superiority
  criterion (lower bound above zero). The blind human check of treatment-discordant judgments is still owed before
  the claim is made; the ids are in `artifacts/bcp/v2_final_discordant_ids.json` (ids only).

**Spend.** Generator $21.35 (one invocation, cap $26), judge $0.22.

**Review.** Codex (thread 01a22b1a…) reviewed the design before the split was opened (two NO-GO rounds on
completeness gates, wrapper, resume script and ledger, then GO) and afterwards recomputed every number above from the
raw traces and judge rows with its own code, including the three intervals; all matched.
