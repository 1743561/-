# 1214 架构与维护边界

这份文档是“工程可见”入口：先看模块边界，再看热点，避免继续往单个文件里堆逻辑。

## 分层

| 层 | 文件/目录 | 责任 |
| --- | --- | --- |
| DSH host glue | `index.js` | 注册 hooks/工具、维护会话状态映射、拼 prompt、调用 Python CLI |
| JS 纯数据/纯函数 | `src/experimentPrompts.js`、`src/libraryScoring.js` | 实验题面与库检索打分，无 I/O |
| Python 业务核心 | `src/plugin1214/store.py` | SQLite、FTS5、代码/思路/outcome 数据模型 |
| Python 验证器 | `code_review.py`、`contract_verify.py`、`decompose.py` | 静态复查、契约测试、第三方结构分析（不执行未知代码） |
| 采集/自动化 | `harvest.py`、`scripts/harvest_*.py`、`reverse_pipeline.py` | 候选池、周报、repo 队列、L2/L3 逆推 |
| 存储与报告 | `atomic_io.py`、`data/*.json` | 原子写入派生报告；主库是 `data/library.db` |
| 进入与文档 | `cli.py`、`NEXT_TASKS.md`、`WORKFLOW.md`、`TEST_REPORT.md` | 命令入口、唯一任务状态、验证记录 |

## 运行时主流程

1. `agent/pre-step`：确定 bucket，记录 `pre_step` 事件。
2. `agent/turn-stopping`：mainline 检查 → contract 检查（可选）→ answer 验证（`verifyAnswer`）。
3. 失败时按 `verifyMaxAttempts` 一次 `agent.steer`，下一次 stopping 不重复弹。
4. `agent/disposed`：清 `sessionState / verifyState / mainlineState / branchState`。
5. 周度：`codeReviewTimer` 跑 `review-code`，结果写 `data/code_review.json`。

数据流：host 调用 Python CLI 时统一传 `--db`、`DSH_1214_WORKSPACE`、`DSH_1214_PROTECTED_PATHS` 和 `PYTHONPATH`。

## 存储/写入规则

- 主库 schema 有 `schema_meta.schema_version`（当前 1）；`migrate` 命令检查。
- 大 JSON 报告统一用 `atomic_io.write_json`（临时文件同目录 + `os.replace`），避免中断留下半截报告。
  - 设计参考：思路库 `idea-innov-d46ce9fe41`（原子 rename 落盘）与代码库 `python-atomicwrites`。
- 搜索：FTS5 `code_fts` / `idea_fts` + LIKE 回退；标注查询集见 `scripts/fts_benchmark.py`。
- 项目边界：`enhancer_library_retrieve` / `store.list_codes/list_ideas` 默认按 `project_id` 过滤，跨项目需显式 `global=true`；`buildReadOnlyFacts` 只有全局计价/节假日/阈值事实，不含项目资产，因此不参与过滤。
- 第三方代码：`decompose.py` 只做 AST 静态结构分析；不执行、不 import；有风险线索打 `external_untrusted`。
- 契约：`contract.tests` 在 `-I` 子进程、timeout 内执行；每次验证写 outcomes 并去重。

## 本轮模块化改动（2026-12-17）

- 从 `index.js` 抽出 `QUALITY_TASKS / CONFIDENCE_TASKS / INNOVATION_*`，成为 `src/experimentPrompts.js`。
- 从 `buildLibraryTool` 抽出 `queryTerms / rowScore / parseArray`，成为 `src/libraryScoring.js`。
- 引入 `atomic_io.py` 并用在 `code_review / contract_verify / decompose / harvest / reverse_pipeline` 报告写出。
- 新增 `scripts/architecture_audit.py`：只读列出大文件、JS 大块、Python import 环、无 src importer 的模块。

## 当前热点（architecture_audit 输出）

- `index.js`: ~2974 行（仍是主热点）；其中 `buildExperimentTool` ~1238 行、`apply` ~627 行、`buildLibraryTool` ~332 行。
- `store.py`: 735 行；`cli.py`: 569 行；`seed.py`: 340 行。
- Python 模块 import 图：当前无环。
- `no_src_importer` 包含 `config.py / branch.py / timeshift.py / execution.py / versioning.py / ledger.py / innovation.py`：多为早期规格/测试用模块，后续要么接回主链要么明确标注。

## 下一次拆分顺序（防止大爆炸式重构）

1. 先把 `buildExperimentTool` 内的各 suite（quality/effort/confidence/verify/innovation/pierce）按 suite 拉成独立函数或模块，保留 `buildExperimentTool` 只做分发；每步跑 66+ tests。
2. 把 `store.py` 的 code/idea 查询按 repository 拆开（保留现有方法作薄 facade）。
3. 把 `config.py` 明确标为 legacy spec 或接入运行时配置；避免“双配置真相”。
4. 每次提取后跑 `scripts/architecture_audit.py`，看 hotspot 是否下降；不要靠增加新文件掩盖未接线。

## 从库里的参考

- 思路库 `idea-innov-d46ce9fe41`：内容寻址 + 原子 rename → 用于 `atomic_io.py` 的写入策略。
- 思路库 `idea-rev-9563d9d834 / idea-rev-6a764aeeff`：LRU 的 O(1) 命中/淘汰不变量 → 检索缓存设计约束（目前只作边界参考，不新增跨 session 缓存）。
- 思路库 `idea-rev-80a3c102db`：retry_call 的“最多 attempts 次，最后一次异常原样抛出” → 契约测试样例。
- 代码库检索还能找到 `python-atomicwrites`、`cacheout`、`python-memoization` 等实现；当前只采用与报告写原子性有关的原则，不复制不审计的第三方实现。
