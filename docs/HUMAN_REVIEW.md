# 验证与收录说明（自动多轮，人工确认已取消）

原先要人工确认的创新候选项，现在改为多层自动验证通过后自行收录；人工确认不再作为入库前置。

## 1. 创新候选 → 思路库

自动链路：

1. **结构校验**（`plugin1214 audit-innovation` / `innovation_audit.py`，5 层）
   - 数量必须 5 条、每条 6–220 字、两两 Jaccard ≤ 0.85、每条覆盖 3 维中至少 2 维、整体三维全覆盖
2. **LLM 预评分**（`enhancer_experiment {suite:"judge"}`）
   - 每轮 idea 的 novelty / usefulness 1–5 分，写入 `data/experiments/innovation_llm_judge.json`
3. **多轮验证**（`enhancer_experiment {suite:"verify", rounds:3}`）
   - 3 轮独立评分；每轮要求 novelty ≥ 3 且 usefulness ≥ 4；多数票（≥ 2/3）通过
   - 写入 `data/experiments/innovation_multi_verify.json`
4. **自动收录**（`python -m plugin1214 ingest-innovation`）
   - 只收录 auto_pass 且 multi_passed 的候选进 SQLite `ideas`
   - 之前收录但本次未通过的 `idea-innov-*` 记录会被清理
   - tag 为 `innovation / offline-cache / auto_accepted / multi_verified`，`verified_by=auto_validation+llm_judge_multi`

本次结果：20 条 auto_pass 候选中 11 条多轮验证通过并入库（思路库当前 19 条 = 8 条种子 + 11 条自动收录）。

## 2. 分桶样本（可选抽查）

`python -m plugin1214 audit-buckets` 导出 `data/bucket_samples.csv`，仍可人工抽查分桶质量，但不再是入库/放行前置；分桶本身走规则 + LLM 兜底并记录 `bucket_source`。

## 3. 代码库定时复查

- 命令：`python -m plugin1214 review-code`（写 `data/code_review.json`）
- 检查：无文件 / 空文件 / Python 语法 / NotImplementedError / TODO·FIXME / 禁用 fish 路径 / 失败多于成功 / verified 但无结果证据 / 多代码共享同一文件哈希的病灶代码组
- 处理：打 `needs_review`；严重问题或重复病灶组打 `quarantine`（只打标签，不自动删代码）
- 定时：由插件内置定时器每周一 03:30（Asia/Shanghai）触发（事件 `code_review_run` / `code_review_scheduled`），不依赖外部 schedule；当前 3 条种子代码复查结果：0 问题、0 病灶组。
