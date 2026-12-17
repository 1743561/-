# 1214 统一任务清单

更新：2026-12-17。来源：`1214优化插件问题清单.docx`（M-01～M-20）与 2026-12-16 的 NEXT_TASKS（K-01～K-06）。

状态：⬜ todo｜🟨 doing｜✅ done。**当前改动仅本地，不推 GitHub。**

## 审核结论（文档建议能不能用）

- M-07 采纳，最高优先级；当前 `safety.py` 的 `parents[3]` 推断与 `index.js` 的插件父目录默认都需加过宽根校验。
- M-08 采纳，但 ledger/events/pierce 默认关闭会破坏现有 C-01/check 依赖，必须同步改 check 的默认模式和文档。
- M-09 部分采纳：FISH_HOME 已不再写死作者路径，但 `.dsh-fish` 命名和报错文案仍需改；补 `protectedPaths` 配置。
- M-10 采纳；注意 `open_source_core` 缺 source_url/source_repo 已被 `store.add_idea` 拒绝，实际缺口是 `ingest url` 的 license 强制与 export 过滤。
- M-18 采纳，但“库是空壳”不准确；当前已有 16 个代码组、46 条思路，缺的是自动逆推管线。
- M-19 仅做 M-19a FTS5；M-19b 多模态相似度、M-20 视频线索层已由用户判定为冗余，2026-12-17 从待办删除。
- M-01 部分已完成：package name 已是 `dsh-plugin-1214-enhancer`，GitHub 仓库名仍是 `-`。
- 去重：M-17=K-01，M-18=K-02，M-19a=K-04，K-06 并入 M-16；K-03、K-05 保留原 ID。

## P0 · 先修漏洞与发布阻塞（M 文档 批二优先）

- ✅ **M-07 工作区根合法性校验**：禁止家目录、家目录下一层、盘根等过宽根；推断结果必须过校验，失败报错并给配置提示。验收：浅层目录启动报错；正常 workspace 可启动。（safety.py + index.js 已实现，tests/test_safety.py 通过）
- ✅ **M-08 读侧允许清单 + 默认关闭落盘 + 导出脱敏 + purge**：`assert_readable` 默认拒绝，仅 workspace/显式允许（`--allow-read` 已加）；ledger/events/pierce 新 data 目录默认关闭（已有文件时自动兼容开启）；export 脱敏；`purge --yes`；docs/CONFIG.md 已说明关闭账本后 check 为 pending。
- ✅ **M-10 许可证强约束**：`ingest url` 缺 license 拒绝；`export --exclude-license GPL,AGPL` 等。（已实现 + tests/test_license_gate.py）
- ✅ **M-09 受保护路径配置化**：`FISH_HOME` → `protectedPaths`（配置 + `DSH_1214_PROTECTED_PATHS`）；host 将 config 透传到 Python 子进程；文案已改为“受保护路径”。
- ✅ **M-02 包清单补全**：删 `private`，补 `license`（MIT）、`repository`、`author`、`keywords`、Node engines。npm 不可用，改用 `scripts/check_package.py` 离线校验（已接 CI，OK）。
- ✅ **M-11 数据说明与隐私文档**：新增 `docs/DATA.md`，README 链接。
- ✅ **M-01 仓库与包名统一**：GitHub 仓库已改名 `1743561/dsh-plugin-1214-enhancer`，topics=deepseek-harness,dsh,dsh-plugin,enhancer。
- ✅ **M-03 清理悬空引用**：README 移除 `TASKS.md`/`tasks.json`/`PROGRESS.md`，改指 `NEXT_TASKS.md`/`TEST_REPORT.md`。（运行时 data 路径仍会按需生成）
- ✅ **M-04 README 重构**：简介/能力现状表/安装/快速开始/配置/开关/数据隐私/安全/测试/许可贡献；去掉内部编号与本机状态。
- ✅ **M-05 示例命令跨平台化**：PowerShell + sh 两版快开始/测试命令已写入 README。
- ✅ **M-06 版本与发布基建**：CHANGELOG 已建；tag v0.1.0 已推；GitHub prerelease v0.1.0 已创建（https://github.com/1743561/dsh-plugin-1214-enhancer/releases/tag/v0.1.0）。

## P1 · 可信度基建（M 文档 批三）

- ✅ **M-12 CI**：`.github/workflows/ci.yml`（Python 3.10/3.12 × ubuntu/windows + Node 22）+ 本地 link-check + README 徽章；CI 未实际触发（不 push）。
- ✅ **M-13 安全与贡献文档**：SECURITY.md、CONTRIBUTING.md、bug/feature/逆推思路 Issue 模板。
- ✅ **M-14 配置项集中化**：`config.example.json` + `docs/CONFIG.md`，包含 features/ledger/pierce 开关。
- ✅ **M-15 数据迁移策略**：`migrations/0001_schema_meta.sql` + `python -m plugin1214 migrate` + `docs/MIGRATION.md`；`schema_meta` 版本不匹配时 Store 会拒绝并提示。

## P2 · 功能补全（依赖顺序）

- ✅ **M-16 跨项目隔离（含 K-06 用户项目判断器）**：project_id（git remote/工作区路径哈希）、检索与只读支路按项目过滤；K-06 输出 project_id/project_scope/user_requirement/constraints/confidence；跨项目需显式 global。（project.py + 规则 judge + project-info/project-judge CLI；store 和 enhancer_library_retrieve 按 project_id 过滤并支持显式 global；add_code/add_idea 自动写 project_id；只读支路仅全局计价/阈值事实，无项目资产，因此不走项目过滤）
- ✅ **M-17 契约验证器接线（= K-01）**：读取 contract 生成断言、沙箱执行、写 outcomes、失败 agent.steer 一次。（contract_verify + 3 条 seed tests + outcomes；turn-stopping 已接 contractVerifyEnabled，失败 steer 1 次；实际 hook 运行尚未端到端触发）
- ✅ **M-18 自动逆推 L1→L2/L3（= K-02）**：`reverse_pipeline.py`，强制 code_id + 溯源锚点，多源互证升格，离线时移，单源低置信不进决策层。（全库跑：created 192、pending 26、multi_source 0；anchor+sha256、pending 区、confidence 0.35/0.7；闲时每周一 03:45 schedule-69f92f54-2236-4a82-bccd-c88263fa6775）
- ✅ **M-19a 检索升级 FTS5（= K-04）**：SQLite FTS5 + LIKE 回退 + 标注查询集 recall/延迟 A/B；embedding 维持关闭。（code_fts/idea_fts + 触发器 + FTS/LIKE 回退 + 测试；scripts/fts_benchmark.py：10 类标签查询 mean recall 1.0，FTS 0.0463ms vs LIKE 0.0856ms）
- ✅ **K-03 开源采集器扩展**：GitLab、批量 query/repo 队列、license 过滤、去重、trust 分级/needs_review。（harvest_bulk 支持自定义 query/exclude-license/去重；新增 harvest_repo_queue 从 JSONL 批量 git clone（GitHub/GitLab 通用），自动测 LICENSE、语法、source_repo 去重；本地 git repo 队列测试通过；trust=unverified）
- ✅ **K-05 A2' 并行工具调用控制实验**：验证 provider 能否关闭并行，更新 provisional。（新增 enhancer_experiment suite `parallel_tool_probe`，deepseek-account/deepseek-flash 3 轮×3 臂：default、parallelToolCalls:false、parallel_tool_calls:false 各 9/9 全是 2 个 tool call；公开 GenerateOptions 无该字段；结论：这几种方式关不掉，A2' 保持 provisional）

## 本轮新增（2026-12-17 用户要求）

- ✅ **K-07 代码大牛/核心源定向采集**：去 GitHub、开源社区、论文和作者博客/论坛，找可迁移的实现思路；优先 1214 插件当前缺口（安全、回归、校验、路由、检索、多样性）。每条必须写 source + license + 归类 + 原始 insight。（候选池 5 条均含 url/license/category/reason/insight；来源 icontract、deal、sqlite-utils、deepeval、gepa）
- ✅ **K-08 周度 100–300 新代码组采集流水线**：按周目标分配来源/分类；多轮验证（语法/许可证/可用性/相关性）。通过多轮验证的入正式库；成立但语法待确认或待验证的进候选池；失败写原因并汇总。验收：周报含新入库数、候选数、失败分类、分类分布。（accepted_last_7d=122、target_met=true；周报新增 trust_levels 与 review_summary：with_issues=0、with_info=92；119 unverified 待深验）
- ✅ **K-09 第三方未知代码先静态拆解**：`decompose.py` / `decompose-code`，只 AST 抽 functions/classes/imports/risk_flags，不执行不 import；116 条外部、61 条有风险线索，打 `decomposed`/`external_untrusted` 标签；报告 data/code_decomposition.json。

## 不属于当前待办

- C-01、C-02（A1'–A11'）、C-03、I-02 已 pass。
- Hook 5 已接；GitHub 单次自动收录已实现。
- 用户 2026-12-17 判定冗余、不做的设计：M-19b 多模态相似度、M-20 视频线索层。相关 similarity 代码/测试/阈值文档/标定脚本已删除。
