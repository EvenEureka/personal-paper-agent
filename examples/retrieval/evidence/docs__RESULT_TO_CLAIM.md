# Result-to-claim verdict, 2026-11-13

Judge: Codex (gpt-6-astra, ultra), read-only on the repository, ARIS result-to-claim, thread
`01a1d844-5037-7ec2-b5d6-caae336aaaca`. No integrity audit was run, so the verdict is provisional in that sense.

| # | candidate claim | supported | allowed wording |
|---|---|---|---|
| 1 | Reranker gain turns into saved searches inside the agent when one reranked round completes the evidence | partial (pattern: high confidence; mechanism: medium) | "In these short-horizon systems, first-round support completion predicts substantial attenuation of reranking's answer gains inside the agent, accompanied by fewer searches." |
| 2 | Most of the interaction is an abstention-policy effect | partial | "Most of the primary model's observed HotpotQA interaction depends on answer policy, but coverage moderation persists without frequent abstention." |
| 3 | On BrowseComp-Plus the bottleneck is reaching the gold page, not stopping or display | partial (pilot only) | "Failure to bring a gold document into the candidate set dominated these pilot failures; premature voluntary stopping was uncommon, while passage visibility and evidence use remained relevant." |
| 4 | First-stage parameters matter more per dollar than extra rounds | partial, medium confidence | "On 150 development questions, the selected BM25 parameter change improved judged accuracy while lowering generator cost; its accuracy advantage over a 30-round policy remains unresolved." |
| 5 | Controller-prompt fixes and passive notices do not change a frozen agent's search behaviour | **no** | "The tested prompt changed search behaviour without demonstrated F1 improvement; frequent passive notices showed no benefit in a small exploratory test." |

## Diagnosis

"We can barely detect anything" is inaccurate. Detected clearly: both single-round reranking gains, the MuSiQue agent
gain, HotpotQA's negative interaction, the pre-registered moderation, fewer rounds, the stop shift in forks, the
answer-policy sensitivity, the open-weight replication. What is accurate: the later questions had limited payoff and
several contrasts were planned below the design's resolution (about 0.10 at n = 150, 0.07 at n = 300).

Correction to the lead's noise argument: baseline run-to-run item disagreement was 7 of 30, but accuracy moved only
16/30 → 15/30. Item disagreement is not a 23-point band around mean accuracy and does not cancel the +0.08 difference.

Design errors attributed to the lead: (1) picking convenient modifications before measuring their headroom;
(2) treating a visible symptom (repeated queries) as an actionable mechanism; (3) moving to a harder benchmark before
checking it could answer the same question; (4) contrasts below resolution; (5) over-reading narrow nulls
("these prompts did not improve F1" became "instructing the controller cannot repair the failures").

## Strongest thing to show

The short-horizon controlled study. Allowed sentence: "On 500 held-out questions each from HotpotQA and MuSiQue,
reranking's answer-F1 benefit was substantially more attenuated inside a three-round agent when its first-round pack
completed annotated support, while matched-state pack swaps produced a clear shift toward stopping."

## Ranked next steps (reviewer's subjective chance of a reportable deliverable)

1. Stop expanding; write up what exists; finish human checks; tighten claims (90–100%).
2. Does fixed-query replay predict live continuation effects? Matched saved states, local repeated continuations (60–80%).
3. Long-horizon evaluation-noise replication with local models (60–80%); novelty risk higher than our survey suggested.
4. Stronger retrieval reference on competent open-weight agents (60–85%); engineering value, weak novelty.
5. Recovery from a wrong-entity commitment (30–50%): one of several options, not the best default; RAAC and a
   hypothesis-search paper already redirect agents; needs a prevalence and online-detectability test first.

Two works cited by the reviewer in items 3 and 5 (arXiv 2610.05034, 2609.01294) have **not** been verified by us.

## Corrections owed in `docs/FINAL_REPORT.md` (not yet applied)

- §3 "Which layer to change": "not repaired by instructing the controller" over-reads the null; the entity prompt did
  change behaviour (fewer rounds), it did not improve F1.
- Summary point 4 and the closing sentence: state as predictive moderation, not a recoverability rule.
- Fork rate 0.220 is all action flips (overwhelmingly search → finish), and should be worded so.
