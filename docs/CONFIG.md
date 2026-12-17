# 1214 配置项

配置由 DSH profile 的插件配置传入；下表为当前代码读取的键。

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `workspaceRoot` | `DSH_1214_WORKSPACE`，否则插件目录父目录 | 插件作用域；禁止盘根/家目录/过宽根 |
| `dataDir` | `<workspaceRoot>/dsh-plugin-1214-enhancer/data` | 数据目录，必须在工作区内 |
| `features.ledger` | 新目录 false；已有 ledger 文件时 true | 是否写 cost_ledger.jsonl |
| `features.events` | 新目录 false；已有 events 文件时 true | 是否写 host_events.jsonl |
| `features.pierce` | false | 是否允许实验套件 pierce 采样会话 |
| `ledgerPath` / `eventsPath` | dataDir 下默认文件 | 覆盖落盘路径 |
| `protectedPaths` | `~/.dsh-fish/home` 或环境变量 | 受保护路径列表，命中即拒绝 |
| `mainlineCheckEnabled` | true | turn-stopping 主线检查开关（默认只观察） |
| `mainlineSteerEnabled` | false | 主线检查非 pass 时是否 agent.steer 重答 |
| `verifyBuckets` | `["code", "repo"]` | 答案验证器适用的桶 |
| `verifyMaxAttempts` | 1 | 验证失败后 agent.steer 最多次数 |
| `contractVerifyEnabled` | true | turn-stopping 时跑 contract.tests（需提及契约/contract/code-）；失败 agent.steer 一次 |
| `branchInjectEnabled` | false | 旧版只读支路注入 |
| `classifyWithLlm` | true | 规则桶为 unknown 时是否调 LLM 兜底 |
| `cua.enabled` | false | 是否允许 CUA 工具 |
| `cuaToolNames` | 内置名单 | 被 guard 拒绝的 CUA 工具名 |
| `codeReviewEnabled` | true | 周度代码复查开关 |
| `codeReviewWeekday` / `Hour` / `Minute` | 1 / 3 / 30 | 周一 03:30（Asia/Shanghai） |
| `pythonPath` | 自动探测 DSH runtime Python | 子进程用 Python |
| `profile` | `full` | 账本 profile 字段 |
| `experimentProvider` / `experimentModel` | 当前 route | 实验工具默认路由 |

`workspaceRoot` 也可以设置环境变量 `DSH_1214_WORKSPACE`；受保护路径支持 `DSH_1214_PROTECTED_PATHS`（`os.pathsep` 分隔）；额外读取路径可用 `DSH_1214_ALLOW_READ_PATHS` 或 CLI `--allow-read`。

## 关闭账本后的 check

`features.ledger=false`（新 data 目录默认）时没有 `cost_ledger.jsonl`，`python -m plugin1214 check` 的 C-01 / C-02 基线类检查会显示 `pending`（0 条采集），不是启动故障；需要这些检查时请显式开启 `features.ledger=true` 并积累数据。`features.events=false` 会让依赖事件的检查同样停在 pending。
