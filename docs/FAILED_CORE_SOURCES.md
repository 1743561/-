# 核心源复核清单（环境误报修正后）

更新时间：2026-12-17 22:17（自动生成，见 `scripts/report_review_failures.py`）
复核规则：setuptools/distutils 白名单；本地包上下文识别；缺第三方依赖记 info 不算 issue；todo_marker 记 info。

## 定向收集的 5 个核心源

| 源 | 许可证 | 用途 | 适合项目工程 | 复核结论 |
| --- | --- | --- | --- | --- |
| [icontract](https://github.com/Parquery/icontract) | MIT | design-by-contract 装饰器：前置/后置条件、不变量、可继承契约 | Python 库/SDK、内部服务接口、数据管道前置条件 | candidate：下载超时，未入库；syntax/relevance 仍 pending |
| [deal](https://github.com/life4/deal) | MIT | design-by-contract 装饰器 + static analysis / test generation | Python 后端、CLI 工具、轻量契约与 Hypothesis 测试 | candidate：下载超时，未入库；syntax/relevance 仍 pending |
| [sqlite-utils](https://github.com/simonw/sqlite-utils) | Apache-2.0 | SQLite 工具库，含 FTS5 搜索辅助模式 | 本地知识库、数据 CLI、RAG 的 SQLite 检索存储 | 已复筛：无硬 issue；missing_import:click 是环境依赖 info，todo_marker 是 info |
| [deepeval](https://github.com/confident-ai/deepeval) | Apache-2.0 | LLM 评测框架，选的是 hallucination metric 实现 | RAG/问答/聊天机器人评测、模型回归与幻觉指标 | 已复筛：无硬 issue；missing_import:deepeval 是仓库上下文/环境 info |
| [gepa](https://github.com/gepa-ai/gepa) | MIT | GEPA 反射式 prompt/code 优化引擎 | Prompt 优化、Agent/评测驱动的自动迭代实验 | 已复筛：无硬 issue；missing_import:gepa、tqdm 是环境 info |

## 自动采集：当前硬 issue（0 条）

| 代码组 | 许可证 | 分类 | 适合项目工程 | 未通过原因 |
| --- | --- | --- | --- | --- |

完整机器可读清单：`data/harvest/review_failures.json`。

说明：旧版 92 条大多为环境假阴性，复筛后 with_issues=0，仍为 trust_level=unverified，需人工复核；缺失依赖等保留在 code_review.json 的 infos。
