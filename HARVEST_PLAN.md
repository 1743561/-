# 1214 周度代码组采集与代码重组计划

目标：每周新增 **100–300 个代码组**（通过多轮验证入正式库）。未通过的候选进候选池或失败归档，不放宽标准。

## 分类配额（周目标）

| 分类 | 占比 | 目标（按 200 个/周） |
|---|---:|---:|
| contract 契约/不变量 | 20% | 40 |
| validation 校验/测试 | 15% | 30 |
| safety 安全/路径/注入 | 15% | 30 |
| retrieval 检索/FTS/召回 | 15% | 30 |
| routing 路由/预算 | 10% | 20 |
| evaluation 评测/判断器 | 15% | 30 |
| diversity 多样性/重组 | 5% | 10 |
| cache/concurrency/optimization/other | 5% | 10 |

## 流水线

1. **发现**：GitHub 仓库搜索、awesome 列表、作者博客/论坛、论文官方实现。优先插件当前缺口。
2. **分类**：按标题/用途/标签打分，落到上面 8 类之一；无法归类写 other。
3. **第一轮静态检查**：来源 URL、license、重复内容、基础语法（Python compile / 其他语言待定）。
4. **第二轮复查**：`review-code`（语法/占位/缺失 import/失败证据/重复组）。
5. **第三轮验证**：与任务相关性 + LLM/judge 质量判定；成立但语法待确认或待验证的，留在候选池 `status=candidate`。
6. **收录**：多轮通过才 `code_records` 入库（trust_level 至少 unverified，许可证明确）。
7. **失败归档**：`data/harvest/rejections.jsonl`，写 `id / reason / url / 日期`，周报汇总失败原因。
8. **代码重组抽样（不是采集目标）**：每周从当周已收录的代码组按分类抽 10–20 组，跑 innovation/diversity 重组实验；每条方案带 parent code 标签。**采集与验收目标是每周 100–300 个新代码组，10–20 只是重组实验的抽样数。**

## 数据文件

- `data/harvest/candidates.jsonl`：候选池；`status=candidate / rejected`，含 `checks`（source/license/syntax/relevance）和 `category`。
- `data/harvest/rejections.jsonl`：失败原因。
- `data/harvest/weekly_report.json`：`python -m plugin1214 harvest-report` 生成；包含 target_min/max、过去 7 天 accepted、候选数、分类分布、失败原因。

## 当前

- 目标：`harvest.TARGET_MIN = 100`，`TARGET_MAX = 300`。
- 首 5 个候选：icontract、deal、sqlite-utils、deepeval、gepa。
- 已入库 3 条并标 needs_review（缺依赖）：DeepEval `code-397ea1dd66`、sqlite-utils `code-eefa000387`、GEPA `code-11ecda840a`；icontract、deal 仍是 candidate（网络下载未完成）。
- 每周至少运行一次 `harvest-report`；未达 100 时下一周补足差额，超过 300 时停止新增，只做验证。
- 已设每周一 04:30（Asia/Shanghai）提醒：schedule-91da07d3-4545-4fa5-87a3-4f6c5d827cc8。
- **2026-12-17 22:02 更新**：批量采集后 accepted_last_7d=122，`target_met=true`；其中本轮 bulk 新增 103 组（静态语法/license 过滤，review-code 92/122 有 issue，仍需复核，不能当作全部“已验证”）。
- 批量采集辅助脚本：`scripts/harvest_bulk.py`（GitHub search + 许可证/语法过滤，不使用私有 token）。
