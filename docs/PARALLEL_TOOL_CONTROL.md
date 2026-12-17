# A2' 并行工具调用控制：调研记录

目标：验证 provider 能否关闭并行工具调用，以把 A2' 的 provisional 结论推进为确定结论。

## 已查到

- 运行中的 DSH `app.asar` 内有 `parallelToolCalls` → `parallel_tool_calls` 的选项映射。
- 同一 bundle 的 OpenAI 请求体路径可见 `parallel_tool_calls: true` 硬编码。
- 用 `cordis_inspect` 查运行中的 host `llm` 服务：公开的 `GenerateOptions`（llm.stream 的入参）只有 provider/model/messages/system/tools/toolHistory/temperature/maxTokens/stop/signal/sessionId/purpose；**没有 `parallelToolCalls` 字段**。内部 bundle 映射不等于对外可用的选项。
- 当前 ledger 有 1366 条记录：tool_calls>0 的 1169 条里，parallel_tool_calls>0 的 136 条；其余 1033 条并行=0，但不能区分「provider 不支持并行」还是「本轮只有一个工具」。

## 尚未做

- 带多个工具定义、分别传 `parallelToolCalls:false` 与 true 的在线对照实验。
- 记录请求配置、返回的 tool_calls 数、结果和证据；按 3 轮以上决定是否把 A2' 从 provisional 改掉。

## 2026-12-17 对照结果

- 新增 `enhancer_experiment` suite `parallel_tool_probe`，实际路由 deepseek-account/deepseek-flash。
- 3 轮 × 3 臂（default / parallelToolCalls=false / parallel_tool_calls=false），共 9 次：**每次都是 2 个 tool call**，finish=tool-calls，无错误。
- 结论：公开 `GenerateOptions` 没有并行开关；把 camelCase 或 snake_case 的 false 作为额外字段传入也没有关闭并行。A2' 保持 provisional，不把“已关闭”写入结论。
- 原始报告：`data/experiments/exp-parallel_tool_probe-1797518979775.json`；摘要：`data/parallel_tool_probe_summary.json`。

## 下一步实验设计

1. 构造允许并行且任务明确需要 2 个只读工具调用的问题；
2. 同一模型/路由下，arm A 不传选项、arm B 显式 `parallelToolCalls:false`（若 llm.stream 接受）；
3. 各跑 ≥3 轮，记录 `parallel_tool_calls` 与 `tool_calls`；
4. 若 arm B 仍出现多工具调用，说明无法关闭；若消失且任务仍完成，A2' 可更新。
