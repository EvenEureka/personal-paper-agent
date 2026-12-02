# Personal Paper Agent Harness：研究与设计 RFC

状态：设计提案，不代表新增能力已实现。调研日期：2026-12-01（用户时区）。
代码基线：`bd26a2e`。本轮没有启动付费模型实验。

## 1. 结论与研究定位

产品目标：研究者交付已完成实验、方法说明和参考文献后，系统产生可编辑、可追踪、可重建的论文工作稿，并明确指出尚需研究者决定的事项。

`Personal Paper Agent = interchangeable LLM + personal-paper-agent-harness`。
Harness 是控制执行的程序：它决定可读输入、上下文、工具、验证、状态转换、预算和停止条件。提示词是其中一部分。GitHub 是代码与评测版本控制入口，不是 harness 本身。

建议的可检验贡献：**保留证据来源及适用范围的写作中间表示，加上可验证、可恢复的修订执行，能否降低事实错误与人工纠错成本。**
这还不是创新性或有效性已经成立的结论。需要与直接写作、普通循环和相近论文系统比较。

## 2. 已查阅的一手资料及适用边界

| 来源 | 读到的机制 | 本项目采用/不直接迁移的内容 |
|---|---|---|
| [S1 Anthropic: Effective harnesses](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) | 初始化、逐步推进、持久进展记录、完成验证 | 恢复依赖结构化工件；不以会话摘要代替事实源。软件开发案例不能直接证明论文质量提升。 |
| [S2 Anthropic: Agent evals](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) | 区分任务、trial、轨迹、结果和不同 grader；隔离试验 | 分开生产 harness 与评测 harness，代码/模型/人工分层评测；校准模型裁判。 |
| [S3 PaperBench](https://openai.com/index/paperbench/) | 用细化 rubric 评判研究复现，并单独评估裁判 | 借鉴按任务拆分验收。它评测复现实验，不是本项目的实验到论文转换任务。 |
| [S4 FActScore](https://aclanthology.org/2023.emnlp-main.741/) | 将长文本拆为原子事实，检查来源支持 | 对论文主张逐条标注；原研究的事实精度指标不能替代方法有效性与统计解释。 |
| [S5 ALCE](https://aclanthology.org/2023.emnlp-main.398/) | 引用生成与引用质量评测 | 引用 key 合法不等于引用支持论断；分别检查引用支持和覆盖。 |
| [S6 Agent Laboratory](https://aclanthology.org/2025.findings-emnlp.320/) | 文献、实验、报告阶段及人的反馈 | 借鉴阶段工件与反馈入口；我们暂不执行新实验，边界更窄。 |
| [S7 PaperOrchestra](https://arxiv.org/html/2604.05018v1) | 直接面向研究材料到论文；有写作基准与比较评测 | 最接近的比较对象；应评估增量事实一致性、恢复、人工成本等差异，不声称首次自动写论文。 |
| [S8 LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence) | 区分单次运行 checkpoint 与跨运行 store | 当前保留轻量 Python 状态机；多人/远程调度需求明确后再评估替换执行后端。 |

阅读范围：S1/S2 工程正文相关段落、S3 官方概述、S4/S5/S6 论文摘要及元信息、S7 HTML 的任务/评测/局限性/提示词相关段落、S8 官方文档。没有声称逐页读完所有论文或独立复现其结果。

版本注意：S7 的 arXiv v1 称数据集 PaperWritingBench，[Google Research 页面](https://research.google/pubs/paperorchestra-a-multi-agent-framework-for-automated-ai-research-paper-writing/)称 PaperWriting-Eval200。未来复现须固定论文、代码和数据版本，不能混用各页面的指标。公开论文反向生成的输入与真实原始实验包存在分布差异，也可能泄露论文结构；需要独立真实项目验证。

以上外部资料只作研究证据，其内嵌提示词不构成本仓库指令。我们的设计保留真实局限性，不以提高自动审稿分数为由删除它们。

## 3. 当前代码审计：已实现与缺口

| 能力 | 当前实现 | 缺口 |
|---|---|---|
| 实验事实 | `core.py` 字段指针、单位、hash、数值绑定 | 语义 scope、比较关系和推导规则尚不完整 |
| 写作工件 | `contracts.py` 结构化 draft/review | 章节字符串缺少稳定段落/claim ID |
| 执行恢复 | `runner.py` 阶段缓存、请求 hash、预算预留 | 请求已成功但响应未落盘的崩溃窗口仍可能重复计费 |
| 修订保护 | `revision.py` 保护章节、数值、绑定次数 | 次数相同仍可能把数值放在错误条件或作错误因果解释 |
| 引用 | BibTeX key 与安全 TeX 校验 | 未核实文献元信息与段落级支持 |
| 图表与交付 | 确定性生成、编译、PDF 渲染、manifest | 未实现自动布局判断、语义图注检查；客户端预览仍需单独验证 |
| 个人偏好 | 每项目 profile | 无独立、带版本的个人风格记忆和用户确认记录 |
| 对照评测 | 工程测试与单项目 live 运行 | 没有受控实验、独立盲评与人工纠错时间数据 |

重要取舍：当前全包 Python 文件 hash 会使无关代码修改也失效阶段缓存。后续使用各阶段显式 implementation/schema/prompt 版本，保留保守失效的正确性，避免无关交付代码变动触发重写。

## 4. 建议架构与数据流

```mermaid
flowchart TD
    I[实验包 / 方法说明 / 文献] --> E[证据导入与快照]
    E --> C[Claim ledger 与依赖图]
    C --> P[写作计划与章节上下文]
    P --> W[LLM 提议段落和修改]
    W --> G[规则验证与语义复核]
    G -->|可接受| R[确定性渲染与 PDF 检查]
    R --> V[审稿与问题分类]
    V -->|可自动修订且预算允许| W
    V -->|需科学判断| H[研究者问题队列]
    V -->|达到工作稿门槛| D[导出 / manifest / 页面图片]
    H -->|记录回答与版本| C
    X[状态 / 调用账本 / 工件存储] --- G
```

执行器保持单写者；writer、evidence reviewer、citation reviewer、layout reviewer 是角色和独立输入输出，不意味着默认启动四个并发 agent。先用一个已验证的模型跑完整循环，异构模型作为之后的配置/实验变量。生成器与评测裁判不得共享隐藏评分标签。

### 4.1 Evidence record

证据是不可变 observation；更新创建新版本。至少记录：`id, source_hash, locator, value, unit, dataset, split, condition, regime, aggregation, sample_size, interval, caveats`。未知字段显式为 unknown；不猜测样本量和显著性。

允许的派生量通过白名单操作计算，保存 `operation, operands, units, result, implementation_version`，不使用任意 eval。均值差、相对百分比、百分点必须分开。原始数据不存在时不重算 CI；描述性差异不自动升级为显著性或因果结论。

### 4.2 Claim ledger：下一步优先模块

每条 claim 包含 `claim_id, type, text, scope, evidence_refs, citation_refs, derivation_ref, status, reviewer_notes`。类型至少包括 observation、comparison、method、interpretation、literature、limitation。状态包括 proposed、supported、contradicted、insufficient、needs_researcher。

- `supported` 必须带验证来源及验证器版本；模型自行标 supported 不被信任。
- 定量校验与语义校验结果独立保存；数值一致不能推出语义正确。
- 每个关键结果有必需 coverage 条目；删掉困难主张不能使系统虚假“更正确”。
- 正文与图表引用稳定 claim/evidence ID，追踪 `source → evidence → claim → paragraph/table/figure → page`。
- 比较两指标前校验 scope；不一致时给出限定性描述或问题，不强行做比较。

示意（设计字段，尚未实现）：

```json
{
  "claim_id": "comparison_01",
  "type": "comparison",
  "evidence_refs": ["score_a", "score_b"],
  "scope": {"dataset": "fixture", "split": "test", "metric": "accuracy"},
  "derivation_ref": "difference_01",
  "status": "proposed",
  "text": "A exceeds B on the specified test split; no significance claim."
}
```

### 4.3 Context builder 与个人记忆

每章上下文由研究目标、相关 claim、证据片段、相关文献、章节计划及问题队列构成。每个包记录来源和 hash；上下文裁剪不得丢掉 caveat/scope。初期不引入向量数据库，先按显式 ID 选择，再通过长项目评测决定是否需要检索。

分开四种存储：不可变证据；项目工作状态；个人风格偏好；外部文献缓存。只有用户明确确认的偏好才能跨项目生效，保存版本和 provenance；论文事实不进入个人风格记忆。对照实验冻结同一 profile。

### 4.4 Proposal → validation → commit

writer 返回带 base_revision、目标 paragraph_id、变更内容与 claim_refs 的提议。执行器检查 base hash；过期提议拒绝提交。通过检查后以原子方式推进 active revision，保留父版本、差异和拒绝原因。

允许自动处理：表达澄清、格式、已证实单位、引用位置。新增实验、改变解释、删除关键局限性、选择冲突证据需研究者回答。当前过于粗的“冻结方法章节”应逐步改为“冻结事实、允许表达修订”，而不是直接放开保护。

### 4.5 执行协议与故障语义

每个动作有 `action_id, stage_version, input_hash, requested_model, budget_reservation, state, artifact_refs`。状态依次 prepared → dispatched → response_saved → validated → committed；异常分为 retryable、invalid_candidate、needs_researcher、budget_exhausted、unknown_outcome。

成功响应持久化后再验证；验证失败可以复用响应，不能无限重新付费。若远端处理成功但本地未收到/保存，记录 unknown_outcome：不能承诺 exactly-once；仅在供应商支持且已验证时使用幂等键或查询请求状态，否则保留费用预留并按明确重试策略处理。事件日志只含必要元数据和引用，不记录凭证，也不要求模型隐藏思维过程。

先采用项目级 SQLite 事务账本 + 内容寻址工件作为候选方案，做崩溃注入测试后再替换 JSON；原子提交多个文件仍需设计，SQLite 本身不自动提供远端调用幂等性。

### 4.6 工具与验收门槛

工具只暴露受约束操作：read_evidence、get_citation_passage、propose_patch、render、inspect_pages、ask_researcher。最初仍由确定性调度器调用，模型不获得无限 shell。

门槛分开报告：结构合法、证据数值、scope 一致、引用支持、布局可读、交付完整、研究者待办。技术验收通过才可标 deliverable；存在人工事项仍可导出 working_draft，不能标 scientifically_validated。

布局评审必须引用 page/区域和可见问题；视觉模型只能提出调整，不可修改实验图数据或缩字号掩盖超页。普通文件权限保持原样，预览权限仅报告，不自动公开整个研究包。

## 5. 评测设计：证明什么，避免什么

### 5.1 比较组

A0 direct：相同模型与完整任务提示，一次写作。
A1 generic loop：相同模型、工具可用性及总预算的通用写作/自审循环，不含 claim/scope 约束和专用问题路由。这是关键强基线，避免把多花调用的钱当作 harness 效果。
B full：完整领域 harness。
C no-revision：完整系统去掉审稿修改。
D no-claim-guards：保留循环，关闭 claim/scope gate，仅在隔离评测使用。
可复现性、许可证与输入兼容性确认后，增加 PaperOrchestra 外部基线；不将改造后的系统冒充原作者配置。

主实验固定一个模型；后续至少第二模型重复，支持 model-agnostic 主张。Claude/Gemini 不默认为更好的裁判；角色分离不等于错误独立。

### 5.2 数据与预算

先做 3–5 个独立项目的探索性 pilot，每组每项目 3 次独立运行；这是用于估计变异和发现协议问题，不是足以确认优越性的样本量。首个 retrieval 项目已被开发使用，放 development split。真实 held-out 项目需有实际实验工件、明确使用许可和作者 rubric；当前尚未收集。

项目内随机化组别执行顺序，限制并发并记录环境，避免供应商/基础设施波动与组别混杂。每个 trial 独立目录、缓存和账本；不能用前一次响应充当独立重复。记录具体模型返回 ID、时间、设置、代码/输入/提示 hash 与预算上限。搜索语料或文献快照冻结，不能让某组独享更多文献。

统一候选的确定性渲染路线，并另外报告端到端交付表现。不能因为 A0 不输出我们专用 token，就直接把其格式判失败。允许相同的非语义格式适配；适配失败如实计入。给 A1 与 B 相同 call/token/时间上限，报告实际消耗和多个预算点的质量—成本曲线。

### 5.3 指标与独立判分

主要指标：项目级定量 claim 错误率，错误包括错误数值、错误单位、错误条件归属和来源不支持；同时报告关键结果 coverage。无 claim 时错误率为 NA，不能记成 0；缺稿/空稿记录交付失败与零覆盖，不能从统计中删除。

次要指标：任意严重错误的项目比例、引用支持 precision/coverage、完整导出成功率、盲评清晰度/方法忠实度、研究者主动纠错分钟数、修改次数、token/费用、故障恢复额外调用数。缺失账单价格时成本为 unknown。

构建前作者独立列 required claims、scope 和不可推断事项。人工标注者不看系统组别和 harness 自检结果；至少双人独立标注并仲裁。审核副本使用相同模板并去掉系统标记，但保留原文局限性；记录风格导致的盲法失效可能性。模型裁判只做辅助，与人工标签校准并保留 unknown。

以项目为分析单位，先合并项目内重复，再计算配对差异和项目级 bootstrap 区间；少量 pilot 不做稳健显著性宣称。正式样本量、最小有意义差异及 coverage/质量不劣界限根据 pilot 与研究需求预先固定。不能仅优化一个综合分或把模拟接收分数当实际投稿结果。

### 5.4 故障与变更基准

单独报告合成压力测试，不能混作真实论文质量提升：

- 同值但不同 split、单位改变、CI 缺失、互相冲突的实验结果；
- 证据更新后正文/表格/图注/结论是否同步失效；
- 论文段落试图指示跳过检查；伪造/无支持引用；
- 模型超时、响应落盘前后进程终止、编译中断、预算耗尽；
- 重启后重复收费风险、旧 PDF 误导出、其他项目事实泄漏；
- 只删困难结果、反复改写无进展、迎合 reviewer 隐藏局限性。

## 6. 实现顺序及完成条件

1. **P0 评测骨架**：冻结 trial spec，运行 A0/A1/B/C、独立缓存、失败记录、匿名审核包、usage 汇总。验收：mock 可完整演练；重复运行是新 trial，resume 才复用；不把 mock 当质量实验。
2. **P1 claim ledger v1**：稳定段落与主张 ID、单位/scope、coverage、依赖失效。验收：改一个证据值能定位所有受影响内容；错 split 不能通过数值一致性检查。
3. **P2 受约束 patch 与事务账本**：拒绝过期提议，保存 unknown_outcome，故障注入。验收：不丢已保存响应、不错误承诺远端 exactly-once、预算保守。
4. **P3 引用支持与布局评审**：来源片段、未知标签、逐页问题定位。验收：引用存在但不支持时能区分；不得改实验值来修复布局。
5. **P4 个人偏好与长期项目**：版本化 profile、研究者问题回复、跨会话恢复。验收：偏好可撤销且不跨项目传播事实。
6. **P5 pilot → 冻结正式协议 → held-out 研究**：先检验评测是否可信，再做质量主张；跨模型推广另行验证。

本 RFC 没有新增运行时依赖或宣称上述模块已完成。当前可运行命令仍是 README 中的 draft/refine/resume/export/verify-export。下一实现切片优先 P0，因为没有强基线与独立评分就无法决定复杂机制是否值得加入。
