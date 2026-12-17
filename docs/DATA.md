# 1214 数据与隐私

## 数据文件

| 文件/目录 | 内容 | 隐私级别 |
| --- | --- | --- |
| `data/library.db` | SQLite：代码组、代码文件、outcomes、思路、idea_codes 链接 | 中（含第三方源码，按各自 license） |
| `data/cost_ledger.jsonl` | 每次带 sessionId 的主链调用的 token、cache、桶、模型、用时 | 中（含 session_id） |
| `data/host_events.jsonl` | pre_step、verify、mainline_check、code_review 等事件 | 中（`text_preview` 最多 120 字） |
| `data/session_samples.jsonl` | `pierce` 采样的用户请求文本 | 高 |
| `data/experiments/` | 实验原始结果与候选文本 | 中到高 |
| `data/code_review.json` | 代码复查摘要与问题 | 低（含代码 ID） |
| `data/harvest/` | 候选池、拒绝原因、周报 | 低 |
| `data/calibration*.json(l)` | 置信度校准样例与结果 | 中 |

`data/` 不在 Git 仓库中（`.gitignore` 已排除）。

## 默认落盘开关

- 新 data 目录：`config.features.ledger`、`events`、`pierce` 默认关闭。
- 兼容策略：如果 `cost_ledger.jsonl` 或 `host_events.jsonl` 已经存在，启动时沿用开启状态；显式 config 可以覆盖。
- `pierce` 默认关闭，需要显式 `features.pierce=true`。
- `mainline_check` 默认启用（只观察，不重答）；`mainlineSteerEnabled` 默认 false。

## 清理

```bash
python -m plugin1214 purge --yes
```

清理 `cost_ledger.jsonl`、`host_events.jsonl`、`session_samples.jsonl`、`session_pierce.json`、`bucket_audit.json`、`bucket_samples.csv`、`code_review.json` 和 `experiments/`。`library.db` 不会被清空。

## 导出

`export` 会对常见凭据形态（`sk-`、`ghp_`、`github_pat_`、`AKIA`、私钥、常见 `api_key=`）做正则脱敏，并提示人工复核。脱敏不是万无一失的，导出件仍需人工审看。

## 外部代码

代码组记录 `source_url/source_repo/license/trust_level`；新导入默认 `unverified`。`ingest url` 必须显式提供 license。外部代码不会自动执行，导入后由 `review-code` 做静态复查。
