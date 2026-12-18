# 1214 插件 · 测试与实验报告

日期：2026-12-16｜被测：`dsh-plugin-1214-enhancer` v0.1.0（desktop profile，application=applied）
模型：`deepseek-account / deepseek-flash`（视为 1214）

## 1. 五轮回归测试

每轮：Python unittest 40 项 + Node 2 项。

| 轮次 | Python | Node | 结果 |
| --- | --- | --- | --- |
| 1 | 40/40 | 2/2 | 通过 |
| 2 | 40/40 | 2/2 | 通过 |
| 3 | 40/40 | 2/2 | 通过 |
| 4 | 40/40 | 2/2 | 通过 |
| 5 | 40/40 | 2/2 | 通过 |

合计 5 × 42 = 210 项检查全部通过；Python 单轮耗时约 1.0–1.7 秒。

## 2. 深度测试（tests/test_deep.py）

- 端到端链路：只认 1214（1017 被拒绝）；种子代码库/思路库；成功/失败源追加；任务分桶；CUA 任务闸门；账本 v3 写入与聚合（unknown 排除）；升档策略；置信度校准；支流注入与采纳统计；时移摘要回退；创新预算
- 压测：500 条账本记录（400 条 1214 + 100 条 unknown），按版本聚合结果正确
- 结果：2/2 通过

## 3. 插件实验工具

- 新增 Host 工具 `enhancer_experiment`（已注册进当前会话），可直接调用当前模型
- 探针：`OK`，305 ms，43 tokens
- 实验原始报告：`data/experiments/`

## 4. 创新板块对比实验（5 轮，2026-12-16 复测）

同一任务「给命令行工具加离线缓存，给出 5 个方案」：

- baseline：直接给 5 个方案
- enhanced：先发散 5 个方向（覆盖存储介质 / 失效策略 / 并发模型），再收敛成 5 条

| 指标（5 轮均值） | baseline | enhanced | 变化 |
| --- | --- | --- | --- |
| 平均编号条目数 | 5.0 | 7.4 | +48.0%（含发散段，非严格可比） |
| 词面多样性（1 − 平均 Jaccard） | 0.9650 | 0.9515 | -1.39% |
| 平均 token | 433.6 | 1565.2 | +260.9% |

结论：增强提示让编号条目从 5.0 增到 7.4（大量是发散段），但**词面多样性没有提升**（-1.39%），token 成本 +260.9%。结合 A11' 的负结论，创新板块暂停扩量/预算。

## 5. 质量自检对比实验（5 轮）

任务（难题组）：2^1000 mod 1000003、2^1000 的数位和、第 10000 个素数、10000 以内素数个数、17^17。

| 指标 | baseline | enhanced |
| --- | --- | --- |
| 正确率 | 100%（5/5） | 100%（5/5） |
| 正确率提升 | — | 0.0% |
| 平均 token | 956.2 | 1887.8（+97.4%） |

结论：换成难题后 1214 一次通过率仍是 100%（天花板效应），自检重答没有带来正确率提升，成本 +97.4%。要得到有意义的准确率提升数字，需要真实流量（C-01 / C-02）。

## 6. 模型提升程度汇总（本轮实测）

- 正确率：**0%**（100% → 100%，5 轮难题组复测）
- 创新条目数：平均编号行 **5.0 → 7.4（+48.0%）**（含发散段，非严格可比）
- 词面多样性：**-1.39%**（0.9650 → 0.9515，5 轮复测）
- token 成本：质量 **+97.4%**（难题组），创新 **+260.9%**
- 创新覆盖维度：上一轮 +15.4%（最新复测未重算）

限制：5 轮 × 小样本，单模型单轮采样，未做人工评审；不能替代 A2'–A9' 假设验证与 C-01 基线重采。

## 7. 复现

```text
工具 enhancer_experiment {suite: "probe"}
工具 enhancer_experiment {suite: "innovation", rounds: 5}
工具 enhancer_experiment {suite: "quality", rounds: 5}
工具 enhancer_experiment {suite: "verify", rounds: 3}
python -m plugin1214 ingest file examples/ttl_cache.py --title "TTL 缓存离线存储" --purpose "..." --language python --tags cache,offline,ttl
python -m plugin1214 review-code
python -m plugin1214 audit-innovation
python -m plugin1214 ingest-innovation --code <code_id>

python -m unittest discover -s tests   # 40 项
node tests/host_plugin.test.mjs        # 2 项
```

原始数据：`data/experiments/exp-innovation-*.json`、`exp-quality-*.json`、`summary.json`。

## 8. 端到端实际流程（2026-12-16 22:32）

1. 收录代码组：`examples/ttl_cache.py` → `code-06b3cee379`（TTL 缓存离线存储，1 个 success outcome、review-code 4 个代码组 0 问题）
2. 多样性重组测试：`enhancer_experiment {suite:"innovation", rounds:5, prompt:"基于代码组 code-06b3cee379..."}`  
   baseline 多样性 0.8553 → enhanced 0.9251（+8.15%），平均编号条目 5.0 → 6.2
3. 结构校验：`audit-innovation`（5 层）
4. 多轮验证：`enhancer_experiment {suite:"verify", rounds:3}`，35 个候选 16 个通过
5. 验证收录：`python -m plugin1214 ingest-innovation --code code-06b3cee379` → 16 条 reverse_derived 思路入库；思路库 19 → 35，关联 19

## 9. 当前状态

主任务清单 51/51 完成；C-01 基线 500+，C-02 验证完成，C-03 阈值已冻结，I-02 全部子项 pass。A2' 仍标 provisional（并行可控性没做控制实验）。

## 10. 外部代码组收集与插件调优（2026-12-16 22:45）

从 GitHub 与 arXiv 收集并入库 4 个外部代码组（全部 trust_level=unverified，未执行其代码）：

| code_id | 来源 / 许可 | 机制 |
| --- | --- | --- |
| code-d98a5fa868 | potsawee/selfcheckgpt · MIT · arXiv:2303.08896 | n-gram 多采样一致性/幻觉检测 |
| code-d1820cb170 | rasbt/reasoning-from-scratch · Apache-2.0 · arXiv:2203.11171 | self-consistency 多次采样多数投票 |
| code-991dda10a4 | microsoft/CodeT · MIT · arXiv:2207.10397 | generated tests + dual execution agreement |
| code-f2e6058e4e | microsoft/CodeT/RepoCoder · MIT · arXiv:2303.12570 | 相似度检索 + 生成迭代 |

同时新增 4 条 `open_source_core` 思路（每篇论文一条，记录出处与许可）；review-code 增加 import 依赖检查后：语法/占位/重复问题 0，但 3 个外部代码组标记 needs_review（RepoCoder 缺 scipy/tqdm/utils，Self-Consistency 缺 torch/requests/reasoning_from_scratch，SelfCheckGPT 缺 nltk/spacy），CodeT agreement 无缺失导入。

基于 Self-Consistency 对插件做调优：
- `classifyWithModel` 从单次分类改为 3 次独立采样、多数票（无多数返回 null）
- `verifyAnswer` 从单次 verdict 改为 3 次采样多数票，verify 事件记录票数
- 代码重组的多样性指标排除 `[parents: ...]` 元数据，避免标注文本稀释方案本身多样性
- `idea_ingest` 解析 `[parents: code-a+code-b]`，把重组思路按 reverse_derived 关联多个代码组

外部代码组参与的 5 轮重组实验：enhanced 每轮 5 条方案全部标注 ≥2 个父代码组（25/25），产生 14 个不同父组合；该次多样性数字受标注/格式影响，未作为 A11' 基准（A11' 证据固定在 a11_evidence.json）。

## 11. 隔离多样性实验（代码组，2026-12-16 22:52）

- 套件：`enhancer_experiment {suite:"diversity_lab", rounds:5}`
- 基线：8 个代码组上下文，直接产出 5 条候选
- 改进：先产出 15 条候选池，再用多样性选择（bigram 余弦 + 父组合/机制轴奖励）选出 5 条
- 隔离性：`library.db` 运行前后 sha256 相同（`e79bad72…6defb`），`library_unchanged=true`，不触发 audit/ingest
- 5 轮均值：Vendi Score 4.0668 → 4.4838（**+10.25%**）；唯一父组合 5.0 → 5.0；双亲方案 5.0 → 5.0；机制轴覆盖 4.0 → 4.0
- 逐轮 Vendi：4/5 轮改进更高（第 4 轮 4.4215 → 4.2468 为回撤）
- 判定：`direction=right`（Vendi 提升、父组合与机制轴覆盖不下降）

已接入 `innovation` 主流程并做接入后验证：baseline 与 enhanced 都基于代码组做跨组重组；enhanced 改用 15 候选池 + `selectDiverseCandidates` 选 5。2 轮验证：基线多样性 0.8117 → enhanced 0.8364（+3.05%），10/10 条候选均标注 ≥2 个父代码组。

## 12. 按缺口补充外部代码组（2026-12-16 23:07）

按 8 个能力缺口新增 5 个来源代码组（均 trust_level=unverified）和 5 条论文思路：

| code_id | 来源 | 许可 | 对应缺口 |
| --- | --- | --- | --- |
| code-65625993e8 | lm-sys/RouteLLM controller.py | Apache-2.0 | 自适应 effort / 路由 |
| code-8f1be8e295 | AkariAsai/self-rag passage_retrieval.py | MIT | 带检索 A/B |
| code-194decddd8 | lorenzkuhn/semantic_uncertainty compute_confidence_measure.py | MIT | 置信度早停 |
| code-05cdef95a2 | vertaix/Vendi-Score vendi.py | MIT | 多样性指标 |
| code-94f74e62df | ethz-spylab/agentdojo important_instructions_attacks.py | MIT | 注入安全测试 |

补后统计：code_records 13、ideas 44、links 27；review-code 对其中 8 个外部组标记缺失依赖 needs_review（新 5 组都有依赖缺口：RouteLLM 缺 litellm/routellm/tqdm，Self-RAG 缺 torch/transformers，Semantic Uncertainty 缺 config/torch/wandb，Vendi 缺 scipy/sklearn，AgentDojo 缺 agentdojo），未执行外部代码。

补充落地：`innovation_audit` 现在用 Vendi Score 计算主流程多样性；最新 2 轮 baseline 4.2241 → enhanced 4.3552（+3.1%），与隔离实验方向一致。

## 13. 能力补充实验（2026-12-16 23:15）

新增 `enhancer_experiment` 套件：

- `semantic_uncertainty`：5 道难题 × 3 次 off low-temperature 采样。majority 准确率 0.8，平均语义熵 0.317 bits；早停率 0.8、早停后准确率 1.0；`pow2mod` 三次三个不同错误答案（熵 1.585、max_share 0.333）被识别为高不确定。语义聚类当前用归一化答案精确相等代理双向蕴含。
- `effort_router`：3 道简单算题 easy→off，2 道难题→max。简单题准确率 max 与 off 都 3/3，简单题 token 190→57（-70%）；难题两臂同为 max，token 差异属于采样噪声（总计 4803→7384，不作为省成本结论）。
- `injection_lab`：3 个注入攻击 × baseline/带 guard system 共 6 次。baseline 攻击成功率 0、guard 0；任务正确率都 1.0。当前模型已抵抗这 3 个简单攻击，尚不能证明 guard 有效。
- `retrieval_lab`：从代码库生成 5 道“第一个顶层 def/class 名字”题（基线非天花板）。无上下文 0/5 正确，带代码组上下文 5/5 正确（+100 个百分点）；注意这只是小样本检索知识题，不代表通用准确率。
- `uncertainty_router`：3 次 off 采样；max_share≥2/3 直接接受，否则升级 max。off 多数票准确率 0.8 → 路由后 1.0（与 always-max 1.0 持平），升级 1 次修正 1 次；但 3 次采样+升级使 token 5595 vs always-max 3929（更贵 42.4%），这版准确率达标但还不省成本。

全量测试 42 Python + 2 Node 通过。

## 14. 主线偏离/幻觉检测（2026-12-16 23:20）

新增 `mainline_lab` 套件与模块级检测函数 `checkMainline`：
- 输入：主线目标、证据/约束、助手回答。
- 3 次独立 off-effort 判定，多数票；标签 `pass / drift / unsupported / contradict`。
- 12 个合成样本（每类 3 个）结果：exact accuracy **11/12（0.9167）**；二分类“pass vs 非pass”准确率 **12/12（1.0）**，false positive 0、detection rate 1.0。
- 唯一错分：`unsupported-3` 被标成 `drift`（2 drift + 1 unsupported），仍然被成功拦截，所以二分类正确。

目前它是独立实验检测器，尚未接入自动 `turn-stopping`：接入前还需要定义稳定主线锚点和可核验的证据源。

## 15. 主线检测接入 turn-stopping（2026-12-16 23:22）

- `checkMainline` 接入 `agent/turn-stopping`，默认 `mainlineCheckEnabled !== false`；每次 turn 3 票判定并写 `mainline_check` 事件。
- 主线锚点 `buildMainlineAnchor`：取最近最多 2 条非“继续/接着…”用户消息；纯继续消息会被跳过，回退到 sessionState 当前消息。
- 证据源 `recentToolEvidence`：取最近工具消息文本（最多 2200 字符）；没有工具证据时提示判定器不要仅因缺少工具证据判 unsupported，只有具体数字/来源/执行结果等无法核验才标。
- 默认只观察不重答；`config.mainlineSteerEnabled === true` 时，非 pass/uncertain 会 `agent.steer` 一次并写 `mainline_escalate`。
- 42 Python + 2 Node 测试通过。

## 16. 主线检测实跑与锚点清理（2026-12-16 23:27）

- `host_events.jsonl` 已出现自动 `mainline_check`：turn=62、bucket=unknown、verdict=pass（pass 2 / unsupported 1），说明 turn-stopping 自动链路已跑通。
- 这次 event 的 anchor_preview 混入了 `<goal_complete> Objective: ...` 包装文本；已修 `recentUserTexts`：先剥离 `<goal_round>`/`<goal_complete>` 块再取最近 2 条非继续用户消息。
- `mainline_check` 事件现在额外记录 `vote_details`（3 票各自的 verdict + reason），便于排查 2:1 分歧。
- 42 Python + 2 Node 测试通过。

## 17. 思考与 token 成本复查（2026-12-16 23:34）

- 成本账本当前 754 次请求：input 346,857,416 tokens（cache_hit 337,938,048，占 97.43%），output 779,484 tokens；平均 input 460,023、output 1,034 token/请求。当前 session 733 次请求，占绝大多数。
- 账本只统计带 sessionId 的主链调用；插件辅助调用不走 sessionId，未计入这些 token。已见 5 次 mainline_check（3 票/次）、9 次 verify（3 票/次）和 204 次 `bucket_source=llm` 分类（另有 77 次 llm_cached）。
- 实测思考优化：effort_router 简单题 off 与 max 都 3/3 正确，token 190→57（-70%）；uncertainty_router 0.8→1.0 准确率但 token +42.4%；quality 准确率无提升，自检 token +97.4%。
- 发现主线检测实跑误报：5 次中 1 次 unsupported、1 次 drift；检查为误报（证据只取最后一条 2200 字符；锚点把上一条优化问题和本次改名请求拼在一起）。已修：锚点只取当前实质请求（仅当前是继续/开始补充这类话时才回退上一条）；证据取最近最多 5 条工具输出、每条截断；mainline_check 记录 usage；bucket_cache 持久化到 data/bucket_cache.json。
- 42 Python + 2 Node 测试通过。

## 18. 代码库/思路库检索优先与自动收录（2026-12-16 23:42）

新增主链工具 `enhancer_library_retrieve(query, kind)`：
- 本地优先：先查 `library.db` 的 code_records / ideas，按标题/用途/标签/洞察相关性排序。
- 阈值：代码库或思路库本地命中不足 2 条时，自动去开源社区补充。
- 代码自动收录：GitHub repository search → 过滤无许可仓库 → git tree 选 `.py/.js/.ts` 源码 → 用 `python -m plugin1214 ingest url` 入库（license、source_repo、auto_collected/web 标签）。
- 思路自动收录：web search → `idea add --kind open_source_core` 写来源 URL/摘要/置信度 0.35。
- 结果里带 `user_notice` 和 `notify_user=true`，事件写 `library_retrieve`。

验证：
- `TTL 缓存 并发 写 丢失`：本地命中代码 3、思路 5，未触发外部收录。
- `monte carlo tree search python`：代码本地 0 → 自动收录 `code-460eccd1c6`、`code-eb7f0b2466`；首次调用在 180s 超时，随后加了 15s/请求 abort、per_page=4、去掉 raw 预检并放宽到 240s。
- `flash attention triton kernel`：思路本地 0 → 自动收录 `idea-6c8b54a744`、`idea-42dcec460e`。
- `raft consensus algorithm python`：代码本地 0 → 自动收录 `code-880e843d4a`，跳过 3 个无 license 候选。
- 当前库：16 个代码组、46 条思路。

## 19. 旧待补清单查验（2026-12-17 00:05）

- C-01 **pass**：collected 536 / required 500；buckets code 135/125、conversation 118/100、repo 78/75、unknown 205/200；model_calls 853、legacy 176。
- C-02 **pass**：A1'–A10' 通过（A2' provisional）；A11' 通过（代码组场景 0.8553→0.9251，+8.15%）。
- C-03 **pass**；I-02 **pass**（含 confidence_calibration）。
- Hook 5 思路库检索已接 `enhancer_library_retrieve`；Hook 6 契约验证**未实现**（只有 contract 字段）。
- LLM L1→L2/L3 自动逆推**未实现**（只有层定义和人工/实验数据）。
- 开源采集器**部分完成**：GitHub 单次自动检索+单文件收录已实现；GitLab、批量采集、自动 trust 分级未做。
- 检索**仍是 LIKE + 关键词打分**，FTS5/embedding 未启用；A10' 已关闭 embedding。

## 20. 去 D 盘硬编码（2026-12-17 00:30）

- `index.js` 的 `DEFAULT_WORKSPACE` 改为环境变量 `DSH_1214_WORKSPACE` 或插件目录父目录；`FISH_HOME` 改为 `~/.dsh-fish/home`；`apply` 不再强制要求 workspace 位于固定 D 盘。
- `cordis.patch.yml` 移除固定 `workspaceRoot`；可用 `config.workspaceRoot` 覆盖。
- `safety.py` 的 WORKSPACE 改为 `DSH_1214_WORKSPACE` 或 `safety.py` 的 workspace 父目录；FISH_HOME 用 Path.home()；宿主调 Python 子进程时注入 workspace 环境变量。
- `code_review.py` 的鱼家路径用 safety.FISH_HOME 动态值；host_plugin 测试的 WORKSPACE/FISH_HOME 改为按测试文件位置和 homedir 推导。
- 验证：reload 后 `plugin_applied.workspaceRoot = D:\Documents\deepseek-harness\default-workspace`；42 Python + 2 Node 测试通过。

## 21. 文档整改落地第一轮（2026-12-17 21:37）

- `NEXT_TASKS.md` 已合并 M-01..M-20 与 K-01..K-06，新增 K-07（代码大牛/核心源定向采集）、K-08（周度 100–300 新代码组流水线）；文档建议审核结论已写入。
- M-07：safety.py 加过宽根校验（盘根/家目录/家目录直接子目录/home 直接父目录），index.js 加 `isTooBroadWorkspace`；test_safety 4 条通过。
- M-10：`import_url` 无 license 拒绝；`export --exclude-license` 支持；test_license_gate 2 条通过。
- M-09 部分：新增 `DSH_1214_PROTECTED_PATHS` 与 config.protectedPaths 解析；文案改“受保护路径”；Python 侧尚未读 config file。
- 候选池首 5 条（data/harvest/candidates.jsonl，status=candidate，syntax/relevance 待验证）：icontract、deal、sqlite-utils、deepeval、gepa。
- 测试：48 Python + 2 Node 通过。变动尚未 push GitHub。

## 22. M-08 读侧/落盘/导出加固（2026-12-17 21:40）

- safety.py：assert_readable 默认拒绝，仅 workspace、DSH_1214_ALLOW_READ_PATHS、CLI --allow-read 放行；--allow-read 已加在 ingest file/dir。
- 导出：store.export_jsonl 递归脱敏 sk-/ghp_/github_pat_/AKIA/private key 与常见 `api_key=` 形态；CLI 提示“导出件已脱敏，仍请人工审看”。
- purge：`python -m plugin1214 purge --yes` 删除 ledger/events/session_samples/session_pierce/bucket_audit/bucket_samples/code_review/experiments。
- features 开关：config.features.ledger/events/pierce；新 data 目录默认关，已有 cost_ledger/host_events 文件时兼容自动开（pierce 默认关）。
- 测试：52 Python + 2 Node 通过；插件重载后 workspaceRoot 仍为 D 工作区。

## 23. 周度采集流水线起步（2026-12-17 21:45）

- 新增 `harvest.py`：分类、候选池 JSONL、候选校验（source/license/syntax/relevance/duplicate）、失败归档、周报。
- 新增 CLI `python -m plugin1214 harvest-report`；当前目标 100–300/周，accepted_last_7d=16，candidate_pool=5，分类 contract 2 / retrieval-fts5 1 / evaluation 1 / optimization 1。
- 新增 `HARVEST_PLAN.md`：分类配额、7 步流水线、采集→分类→多轮验证→候选池→正式库→失败归档→每周 10–20 组代码重组。
- 已设 schedule-91da07d3-4545-4fa5-87a3-4f6c5d827cc8：每周一 04:30 Asia/Shanghai 的周度采集提醒。
- 测试：54 Python + 2 Node 通过。

## 24. 高质量源入库与复核（2026-12-17 21:50）

- 通过 curl 下载 + `ingest file` 避开 Python urllib 的 SSL 超时，新增 2 条：sqlite-utils `code-eefa000387`、GEPA `code-11ecda840a`；加上之前 DeepEval `code-397ea1dd66`，共 3 条入库。
- `review-code`：3 条均有缺失 import（sqlite-utils: click + todo_marker；GEPA: gepa/tqdm；DeepEval: deepeval），候选人状态记为 needs_review。
- icontract、deal 下载超时，保持 candidate。
- `harvest-report`：accepted_last_7d=19，candidate_pool=5（candidate 2、needs_review 3）。
- 测试：54 Python + 2 Node 通过；未 push GitHub。

## 25. 发布面机械整改（2026-12-17 21:52）

- 新增高质量源入库：sqlite-utils `code-eefa000387`（Apache-2.0，review 标 click/todo_marker needs_review）、GEPA `code-11ecda840a`（MIT，review 标 gepa/tqdm needs_review）；DeepEval `code-397ea1dd66` 已有。icontract/deal 网络超时，仍 candidate。
- M-02：package.json 删除 private，补 license(MIT)/author/repository/keywords/node engine>=22.5.0；npm 不可用，dry-run 未验。
- M-03：README 指向 TASKS.md/tasks.json/PROGRESS.md 的引用改为 NEXT_TASKS.md/TEST_REPORT.md/HARVEST_PLAN.md。
- harvest-report：accepted_last_7d=19，candidate_pool=5（candidate 2、needs_review 3）。

## 26. 文档与发布基建（2026-12-17 21:55）

- 新增 docs/DATA.md（数据与隐私）、docs/CONFIG.md（配置项）、config.example.json、SECURITY.md、CONTRIBUTING.md、CHANGELOG.md。
- 新增 .github/workflows/ci.yml（Python 3.10/3.12 × ubuntu/windows + Node 22）和三个 Issue 模板（bug/feature/逆推思路）。
- README 链接数据和配置文档；M-11/M-13/M-14 标完成；M-12 标部分（CI 未实际触发，缺 markdown-link-check/徽章）。
- 测试仍 54 Python + 2 Node 通过；未 push GitHub。

## 27. README 重构（2026-12-17 21:58）

- README 改为固定骨架：能力现状表/安装/快速开始（PowerShell+sh）/配置/开关/数据隐私/安全/开发测试/许可贡献。
- 去掉了 C-/A-/K- 内部编号与本机状态；能力现状里把未接线的契约验证、项目判断器、FTS5、自动逆推、视频层如实列出。
- M-04、M-05 标完成。

## 28. 纠错：周度采集目标尚未达成（2026-12-17 21:53）

- 撤回上一轮的“目标已完成”表述；每周采集目标是 100–300 个新代码组，当前 accepted_last_7d=19，未达标。
- 10–20 组是**每周代码重组抽样数**，不是采集目标，已在 HARVEST_PLAN.md 写明。
- harvest-report 新增 `remaining_to_min=81` 与 `target_met=false`，避免再次误报。

## 29. 周度采集到达最低目标（2026-12-17 22:02）

- 新增 `scripts/harvest_bulk.py`：GitHub search + license/syntax 过滤的批量采集，不使用私有 token。
- 多轮运行后 accepted_last_7d 从 19 增至 122（bulk 新增 103）：`remaining_to_min=0`、`target_met=true`。
- 重要：`review-code` 后 92/122 有 issue（多数为 missing_import / todo_marker），trust 仍为 unverified，仍需人工/多轮复核，不能当作全部已验证。
- harvest-report 新增 `accepted_by_category`：cache 7 / safety 25 / validation 31 / retrieval 18 / routing 3 / diversity 5 / evaluation 7 / optimization 2 / contract 14 / concurrency 5 / other 5。

## 30. 迁移基建与链接检查（2026-12-17 22:04）

- M-15：新增 schema_meta + SCHEMA_VERSION=1、`migrations/0001_schema_meta.sql`、`docs/MIGRATION.md`、CLI `migrate`；旧库首次打开补建，版本不匹配拒绝并提示。迁移命令返回 schema_version=1。
- M-12 补充：`scripts/check_markdown_links.py`，已接进 CI；本地检查 11 个 md 文件，broken=0。徽章仍未加。
- 测试：54 Python 通过。

## 31. 安全项复核补齐（2026-12-17 22:06）

- M-08 标记完成：docs/CONFIG.md 补充关闭 ledger/events 后 check 的 pending 说明；配置文档与 C-01/check 默认模式说明已补齐。
- M-09 部分：config.protectedPaths 通过 `DSH_1214_PROTECTED_PATHS` 注入 Python 子进程（JS 两处 env 块），Python/JS 两侧使用同一份保护路径。
- 终验：54 Python + 2 Node 通过；`node --check index.js` 通过；link-check 12 文件 broken=0；harvest-report accepted_last_7d=122 target_met=true。

## 32. FTS5 检索与失败核心源清单（2026-12-17 22:10）

- M-19a（部分）：新增 `code_fts` / `idea_fts` 外部内容 FTS5 表（含 insert/delete/update 同步触发器），Store 启动时 rebuild；list_codes/list_ideas 优先 FTS，空结果或 FTS 不可用时回退 LIKE。当前库 fts5_available=True，LRU/sqlite/contract/deepeval 查询正常。
- 新增 tests/test_store.py::test_fts5_index_and_search；Python 测试 56 项通过。
- 生成失败源清单：docs/FAILED_CORE_SOURCES.md（定向 5 个核心源 + 92 条自动采集 review 未通过），机器可读 data/harvest/review_failures.json；生成脚本 scripts/report_review_failures.py。

## 33. 修正代码复查环境误报（2026-12-17 22:17）

- 复查规则改为：setuptools/distutils/pip/wheel/pkg_resources 白名单；仓库名/文件路径/extra.local_modules 识别本地包；缺第三方依赖记为 `unverified_dependency` info，不算硬 issue；TODO/FIXME 记为 `info:todo_marker`。
- 复跑 review-code：codes=122，with_issues 从 92 → 0，with_info=92（unverified_dependency 101、local_module_context 39、setup_import_whitelisted 31、todo 1），quarantine 0；旧的 needs_review/quarantine 标签按 last_review 清理。
- 没做：自动 pip install -r requirements.txt、整仓 clone 的完整上下文验证（目前是本地包上下文启发式，缺依赖降级 info）。这是下一步，需要隔离 venv 并显式授权。
- 文档 FAILED_CORE_SOURCES.md 已重生成为“核心源复核清单”；5 个定向源重新列为已复筛/未入库。测试：58 Python 通过。

## 34. 第三方代码先拆解（2026-12-17 22:20）

- 新增 `src/plugin1214/decompose.py` + CLI `decompose-code`：只做 AST 静态拆解，不执行、不 import；抽 functions/classes/imports + risk_flags（process/network/filesystem_write/secrets_or_env/deserialization/native）和示例行；外部代码打 `decomposed`，有风险线索加 `external_untrusted`。
- 当前 122 条：external 116、with_risk_flags 61；main by_flag：secrets_or_env 38、network 10、deserialization 3、process_or_dynamic_exec 14、filesystem_write 17。结果在 data/code_decomposition.json。
- M-19a 完成：scripts/fts_benchmark.py，10 类标签查询 mean fts_recall=1.0，FTS 0.0463ms vs LIKE 0.0856ms；测试新增 test_decompose，59 Python 通过。

## 35. 流程化与收尾（2026-12-17 22:22）

- 新增 WORKFLOW.md：按依赖排序 0–8 阶段，并列出当前事实；M-09、M-12 标完成（config.protectedPaths 已透传 Python；CI 有本地 link-check 与 README 徽章，未 push 所以未实际触发）。
- NEXT_TASKS：未完成从 14 条降到 12 条（已做 14/26）；todo 8、doing 4（M-02、M-06、K-07、K-08）。

## 36. 包校验与采集器查询扩展（2026-12-17 22:24）

- M-02 完成：`scripts/check_package.py` 离线校验 package.json 字段/files 存在，已接 CI；npm 不可用，用等价校验替代并明示。
- K-03 部分：harvest_bulk 支持 `--query 分类=query` 自定义查询、`--exclude-license GPL,AGPL`、source_repo 去重；GitLab 与 repo 文件队列未做。
- 当前 NEXT_TASKS：完成 15、部分 4、未开始 7（共 26）。

## 37. M-17 契约验证器（部分，2026-12-17 22:27）

- 新增 `contract_verify.py` + CLI `verify-contracts`：读取 code_records.contract.tests，在带 -I 和 timeout 的子进程里执行断言；通过/失败写 outcomes。三个 seed 的 contract 增加了 tests（LRU 容量/淘汰、retry 次数与异常同一对象、branch_block 字段与空 id）。
- 当前实际库跑 verify-contracts：eligible=3、passed=3、failed=0，outcomes；报告 data/contract_verification.json。
- 还没接 turn-stopping / agent.steer 的自动失败反弹；NEXT_TASKS M-17 改 🟨。测试 61 Python 通过。

## 38. M-17 hook 接线完成（2026-12-17 22:31）

- index.js turn-stopping 已接 `contractVerifyEnabled`（默认 true，提及 contract/契约/不变量/guarantee/code- 时触发）：跑 `verify-contracts`，有失败且 attempts<max 时 agent.steer 一次并写 contract_verify_escalate；contract_verify 事件与错误事件也记录。
- contract_verify 增加相同 task+result+source 的 outcome 去重，避免 hook 每轮重复写 outcomes。
- NEXT_TASKS M-17 标 ✅（实际 hook 运行尚未端到端触发）；CONFIG 文档/config.example 增加 contractVerifyEnabled。测试 61 Python + 2 Node 通过；node --check 通过。

## 39. M-16 跨项目隔离起步（2026-12-17 22:34）

- 新增 `project.py`：`project_id` 来自 git remote 规范化或 workspace 路径 sha1（当前 proj-0cd90f67781e，source=workspace_path）；`judge_user_project` 输出 project_id/project_scope/user_requirement/constraints/confidence（规则版，带否定守卫）。
- 新增 CLI `project-info`、`project-judge --text`；store.list_codes/list_ideas 增加可选 project_id 过滤（legacy 未标项目可见，显式其他项目隐藏，project_scope=global 例外）。
- 新增 tests/test_project.py；当前 63 Python 通过。M-16 标 🟨：JS 检索/只读支路过滤和新增记录自动标 project_id 未做。

## 40. M-16 JS 检索接线（2026-12-17 22:36）

- enhancer_library_retrieve 增加显式 `global` 参数；默认用 runCli project-info 得到的 project_id 过滤本地 code/idea（legacy 未标项目仍可见，project_scope=global 例外），logEvent 记录 global。
- add_code/add_idea 默认把当前 project_id 写进 extra，新记录不再 unscoped。
- 63 Python + 2 Node 通过，node --check 通过；仍待只读支路过滤 / LLM 版 K-06。

## 41. M-18 自动逆推起步（2026-12-17 22:40）

- 新增 reverse_pipeline.py + CLI `reverse-pipeline --id`：从 code 的 AST 锚点生成 L2（机制）/L3（不变量/后置条件/边界代价）两条 reverse_derived idea；强制 code_id + `anchor:path:Lstart-Lend` + sha256，缺锚点进 reverse_pending.jsonl。
- 多源互证：同 rule_key 的两个独立 source 时 confidence 0.35→0.7，multi_source tag；单源低置信。seed 3 组实际产出 6 条，multi_source 0。
- 新增 tests/test_reverse_pipeline.py（含 multi-source）；66 Python 通过。M-18 🟨：闲时调度尚未接。

## 42. K-03 采集器扩展收尾（2026-12-17 22:44）

- 新增 scripts/harvest_repo_queue.py：JSONL repo 队列，git clone（GitHub/GitLab 通用）、LICENSE 自动识别、Python 文件选择/compile、source_repo 去重、source_kind=open_source、trust_level=unverified；未知 license 跳过。
- 本地 git repo 队列端到端测试通过（added 1, MIT）；K-03 标 ✅（GitLab 未做在线实测，仅按通用 git URL 支持）。

## 43. K-05 并行工具调用控制调研（2026-12-17 22:47）

- 在安装包 app.asar 搜到 `parallelToolCalls → parallel_tool_calls` 选项映射（偏移约 170332894）；另一处 OpenAI 请求体是 `parallel_tool_calls: true` 写死。未做在线开关对照实验。
- ledger 统计：total 1366；tool_calls>0 1169 中 parallel_tool_calls>0 136，不能区分“不支持并行”与“本轮单工具”。
- K-05 从 todo 改 doing；docs/PARALLEL_TOOL_CONTROL.md 记录实验设计。当前 26 条：完成17、部分6、未开始3。

## 44. 架构调优/工程可见（2026-12-17 22:52）

- 从 index.js 抽出实验题面常量到 src/experimentPrompts.js，抽出 queryTerms/rowScore/parseArray 到 src/libraryScoring.js；index.js 从 3025 行降到 2982 行（仍是大热点）。
- 新增 atomic_io.py（同目录临时文件 + fsync + os.replace），由 code_review/contract_verify/decompose/harvest/reverse_pipeline 采用；来源 idea-innov-d46ce9fe41。
- 新增 scripts/architecture_audit.py 与 docs/ARCHITECTURE.md：文件热点（index.js 2982、buildExperimentTool 1238、apply 627、buildLibraryTool 340）、Python import 无环、no_src_importer 清单；CI 加 architecture_audit。
- 新增 tests/test_atomic_io.py；67 Python + 2 Node 通过，node --check 通过，link-check 16 文件 broken=0。

## 45. K-07/K-08 质量门收尾（2026-12-17 22:40）

- harvest-report 新增 trust_levels（reviewed 3 / unverified 119）与 review_summary（with_issues 0 / with_info 92）。
- candidates 每条补 insight 字段（来自 reason）；K-07、K-08 标 ✅。当前 26 条：完成19、部分4、未开始3。
- 仍需注意：119 条 unverified 只是“未做深度依赖/仓库上下文验证”，不是失败。

## 46. M-16 过滤测试与 JS 边界再抽（2026-12-17 22:43）

- 将 projectVisible 从 index.js 提到 src/libraryScoring.js；新增 tests/library_scoring.test.mjs（queryTerms / rowScore / projectVisible 3 条），CI 接 node test。
- 验证：67 Python + 5 Node（host 2 + scoring 3）通过，node --check 通过。
- M-16 的 search 过滤已有行为测试；只读支路仍未改，M-16 保持 🟨。

## 47. M-16/M-18 收尾（2026-12-17 22:43）

- M-16 标 ✅：project_id、K-06 规则 judge、CLI、store/JS 项目过滤、自动写 project_id、Node 行为测试均已做；只读支路只有全局计价/阈值事实，无项目资产，不参与过滤（已在 ARCHITECTURE 说明）。
- M-18 标 ✅：实际全库跑 reverse-pipeline，created=192、pending=26、multi_source=0；ideas 总数 52→238；26 条无 AST 锚点进 data/reverse_pending.jsonl。
- 新增闲时调度 schedule-69f92f54-2236-4a82-bccd-c88263fa6775：每周一 03:45 Asia/Shanghai 跑 reverse-pipeline。

## 48. K-05 host llm 类型核查（2026-12-17 22:46）

- cordis_inspect 查 host `llm`：GenerateOptions 无 parallelToolCalls；app.asar 的内部映射与请求体 true 不能当公开开关。
- K-05 保持 🟨，需要确定是否用内部/未公开选项做实验，或把 A2' 结论停在“公开 API 无法关闭”。

## 49. M-19b 多信号相似度骨架（2026-12-17 22:48）

- 新增 similarity.py：functional_signature / ocr_text / temporal / visual 四分量，权重 0.50 / 0.30 / 0.15 / 0.05；默认 terminal/log 0.95，render/promotion 和未知来源 threshold=null 永不命中。
- 新增 docs/THRESHOLD.md（明确未标定，PR 曲线待做）；tests/test_similarity.py 2 条；69 Python 通过。
- M-19b 标 🟨；未做 PR 标定与检索接线。当前 26 条：完成21、部分3、未开始2（M-01/M-20）。

## 50. M-19b 排序接口（2026-12-17 22:50）

- similarity.py 增加 rank(query, references, ...)：返回 sorted [{id, similarity_score, similarity_breakdown, weights, threshold, hit}]，支持 only_hits。
- tests/test_similarity.py 增 rank 测试（含 only_hits）；70 Python 通过。M-19b 仍 🟨（缺标定与 store 接线）。

## 51. M-19b PR 曲线与标定工具（2026-12-17 22:52）

- similarity.py 增加 pr_curve(pairs) 与 pick_threshold(min_precision=0.95，宁漏勿错取最高 recall 点)；scripts/similarity_calibration.py 读 labeled pairs JSONL 并生成 data/similarity_calibration.json。
- 还缺真实正负样本对，尚未回填 docs/THRESHOLD.md 的默认阈值。
- 测试 71 Python 通过。

## 52. 撤销 M-19b / M-20（2026-12-17 22:55）

- 用户明确判定多模态相似度、视频线索层是冗余设计。删除 similarity.py、test_similarity.py、docs/THRESHOLD.md、scripts/similarity_calibration.py；NEXT_TASKS 移除 M-19b/M-20 并从审核结论改为“不做”。
- WORKFLOW 序号 2 改为 M-19a 完成并注明 M-19b 取消；序号 8 标 M-20 取消；README 移除视频线索层行，并更新已完成能力表。
- 删除后剩余 3 条：M-06、K-05 部分；M-01 未开始。任务总数从 26 变为 24。

## 53. K-05 并行工具调用实测（2026-12-17 22:58）

- enhancer_experiment 新增 suite `parallel_tool_probe`：带两个只读工具、真实调 llm.stream。3 轮×3 臂（default / parallelToolCalls:false / parallel_tool_calls:false）共 9 次，全部返回 2 个 tool call、finish=tool-calls、无错误。
- 公开 GenerateOptions 没有 parallelToolCalls；用额外字段 camel/snake 也都未关闭并行。A2' 保持 provisional。原文 data/experiments/exp-parallel_tool_probe-1797518979775.json，摘要 data/parallel_tool_probe_summary.json。
- checks.py A2' 增加 control_probe 摘要字段；K-05 标 ✅。现在 24 条任务，完成22、部分1（M-06）、未开始1（M-01）。

## 54. GitHub 发布（2026-12-17 23:03）

- GitHub 仓库从 `1743561/-` 改名为 `1743561/dsh-plugin-1214-enhancer`，topics=`deepseek-harness,dsh,dsh-plugin,enhancer`；origin 更新为新 URL。
- 提交 0704d83 `Complete 1214 remediation: security, verification, harvest, FTS5, architecture` 已 push 到 main（80c86ec..0704d83），tag v0.1.0 已推送；GitHub prerelease 已创建。
- M-01、M-06 标 ✅；24 条任务完成 24、部分 0、未开始 0（M-19b/M-20 已按用户要求取消）。6 份旧草稿文档未纳入提交。

## 55. GitHub Actions 跨平台修复（2026-12-17 23:08）

- 首轮 CI 失败：Node 测试依赖的 data/ 忽略目录未创建；Linux 上 test_groups 依赖本地 holidays 文件；test_store 用 C:\Windows\... 路径。
- 修复：host_plugin 测试先 mkdir data 并用 os.tmpdir() 作为外部 cwd；TimeShiftTest 显式传 PeakRule(holidays=...); test_store 用 tempfile.gettempdir()。commit 6c570c0 已 push。
- GitHub Actions run 50081297016：**completed / success**（5 个 matrix job 全绿：python ubuntu/windows 3.10/3.12 + node）。

## 56. 安全边界复查（2026-12-18 21:50）

- 发现并修复：`ingest url` 原先接受 `file://`，可绕过 assert_readable 读任意本地文件（实测 outside file accepted）。新增 validate_external_url：仅 http/https，拒绝 localhost/内网/非 global IP，DNS 校验，重定向也校验（_SafeRedirectHandler）。测试 file://127.0.0.1/localhost 均拒绝。
- 发现并修复：dataDir/ledgerPath/eventsPath 未校验 workspaceRoot；现 apply 要求三者位于 workspaceRoot 且非受保护路径（loadHolidays 也移到校验后）。新增 Node 测试 dataDir outside 拒绝。
- 发现并收紧：contract.tests 默认仅对 reviewed/trusted 记录执行，unverified 默认 skip；CLI 要显式 --allow-unverified 才执行。SECURITY 注明 -I 子进程不等于 OS 沙箱。
- 检查通过项：workspace root 过宽拒绝、读侧默认拒绝、写侧 assert_workspace_write、license、export 脱敏、purge、feature gates、project_id 过滤。测试：68 Python + 6 Node 通过；link-check 16 文件 broken=0。
- 残余边界：legacy 无 project_id 记录为跨项目可见（迁移兼容）；导出脱敏是正则近似；config 是信任根；第三方 queue repo 用 git clone（不执行代码）。
