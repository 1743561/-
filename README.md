# 1214

这是合订本 v1.2 里「数据按版本隔离」和「代码组 + 思路库」的最小落地：一个本地 SQLite 存储 + CLI + 种子数据，先把要用的资产库建起来。

现已包含 Host 插件接线（pre-step 分桶、llm/stream 账本、turn-stopping 验证器+升档、主线幻觉检测、只读支路注入、CUA guard）、实验工具、创新审核多轮验证自动收录、代码库定时复查；不含自动反推代码与网络爬取。

## 目录

```
dsh-plugin-1214-enhancer/
  src/plugin1214/
    store.py      # 代码库 / 思路库的 SQLite 读写与搜索
    ingest.py     # 本地文件、目录、URL 导入
    seed.py       # 内置种子（3 代码组 + 8 思路）
    safety.py     # 路径守卫：只写本工作区，拒绝受保护路径
    cli.py        # python -m plugin1214
    ledger.py / baseline.py / checks.py     # 账本、基线、动态检查
    versioning.py / timeshift.py / gate.py  # 版本识别、闲时规则、能力闸门
    innovation.py / innovation_audit.py / idea_ingest.py  # 创新实验、多层校验、自动收录
    code_review.py  # 代码库定时复查（语法/占位/失败证据/病灶重复组）
  index.js          # DSH Host 插件（监听 + 实验工具 + 内置定时器）
  examples/       # 3 段带成功 / 失败标注的示例代码
  tests/          # unittest
  data/
    library.db    # 数据库（由 seed 生成）
    seed/         # 导出的 JSONL 种子
```

## 数据模型

### 代码库（code_records + code_files + outcomes）

| 字段 | 含义 |
| --- | --- |
| id / title | 代码组标识与名称 |
| purpose | **这段代码的用处**（必填） |
| language / source_kind / source_url / source_repo / license | 来源信息；开源代码必须带 URL 与许可 |
| trust_level | unverified / reviewed / trusted / sandbox_only |
| status | verified / experimental / failed / archived |
| tags / contract | 标签与契约（入口、复杂度、前置条件等） |
| files | 代码正文 + sha256（一个代码组可多文件） |

`outcomes` 是**成功源 / 失败源**标注，每条记录包含：

- `result`: success 或 failure
- `task`: 在什么任务上成功 / 失败
- `source`: 结论来自哪里（单测、代码审阅、文档、线上）
- `evidence`: 证据
- `notes`: 备注

### 思路库（ideas + idea_codes）

`kind` 分三类：

- `reverse_derived`：从代码逆推出来的思路，**必须**关联至少一个 code_id
- `open_source_core`：开源项目核心思路，**必须**带 source_url 或 source_repo
- `manual`：人工录入

字段沿用 v1.2 的 schema v2：problem_context、constraints、key_insight、reasoning_path、rejected_alternatives、core_mechanism、trade_offs、evidence、verified_by、confidence、source_url、source_repo、license、model_version、novelty_type、hit_count、adopted_count、tags。

开源核心思路只存**思路摘要与出处**，不复制源码；需要源码时用 `ingest url` 显式导入，并填写 license、trust_level。

## 用法

```powershell
$env:PYTHONPATH = "$PWD\src"

python -m plugin1214 init
python -m plugin1214 seed
python -m plugin1214 stats

# 查看
python -m plugin1214 code list
python -m plugin1214 code show code-workspace-lru
python -m plugin1214 idea list --kind open_source_core
python -m plugin1214 idea list --query LRU

# 追加成功源 / 失败源
python -m plugin1214 code annotate code-workspace-lru --result failure --task "多线程并发" --source "review" --evidence "无锁"

# 新增一条逆推思路（完整字段用 --json 更方便）
python -m plugin1214 idea add --kind reverse_derived --code code-workspace-lru `
    --title "..." --key-insight "..." --problem-context "..." --confidence 0.8

# 导入本地代码
python -m plugin1214 ingest file examples/lru_cache.py --purpose "LRU 示例" --tags cache,lru
python -m plugin1214 ingest dir .\some_repo --purpose "仓库扫描" --limit 50
# 导入开源文件（需自备 license / trust 信息）
python -m plugin1214 ingest url https://raw.githubusercontent.com/... --title "..." --purpose "..." --license MIT

# 导入导出
python -m plugin1214 export data/seed
python -m plugin1214 import data/seed/ideas.jsonl
```

## 种子数据

- 3 个代码组：`LRUCache`、`retry_call`、`build_branch_block`，各带 1 条 success 与 1 条 failure 记录（单测通过 / 代码审阅发现）。
- 8 条思路：3 条由上述代码逆推，5 条是开源核心思路（CPython lru_cache、functools.singledispatch、requests.Session、Flask context locals、pytest assertion rewrite），均带出处与许可。

## 路径与可移植性

- `workspaceRoot` 默认取插件所在目录的父目录；把仓库放在任意盘、任意 DSH workspace 的子目录即可。
- 也可用 `config.workspaceRoot` 或环境变量 `DSH_1214_WORKSPACE` 显式覆盖。
- `dataDir` 默认由 `workspaceRoot` 派生：`<workspaceRoot>/dsh-plugin-1214-enhancer/data`；可用 `config.dataDir` 覆盖。
- Python CLI 默认从 `src/plugin1214/safety.py` 的位置推断 workspace；宿主启动的子进程会自动注入 `DSH_1214_WORKSPACE`。
- 代码里不再依赖固定的 `D:\` 路径。

## 安全边界

- 写操作只允许落在 `safety.py` 配置的工作区；其它路径拒绝写入。
- 受保护的另一个 profile 路径也会在 `safety.py` 硬拦截；部署时按本机环境调整。
- 数据默认写 `data/library.db`，可用 `--db` 覆盖，但覆盖路径仍受工作区与鱼家守卫限制。
- 外部内容导入后 `trust_level` 默认 unverified，后续接验证器时应先过校验再升为 trusted。

## DSH Host 插件（已安装）

- 包清单：`package.json`（`dsh.bundle.patch`）、`cordis.patch.yml`、`index.js`、`locale/en.json`、`locale/zh.json`、`icon.svg`
- 已装进 `desktop` profile（`application: applied`），监听 `agent/pre-step`、`llm/stream`、`agent/turn-stopping`
- 只对 cwd 在本工作区内的会话记录；受保护路径在校验和运行时会直接跳过
- 记录写入 `data/cost_ledger.jsonl`（schema_version 3）与 `data/host_events.jsonl`
- `pre-step`：分桶（规则+LLM 兜底、按 turn 沿用）、capability_gate；只读支路改为主链路内按需工具 `enhancer_readonly_branch`（不再用 agent.inject 弹消息）；`turn-stopping`：code/repo 回答验证器，失败用 `agent.steer` 重答（最多 1 次）；工具 guard 拒绝 CUA
- 实验工具 `enhancer_experiment`：probe / ask / quality / innovation / effort / judge / verify / pierce / sandbox，报告写 `data/experiments/`；`pierce` 穿刺工作区会话日志采样并写 `data/session_samples.jsonl` 供 C-01 使用
- 插件内置定时器：每周一 03:30（Asia/Shanghai）调用 `review-code` 复查代码库并写 `data/code_review.json`（不依赖外部 schedule）
- 升级/卸载走 Plugins 页面或 `plugin_manager`

## 测试

```powershell
cd dsh-plugin-1214-enhancer
python -m unittest discover -s tests -v
node tests/host_plugin.test.mjs
```

## 进度与模块

- 任务清单：`TASKS.md` / `tasks.json`（A–I 组）
- 进度报告：`PROGRESS.md`
- Hook 映射调研：`docs/HOOKS_MAPPING.md`
- 已实现模块：代码库/思路库（store）、版本识别（versioning）、账本 v3（ledger）、
  配置（config）、能力闸门（gate）、质量判定（quality）、执行形态（execution）、
  只读支流（branch）、闲时时移（timeshift）、创新板块（innovation）

## 当前状态（2026-12-17 查验）

- 后续待办：`NEXT_TASKS.md`（K-01..K-06）
- C-01：pass，536/500；buckets code 135/125、conversation 118/100、repo 78/75、unknown 205/200。
- C-02：pass；A1'–A10' 全部 pass（A2' 仍 provisional），A11' 也 pass（代码组场景 +8.15%）。
- C-03：pass（阈值冻结）；I-02：pass（含 confidence_calibration）。
- Hook 5：已接主链 `enhancer_library_retrieve`（本地优先、缺失自动收录、user_notice）。
- Hook 6：`contract` 字段存在，但契约验证器仍未接线。
- LLM 自动逆推：已有 L1/L2/L3 层级定义，但“代码组 L1 → L2/L3”的自动拆解管线未实现。
- 开源采集器：GitHub 单次自动检索 + 单文件收录已实现；GitLab、批量采集和自动 trust 分级未做（新收录仍是 unverified）。
- 检索：仍是 SQL LIKE + JS 关键词打分；FTS5 / embedding 未启用（A10' 已把 embedding 关闭）。
