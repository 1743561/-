# Hook 0–11 → DSH 扩展点映射（B-06 调研结果）

来源：`cordis_inspect` 的 Host Service / Event 目录（2026-12-16 运行时）。**标注「待确认」的条目只是候选，尚未用运行时会话验证。**

| 计划 Hook | 职责 | DSH 候选扩展点 | 说明 / 待确认 |
| --- | --- | --- | --- |
| 0 | ModelDetector 固定跟随 1214 | `agent/pre-step` 的 `modelSelection`；`llm/stream` 的 `options` | **已实机验证**：modelSelection = deepseek-account / deepseek-flash / effort=max；deepseek-flash 直接视为 1214，1017 分支已删除 |
| 1 | Cost Governor 水位 / 档位 | `agent/pre-step`（waterfall，可改写 messages）；`ctx.tokenMeter.measure(session)` | 需确认能否在 pre-step 读取当轮预算与历史用量 |
| 2 | 能力预检 + 分桶 + 思维链控制 | `agent/pre-step` 改写 messages；`ctx.tools.restrict()` / `ctx.tools.guard()` 隐藏 CUA 工具 | guard 同步，适合 CUA 拒绝；restrict 可按 agent 隐藏工具 |
| 3 | 上下文构建 + 前置支流 B | 稳定前缀：`ctx.systemPrompt.section()` / `context()`；动态块：`agent.inject()`（记录为 `agent/inbox/spliced`） | 不要用 `system-prompt/assemble` 删改其它插件的 prompt；动态块放注入而不是 system prompt |
| 4 | 思路延展 / 结构创新（多链） | 无内置多链；需要自建 LLM 调用（查 `llm` Service 契约） | 待确认 `llm` Service 是否直接可调用（目录被截断，需按 key 查） |
| 5 | 多链兜底 / 结构扩展 | 同 Hook 4；结果通过 `agent/pre-step` 进入 | 只允许 Tier 2 仓库级非长程 / 创新桶 |
| 6 | 验证（沙箱 / 契约 / 旁路支流 C） | `tools/pre-execute` / `tools/execute` / `tools/result`；或 `ctx.subprocess`；支流 C 可走 subagent 服务 | 沙箱执行要另接隔离环境，DSH 自带工具执行不完全等于隔离沙箱 |
| 7 | 调用 1214 | `llm/stream`（waterfall，包住每次流式模型调用） | **已实机验证**：可拿到 options 的 provider/model/sessionId 与流里的 usage；已写入账本 |
| 8 | 输出校验 / 升档重跑 | `llm/stream` 结果侧；`agent/request-error`（waterfall）；`agent/pre-step` | 重跑上限 1 次需自己维护状态 |
| 9 | 成本结算写账本 | `session/event`（assistant/message、tool/result、turn/end）或 `tokenMeter`；`session/flush` 做落盘检查 | 基础版已在 `llm/stream` 内结算 usage；更细的结算待接 `session/event` 投影 |
| 10 | 经验库写入 | `session/event` 后写 SQLite；`skill`/memory 相关服务未在目录中定位 | 写入带 model_version（固定 1214；旧版本记录不接入） |
| 11 | 周期任务（进化 / 权重更新） | `ctx.timer` / `ctx.effect` 定时器 | DSH 无内置 cron 服务；本清单里只做插件内定时器 |

## 约束提醒（来自 dsh-doc）

- 插件是 **profile 级 bundle**，安装后影响该 profile 的所有会话；要满足「只供本工作区」，必须在运行时按会话工作目录（`workingDirectory.get(session)`）做门禁，非本工作区直接跳过。
- 已安装（2026-12-16）：desktop profile，application=applied。改动本目录文件后可用 `plugin_manager set_plugin enabled:true` 重新组合。
- 不要向 session 追加未知事件类型；状态从现有事件或自建存储推导。
- `agent/pre-step` 等 waterfall 若不拥有决策必须 `return next()`；改写时 spread 原 decision。
- 不要通过 `system-prompt/assemble` 增删工具或文本。
- 每个会话的 cwd 可用 `session.header.cwd`（已实机验证）或 `ctx.workingDirectory.get(session)`。
