# Personal Paper Agent

把已经完成的实验整理为可追踪、可编辑、可重建的论文工作稿。临时 CLI 名为 `paperagent`，不是对任意仓库零配置写论文的承诺。

当前 MVP 提供显式 JSON/CSV 证据映射、结构化草稿、数据生成的图表与表格、NeurIPS 2026 PDF、claim–evidence 清单、断点恢复、预算与导出。OpenAI、Anthropic/Claude、Google/Gemini 适配器与独立 reviewer 已实现；真实 API 需要用户自己的凭证和明确模型 ID。仓库首个样例默认使用 researcher 模式，第二个合成项目使用 mock；另已完成 gpt-6-luna 的单项目 live 写作/审稿运行，记录见 docs/VALIDATION.md，尚不代表受控质量提升。

## 实现状态与技术报告

当前开发版本 **0.5.0**。见[详细实现报告](docs/IMPLEMENTATION_REPORT.md)、
[技术报告 LaTeX 源码](docs/report.tex)、[验证记录](docs/VALIDATION.md)和
[贡献指南](CONTRIBUTING.md)。当前是公开开发仓库，许可证选择与正式包发布仍待完成。

## 从终端跑通第一份 PDF

安装后无需 API key 即可体验完整流程：

```sh
paperagent init ./my-demo --demo
paperagent doctor ./my-demo
paperagent run ./my-demo
paperagent status ./my-demo
paperagent export --project ./my-demo --output ./my-paper
```

演示使用明确标注的合成数据和 mock 模型。自己的项目用 `init --interactive`、
`scan` / `import-evidence`（或 `add-evidence`）和
`configure --provider anthropic --model MODEL_ID` 配置。
[完整上手指南（English）](docs/QUICKSTART.md)说明安装、Claude/GPT API、恢复和当前边界。
尚未发布 PyPI 包。原生 CLI 后端可通过各自程序复用登录，详见 [CLI 接入](docs/NATIVE_CLI.md)；它们不会把登录令牌转成 API key。

## 安装

Python 3.11+；Linux/macOS 的 TeX Live 需要 `latexmk`、pdfLaTeX、BibTeX、NeurIPS 模板依赖。Ubuntu/Debian：

```sh
sudo apt-get update
sudo apt-get install -y latexmk texlive-latex-extra texlive-fonts-recommended
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
paperagent --help
```

仓库包含 `.devcontainer`，供 Codespaces/其他支持 Dev Containers 的云端开发环境重建。它不会自动修改当前 Codex Cloud 的设置。

## 先运行首个真实数据样例

```sh
paperagent inspect examples/retrieval
paperagent draft examples/retrieval
paperagent build examples/retrieval
paperagent check examples/retrieval
RUN_ID=$(cat examples/retrieval/.paperagent/latest)
paperagent export "$RUN_ID" --project examples/retrieval --output deliverables/retrieval
```

输出 `deliverables/retrieval/paper.pdf`、可编辑 TeX/BibTeX、矢量图、证据与 claim 清单、运行日志摘要、输入快照、精确版本引擎和独立重建脚本。导出目标必须不存在。原始 handoff PDF 未被复制为新产物。这个样例重新组织了完整工作稿，不逐字复刻原来的 17 页布局，也未填写官方 checklist。

`draft` 产生整体章节/figure plan，再形成结构化全文。`researcher` provider 使用配置中的可审计草稿；`mock` 仅生成明确标注的测试文本；真实 provider 才会调用外部模型。

## 接入自己的项目

```sh
paperagent init ./my-project --template neurips2026
# 编辑 my-project/paperagent.json：研究目标、方法、作者、证据字段映射。
paperagent inspect ./my-project
paperagent draft ./my-project
paperagent build ./my-project
```

`init` 不覆盖文件、不自动选择结果、不运行项目脚本。数值输入支持 JSON 和 CSV；Markdown、已有 TeX 和 BibTeX 可列为上下文，TeX 只作为文本读取。不会执行导入脚本或直接编译任意导入 TeX。输入路径须在项目内，拒绝绝对路径、越界软链接和隐藏文件。

一个 CSV 示例位于 `examples/thermal`。指标映射：

```json
{
  "id": "active_temp",
  "source": "thermal.csv",
  "pointer": "/1/kelvin",
  "dataset": "synthetic thermal",
  "metric": "temperature",
  "condition": "active",
  "group": "Cooling strategies",
  "label": "Active",
  "unit": "K",
  "scale": 1,
  "decimals": 2,
  "caveat": "Synthetic data only."
}
```

JSON 用 RFC 6901 风格指针；CSV 按数据行从零开始索引。`ci` 是两个来源指针，指向已有区间下界/上界。未知样本量、split、聚合口径和区间保留 `unknown`。同 dataset/metric/split/condition/regime 的不同值会报告冲突，需明确区分实验设置。

正文中 `{{active_temp}}` 在构建时绑定证据数值，`{{gain:lo}}` / `{{gain:hi}}` 绑定已提供的区间上下界；`[@citation_key]` 或 `[@first; @second]` 只能引用现有 BibTeX key。默认普通数字会进入人工复核列表。设置 `project.strict_numeric_bindings: true` 会拒绝占位符之外的数字表达（保留 F1、BM25 等字母开头的标识符），避免复制出来的结果随数据更新而过期。初稿校验失败时最多进行一次受预算约束的修复；仍不通过就停止。这不是完整的自然语言数值/科学论断校验器。BibTeX 仅允许少量格式命令；不验证外部文献元信息的真实性。

`project.forbidden_claim_phrases` 可声明项目特有的禁用表述。例如本样例禁止把自动评判称为 “human-judged”。这是明确、保守的词语约束，不是通用语义判断；其他项目不会继承它。

三类配置相互分离：`project` 管研究输入与结论约束；`profile` 管语言、语气、图色；`template` 管会议、匿名模式和总页数提醒。语言偏好会传给模型，当前 pdfLaTeX 路线仅验证了英文/Latin 文本，中文正文需另行实现字体与 XeLaTeX 支持。

## 恢复、预算与变化传播

```sh
paperagent resume RUN_ID --project ./my-project
```

OpenAI 调用使用严格的阶段 JSON schema。成功返回的模型响应在后续校验前写入 `responses/`；相同请求可复用，校验失败也保留输出。

每项目独立 `.paperagent/runs/RUN_ID`，记录输入 SHA256、产物 SHA256、阶段耗时、状态、模型请求版本和 token 使用。输入未变且产物完整的阶段不重做；输入变化会阻止旧 PDF 导出，`impact.json` 标记受影响 claim。CLI 重新 `draft` 时为变化后的输入创建新 run，保留旧 run；随后 `build` 更新正文、图表和表格。缺失证据直接阻塞。当前依赖失效按文件/阶段处理，未实现逐字段的最小增量重建。

`max_calls` 计入失败调用；`max_tokens` 用 UTF-8 字节和输出上限进行保守预留，避免低估请求；`max_retries` 最多三次。显式美元预算需要配置 `model.usd_per_million_tokens` 的 `input` 和 `output` 价格，未知价格不能当零。报价为用户提供的估算，不是供应商账单，未包含特殊工具/隐藏推理等额外费用。请求不使用工具。编译禁用 shell escape，有超时和有限尝试；失败保留日志和最后 PDF，且阻止旧 PDF 导出。不自动改科研结论或会议字号修复布局。

Ctrl-C 保存已完成阶段。恢复时不会重复已完成的 outline 调用。增加预算不使已有内容失效。CLI stdout 为 JSON，进度/错误走 stderr；检查失败返回非零，取消返回 130。

## 接入 Claude / Gemini / OpenAI

在配置中选择明确的 provider 与 model，凭证只从环境读取：

```json
"model": {
  "provider": "anthropic",
  "model": "YOUR_ENABLED_CLAUDE_MODEL_ID",
  "timeout_seconds": 60,
  "max_output_tokens": 6000
},
"collaboration": {
  "reviewer": {
    "provider": "gemini",
    "model": "YOUR_ENABLED_GEMINI_MODEL_ID",
    "timeout_seconds": 60,
    "max_output_tokens": 3000
  }
}
```

设置 `ANTHROPIC_API_KEY`、`GEMINI_API_KEY` 或 `OPENAI_API_KEY`，再运行：

```sh
paperagent collaborate ./my-project
# 或只执行独立复核
paperagent review ./my-project
```

writer 完成 outline/draft，确定性引擎 build/check，reviewer 输出结构化建议与 evidence IDs。reviewer 不直接改写结果或自动合并代码。mock reviewer 可离线演练。调用 live provider 会把明确配置的输入发给所选供应商，并可能收费。

GitHub CI、手动模型协作 workflow、Cloud/Codespaces 环境说明见 [docs/COLLABORATION.md](docs/COLLABORATION.md)。这些文件提供可运行的仓库控制入口，不等于已连接用户现有的 Claude/Gemini 桌面会话。

## 自动审查与有限修改

```sh
paperagent refine examples/refinement
RUN_ID=$(cat examples/refinement/.paperagent/latest)
paperagent resume "$RUN_ID" --project examples/refinement
paperagent export "$RUN_ID" --project examples/refinement --output deliverables/refinement
```

`refine` 从没有草稿的项目开始依次执行 outline → draft → build/check → review → revise → build/check → review，直到审查没有 error/warning、达到修改上限或预算耗尽。默认最多两轮修改，配置 `budget.max_revisions`（0–5）调整；已有 researcher 草稿需要另配 `collaboration.writer` 才会自动修改。`collaborate` 保留原来的仅写作与审查行为。

示例 `examples/refinement` 使用 mock 做可重复的闭环演练：测试 reviewer 请求修改开发标签，writer 修改标签，然后编译并再次审查。它证明状态机和产物传播，不证明写作质量。真实 writer/reviewer 仍须配置明确模型 ID 与 API 凭证。两轮修改最多需要七次模型调用（不含重试），相应设置 `budget.max_calls` 和 token 预算。

原稿不覆盖；每轮 `revisions/001/` 保存模型候选、已接受草稿、claim 清单、`changes.diff` 和复核结果。默认保护方法、实验设计、局限性章节；拒绝改变章节顺序、每章证据绑定/引用次数、数字和未解决的问题。其他文字仍可能改变含义，因此修订差异会进入人工复核，不能当作语义正确性证明。

超时、失败和费用预留会保存在运行记录中。恢复不重复已经完成的 revision/review。没有实际修改、超过轮数或违反保护规则时停止；候选响应保留供诊断。未完成闭环时禁止导出为当前结果，最后 PDF 保留供检查。只有 manual 事项时返回 `needs_researcher`，允许导出明确标注的工作稿。

导出包包含最终采用的草稿及完整修改历史，`inputs/paperagent.json` 固定为 researcher 模式，可无凭证重建同一最终版本。

## 测试与当前边界

```sh
pytest -q
python -m build
```

测试覆盖数据变化/删除、证据与引用约束、超时恢复、预算、编译失败、导出重编译、第二项目隔离、注入文本转义和三个 provider 的拦截 HTTP 协议测试。当前实测结果见 [docs/VALIDATION.md](docs/VALIDATION.md)。

尚未完成：多项目受控 live 对比评测、第二个真实独立用户项目、通用语义 claim 验证、文献联网核验、自动视觉修复、任意仓库自动导入、官方 checklist 自动填答、细粒度增量重建和像素猫。PDF 技术生成成功不等于科学正确或可投稿。

研究数据与样式来源见 [docs/PROVENANCE.md](docs/PROVENANCE.md)。项目许可证尚待作者决定；没有擅自声明开源许可。

## Harness 与交付验收

系统定位为 LLM + `personal-paper-agent-harness`；架构、基线/消融比较和质量评测协议见 [docs/HARNESS.md](docs/HARNESS.md)。现有单项目 live 运行不能证明优于直接 LLM。

```sh
paperagent verify-export deliverables/retrieval
```

该命令无模型调用，校验导出清单及每页 PDF 渲染；失败返回非零。导出附带 `preview.html` 和 `pages/*.png`，供 PDF 预览器不可用时查看。权限问题会报告，不自动扩大研究文件的访问范围。

## 对照评测骨架

```sh
paperagent eval-init evaluations/mock.json --output deliverables/eval-mock
paperagent eval-run deliverables/eval-mock
```

执行四组、各两次独立 mock trial，并生成匿名编号的 PDF 与空白评审表。
再次 `eval-run` 恢复已有试验，不重复完成的调用。结果是技术运行情况，
不是论文质量排名。基线差异、预算、失败记录、真实模型入口及未实现部分见
[docs/EVALUATION.md](docs/EVALUATION.md)。

## 三个平等角色的协作流程（0.4）

`paperagent team PROJECT --rounds 1` 启动 figures、writer、checker 三个角色。
没有主模型：程序只管理预算、冻结证据、交接与产物哈希；每个角色都能阻止接受。
每轮规划图表、写作、三份独立审核，共五次 harness 调用；真实后端需要 `--live`。

Writer 加载用户提供的 TrustMem 结构笔记提炼的
[写作 skill](src/paperagent/skills/trustmem-writing/SKILL.md)：
problem → gap → insight → design → evidence，并明确限制其证据范围。
三个角色有版本化的有限参考库，不声称已经记住所有论文或达到顶会质量。

```sh
paperagent init ./team-demo --demo
paperagent team ./team-demo --rounds 1
# 恢复时使用相同轮数；真实后端还需 --live
paperagent team ./team-demo --rounds 1 --run-id RUN_ID
```

当前验证是 mock 协作、真实绘图/编译及失败恢复；尚未完成新流程的 live 模型质量评估。
模型审核接收文本、图表规格与技术检查，不接收页面图像，不能替代视觉审核。
Team 产物位于运行目录的 `team/round-NNN/`，普通 `export` 尚未集成此流程。
完整协议、角色配置和限制见 [PEER_WORKFLOW.md](docs/PEER_WORKFLOW.md)。

## 论文专用约束与完整角色 skills（0.5）

三个角色分别加载完整的 [Figures skill](src/paperagent/skills/scientific-figures/SKILL.md)、
[Writer skill](src/paperagent/skills/trustmem-writing/SKILL.md)、
[Checker skill](src/paperagent/skills/paper-checker/SKILL.md)，并冻结其版本。
`paper-contract.json` 把显式数值主张与来源字段、单位、区间及图表关联；
模型一致同意也不能绕过覆盖与完整性检查。

```sh
paperagent team-audit ./team-demo
```

审计不调用模型、不改写状态；输入变更会标记旧审核过期。
它检查显式关联与文件状态，不证明全部语义主张正确。
[与通用 multi-agent 的具体区别及检验方案](docs/HARNESS_DIFFERENCE.md)。
