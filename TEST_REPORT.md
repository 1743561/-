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
