# 1214 后续任务清单

来源：2026-12-17 对旧待补清单的查验。已通过项不再列为任务：C-01（536/500）、C-02（A1'–A11'，A2' provisional）、C-03、I-02、Hook 5 检索、GitHub 单次自动收录。

状态：⬜ todo｜🟨 doing｜✅ done

## P0 · 核心接线缺口

### ⬜ K-01 Hook 6 契约验证
- 现状：`code_records.contract` 字段和种子数据已有，没有验证器。
- 交付：读取 contract 的 entry/guarantee/requires，生成可执行检查；调用沙箱运行并记录 outcome；写契约复查结果。
- 验收：seed 的 3 个代码组至少各有 1 条契约检查结果；无 contract 的记录明确 skipped；失败写回 evidence；单测覆盖。

### ⬜ K-02 LLM 自动逆推 L1 → L2/L3
- 现状：`innovation.py` 已有 L1/L2/L3 层定义和 `layer_of`，但没有把代码组自动拆成 L2 机制/模式、L3 不变量/验证模板的 LLM 管线。
- 交付：从 code group 的 L1 代码生成 L2/L3 结构化思路，按 `reverse_derived` 关联 code_id；沿用 novelty/usefulness 多轮验证和 dedupe。
- 验收：至少 3 个代码组自动产出并入库；每条关联 parent code_id；重复运行幂等；单测 + 实验报告。

### ⬜ K-06 用户主要意图 + 次生要求判断器
- 现状：主线锚点和主线判定仍主要靠用户消息文本；同一句里既有主要意图又有次生要求时，无法显式区分（例如“先看优化数据，再把名字改掉”）。
- 交付：`intent_judge`，输入当前用户消息和最近上下文，输出结构化 JSON：`primary_intent`、`secondary_requirements[]`、`constraints[]`、`superseded[]`、`confidence`。
- 接入：用于主线锚点与主线幻觉判定；判断时以 primary_intent 为主，secondary 只能作为附带要求；纯“继续”消息才回退上一条锚点，含糊时保留现有回退。
- 验收：建“主任务 + 次生约束 + 多诉求/主次调换”标注集，测主意图准确率、次生要求 precision/recall；接入后主线检测 false positive 下降；单测 + 实验报告。

## P1 · 采集与检索扩展

### ⬜ K-03 开源采集器扩展
- 现状：`enhancer_library_retrieve` 已有 GitHub 仓库搜索 + 单文件收录；只有单次、单来源、默认 unverified。
- 交付：GitLab 搜索/抓取；批量 query/repo 队列；GitHub/GitLab license 过滤、重复检测、skip 原因；自动 trust 分级或明确 needs_review 规则。
- 验收：一次调用可处理多个来源；license 缺失跳过；收集后跑 review-code；通知结果汇总；测试覆盖。

### ⬜ K-04 检索升级 FTS5 / embedding 评测
- 现状：SQL LIKE + JS 关键词打分；FTS5、embedding 未启用（A10' 已关闭 embedding）。
- 交付：SQLite FTS5 索引与查询 + LIKE 回退；建一个标注查询集做 recall/延迟 A/B；embedding 只有在评测通过且 A10' 约束满足时才考虑。
- 验收：FTS5 对比 LIKE 的 recall 不下降；可开关；单测；记录评测报告。

## P2 · 暂缓验证

### ⬜ K-05 A2' 并行工具调用控制实验
- 现状：A2' 由账本统计 pass 但 provisional，未验证 provider 能否关闭并行调用、是否会静默忽略。
- 交付：并行开/关对照实验；统计单响应 tool-call block 数；确认 provider 能力。
- 验收：给出可控制/不可控制的明确结论，并更新 checks 的 provisional 状态。

## 不属于当前待办

- C-01、C-02（A1'–A11'）、C-03、I-02 已 pass。
- Hook 5 已接；GitHub 单次自动收录已实现。
- mainline 检测接入后仍有假阳性修复记录，待下一轮实跑确认新锚点/证据逻辑。
