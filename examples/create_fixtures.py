"""Maintain explicit example manifests; never executed on imported projects."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def write(p,v):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2)+'\n')

def base():
 return {'version':1,'project':{},'profile':{'language':'English','tone':'precise and cautious','plot_color':'#286b94'},
 'template':{'name':'neurips2026','mode':'preprint','total_page_limit':None},
 'model':{'provider':'researcher','model':None,'timeout_seconds':60,'max_output_tokens':6000},
 'budget':{'max_calls':4,'max_tokens':200000,'max_input_bytes':100000,'max_retries':1,'max_usd':None,'compile_timeout_seconds':120,'compile_attempts':1}}
c=base();p=c['project'];metrics=[]
def metric(eid,source,pointer,label,group,ds,kind,condition,regime,n,unit='F1 points',scale=100,ci=True,caveat='',decimals=1):
 d=dict(id=eid,source='data/'+source+'.json',pointer=pointer,label=label,group=group,dataset=ds,
 metric=kind,condition=condition,regime=regime,sample_size=n,unit=unit,scale=scale,decimals=decimals,
 split='held-out' if regime=='primary' else 'follow-up',aggregation='reported paired aggregate',
 caveat=caveat or 'Reported bootstrap interval; raw trajectories are not included.')
 if ci:d['ci']=[pointer.rsplit('/',1)[0]+'/lo',pointer.rsplit('/',1)[0]+'/hi']
 metrics.append(d)
for ds,label in [('hotpot','HotpotQA'),('musique','MuSiQue')]:
 for k,name in [('S','single round'),('A','agent'),('D','interaction')]:
  metric(ds+'_'+k,'final__prereg_'+ds+'_summary','/policies/official/f1/'+k+'/mean',label+' '+name,
  'Primary reranking effects',label,'answer F1 contrast',name,'primary',500)
for k,name in [('new','New in first round'),('new_found_later_by_A1b','Later found by baseline'),('new_never_by_A1b','Never found by baseline')]:
 metric('hybrid_'+k,'hybrid__summary','/round1/'+k,name,'Hybrid support-sentence overlap','HotpotQA','support sentences',k,'hybrid',500,
 unit='supporting sentences',scale=1,ci=False,decimals=0,caveat='Counts supporting sentences, not questions; descriptive overlap, not a causal decomposition.')
for ds,label in [('hotpot','HotpotQA'),('musique','MuSiQue')]:
 for k,name in [('RB-BB','first round'),('RR-RB','later rounds')]:
  metric(ds+'_'+k,'timing__summary','/'+ds+'/contrasts/'+k+'/f1/mean',label+' '+name,
  'Reranking timing effects',label,'answer F1 contrast',k,'timing',250,caveat='Two replicates per question; generation dates differ; smaller date control remains uncertain.')
for arm,name in [('B1','Baseline'),('M1','Changed BM25'),('C1','Larger search cap')]:
 metric('bcp_'+arm,'bcp__v2_final','/arms/'+arm+'/accuracy',name,'BrowseComp-Plus accuracy','BrowseComp-Plus','judge accuracy',arm,'bcp',300,
 unit='percent',ci=False,caveat='Automated judge; blind human adjudication pending. Different generator, corpus and horizon from short-horizon studies.')
 metric('cost_'+arm,'bcp__v2_final','/arms/'+arm+'/usd_per_q_equiv',name,'BrowseComp-Plus generator cost','BrowseComp-Plus','generator cost',arm,'bcp',300,
 unit='USD per question',scale=1,ci=False,decimals=4,caveat='Generator cost only, not full system cost.')
metric('bcp_delta','bcp__v2_final','/contrasts/M_B/accuracy/diff','Changed BM25 minus baseline','BrowseComp-Plus paired contrast',
 'BrowseComp-Plus','judge accuracy contrast','M_B','bcp',300,unit='percentage points',caveat='Automated judge; blind human adjudication pending.')
p.update(title='When Does Better Retrieval Help a Search Agent?',authors='Wanxin Huang, Yinuo Yang, Yiwen Lu',
 goal='Evaluate how retrieval improvements change answer quality inside and outside an iterative search loop, while keeping primary, timing, hybrid and long-horizon regimes separate.',
 methods='The primary study compares matched single-round and at-most-three-search agents on held-out HotpotQA and MuSiQue questions. Each search retrieves forty BM25 candidates; the reranked condition applies bge-reranker-v2-m3 and displays four passages. A shared answerer scores official answer F1. Follow-up timing, hybrid and BrowseComp-Plus settings are separate studies, not pooled replications.',
 limitations='Only aggregate snapshots are included. Bootstrap intervals are reported, not independently recomputed. Timing controls remain uncertain. BrowseComp-Plus human adjudication is pending. Generator cost excludes other system components.',
 metrics=metrics,context=['evidence/docs__TIMING_PROTOCOL.md','evidence/docs__BCP_PROTOCOL_V2.md'],bibliography='references.bib',
 identities=[{'name':'hybrid sentence partition','terms':{'hybrid_new':1,'hybrid_new_found_later_by_A1b':-1,'hybrid_new_never_by_A1b':-1}},
 {'name':'BM25 accuracy contrast','terms':{'bcp_M1':1,'bcp_B1':-1,'bcp_delta':-1}},
 {'name':'Hotpot interaction','terms':{'hotpot_A':1,'hotpot_S':-1,'hotpot_D':-1}},
 {'name':'MuSiQue interaction','terms':{'musique_A':1,'musique_S':-1,'musique_D':-1}}])
p['draft']={'abstract':'''Retrieval improvements affect both the evidence available to an answerer and the behavior of an iterative search policy. We compare matched single-round and short-horizon agent settings, then examine separate timing, hybrid-retrieval and long-horizon sensitivity studies. On HotpotQA, reranking improves single-round answer F1 by {{hotpot_S}} points and agent F1 by {{hotpot_A}} points. The hybrid baseline later retrieves {{hybrid_new_found_later_by_A1b}} of {{hybrid_new}} supporting sentences newly exposed in the first round. Later-round reranking on MuSiQue has a reported {{musique_RR-RB}}-point gain, with generation-date uncertainty. In the separate BrowseComp-Plus setting, changed BM25 parameters increase automated-judge accuracy from {{bcp_B1}} to {{bcp_M1}} percent; blind human adjudication remains pending. The evidence supports evaluating retrieval within the consuming policy, not a universal allocation rule.''',
 'sections':[
 {'heading':'Introduction','text':'''Retrieval-augmented generation connects external evidence to language generation [@lewis2020rag]. A stronger retriever can expose useful evidence earlier, but an iterative agent can also find some of that evidence in subsequent searches. Consequently, an answer-quality gain measured in a single retrieval pass need not transfer unchanged to a search loop. Final accuracy alone also omits search savings and the cost of repeated retrieval.

This study asks how the measured benefit of a fixed retrieval intervention changes inside an iterative policy. It distinguishes answer improvement, supporting-evidence exposure and generator cost. The primary comparison fixes retrieval and answer-generation components across single-round and agent settings. Follow-up comparisons vary the timing of reranking or candidate generation. A separate long-horizon sensitivity study examines BM25 parameters and a larger search cap.

The contribution is an empirical comparison and a set of bounded observations. The experiments do not introduce a new retrieval model or establish a universal causal mechanism for agent failures. The evidence packaged here consists of aggregate snapshots and protocols; this paper-generation run does not repeat the original experiments.'''},
 {'heading':'Related work','text':'''Iterative retrieval creates a dependence between evidence already observed and future searches. IRCoT interleaves retrieval and reasoning for multi-step questions [@trivedi2023ircot]. Our comparison instead holds retrieval components fixed to study the difference between single-round and closed-loop use. Reranking and its compute tradeoffs have also been studied in deep search [@sharify2026rerank]. The present generator-cost quantities do not measure all-component compute.

HotpotQA provides supporting-sentence annotations [@yang2018hotpot], while MuSiQue builds connected multi-hop questions [@trivedi2022musique]. BrowseComp-Plus supplies a distinct fixed-corpus deep-search setting [@chen2026browse]. These benchmarks permit different analyses: completion of annotated supporting sentences is not the same outcome as exposure of a gold document. Supplied reference metadata is retained for author verification.'''},
 {'heading':'Experimental design','text':'''The primary experiment evaluates five hundred held-out questions per short-horizon dataset. It compares a single BM25 retrieval pass, a reranked single pass, a baseline agent and a reranked agent. Each search retrieves forty candidates; the reranker reorders those candidates and four passages are displayed. Agents may search at most three times. Retrieval and answer generation are shared across the relevant conditions; the evidence-only answer policy permits abstention, scored as zero. The recorded primary generator is gpt-6.1-terra at low reasoning effort. No component is trained for this comparison.

The interaction contrast subtracts the single-round reranking gain from the agent reranking gain. A negative interaction indicates attenuation inside the loop, not harm from reranking itself. Reported intervals come from paired question-level bootstrap aggregates, with stratification where specified by the protocol. The aggregate package is insufficient to independently reconstruct all uncertainty estimates.

The timing follow-up compares baseline and reranked display in the first versus later rounds, using two replicates on two hundred fifty questions per dataset. Baseline and first-round-reranked trajectories originated earlier than the additional continuations. A smaller fresh-date control therefore remains important for interpretation. These cells must not replace the primary-study cells.

The hybrid follow-up changes the candidate first stage while retaining reranking. Its sentence-overlap analysis is descriptive. The separate BrowseComp-Plus study uses three hundred questions, a different generator, corpus, evaluation metric and longer search horizon. Its three arms compare baseline BM25, changed BM25 parameters and a larger search cap. This setting is not pooled with short-horizon F1 results.'''},
 {'heading':'Results','text':'''On HotpotQA, the single-round F1 gain is {{hotpot_S}} points and the agent gain is {{hotpot_A}} points, yielding an interaction of {{hotpot_D}} points. On MuSiQue, the corresponding gains are {{musique_S}} and {{musique_A}} points, with an interaction of {{musique_D}} points. Intervals in the accompanying evidence figures preserve the distinction between clearly estimated changes and uncertain contrasts. A point estimate alone is not evidence of equivalence or a universal rule.

Hybrid retrieval newly exposes {{hybrid_new}} supporting sentences in the first round. The baseline agent subsequently finds {{hybrid_new_found_later_by_A1b}} and never finds {{hybrid_new_never_by_A1b}}. These are sentence counts, not numbers of questions. The overlap is compatible with recovery of some early evidence, but is not a causal decomposition of the answer-quality effect.

In the timing setting, later-round reranking on MuSiQue yields {{musique_RR-RB}} F1 points relative to first-round-only reranking. The corresponding HotpotQA contrast is {{hotpot_RR-RB}} points. Generation-date differences and the smaller date control limit attribution, so these follow-up scores remain separate from the primary comparison.

In BrowseComp-Plus, automated-judge accuracy is {{bcp_B1}} percent for baseline BM25, {{bcp_M1}} percent for changed parameters, and {{bcp_C1}} percent for the larger search cap. The changed-parameter minus baseline contrast is {{bcp_delta}} percentage points. Generator costs are {{cost_B1}}, {{cost_M1}}, and {{cost_C1}} USD per question, respectively. These costs exclude retrieval and other system components. The accuracy comparison remains subject to blind human adjudication.'''},
 {'heading':'Discussion and limitations','text':'''The results favor reporting retrieval effects within the policy that consumes retrieved evidence. A stronger first stage may change both what an answerer sees and whether an agent continues searching. Supporting-evidence overlap describes one observed pattern but cannot independently establish the mechanism behind an answer-quality contrast. Predictive coverage moderation should not be promoted to a causal recoverability law.

Several constraints remain. The benchmark-derived corpus differs from an open-web deployment. Follow-up experiments differ in generation date and configuration. Automated-judge accuracy in BrowseComp-Plus is not human-confirmed accuracy, and its generator-cost accounting is incomplete as a system-cost measure. Aggregate snapshots cannot audit every raw trajectory or regenerate the bootstrap distribution. Existing protocols and reports may contain provisional interpretations; the explicit numerical manifest is the source of the displayed values.

This rebuilt working draft binds reported result numbers to evidence IDs. The binding checks data consistency and provenance, not scientific correctness. Authors must review the methodological descriptions, references, scope of claims, venue requirements and final visual presentation.'''},
 {'heading':'Conclusion','text':'''Retrieval gains depend on how evidence is consumed. The primary short-horizon comparison, the separate timing and hybrid follow-ups, and the independent long-horizon sensitivity study illustrate distinct outcomes that should not be collapsed into a single effect. Reporting answer quality, evidence exposure and bounded cost measures together provides a clearer account of what changed. Human adjudication and date-control uncertainty remain open, and no universal retrieval-allocation rule is established.'''}
 ],'questions':['Confirm author details and wording against original protocols.','Complete blind human adjudication for BrowseComp-Plus.','Retain or resolve the timing/date-control limitation.','Verify supplied references and complete the official venue checklist.','This is a deterministic researcher-draft reconstruction, not a live model writing-quality evaluation.']}
# Clean the harmless trailing editorial markers used above.
for s in p['draft']['sections']:s['text']=s['text'].rstrip(" '")
p['forbidden_claim_phrases']=['human-judged','human judged']
p['strict_numeric_bindings']=True
write(ROOT/'retrieval/paperagent.json',c)
s=base();s['profile']['plot_color']='#8e4585'
s['model'].update(provider='mock',model='mock-v1')
s['project']={'title':'Synthetic cooling comparison','authors':'Alex Rivera','goal':'Compare cooling strategies in a synthetic thermal fixture; lower temperature is better.',
 'methods':'Synthetic independent temperature readings; no real-world experimental claim.', 'limitations':'Synthetic fixture for software validation only.',
 'metrics':[{'id':'passive_temp','source':'thermal.csv','pointer':'/0/kelvin','dataset':'synthetic thermal','metric':'temperature','condition':'passive','group':'Cooling strategies','label':'Passive','unit':'K','scale':1,'decimals':2,'caveat':'Synthetic data.'},
 {'id':'active_temp','source':'thermal.csv','pointer':'/1/kelvin','dataset':'synthetic thermal','metric':'temperature','condition':'active','group':'Cooling strategies','label':'Active','unit':'K','scale':1,'decimals':2,'caveat':'Synthetic data.'}], 'context':[]}
write(ROOT/'thermal/paperagent.json',s)
(ROOT/'thermal/thermal.csv').write_text('strategy,kelvin\npassive,305.25\nactive,298.50\n')
