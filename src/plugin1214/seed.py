# -*- coding: utf-8 -*-
"""内置种子：3 个带成功/失败标注的代码组 + 8 条思路。

3 条来自本地示例代码的逆推，5 条是知名开源项目的核心思路（只存思路与出处，
不复制源码；原代码可按 source_url 用 ingest 导入）。
"""
from __future__ import annotations

from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def _read(name: str) -> str:
    return (EXAMPLES / name).read_text(encoding="utf-8")


def code_seeds() -> list[dict]:
    return [
        {
            "id": "code-workspace-lru",
            "title": "LRUCache（工作区示例）",
            "purpose": "纯函数/幂等查询的有界结果缓存：按最近使用淘汰，get/put/evict 均 O(1)",
            "language": "python",
            "source_kind": "workspace",
            "source_url": "examples/lru_cache.py",
            "license": "workspace",
            "trust_level": "reviewed",
            "status": "verified",
            "tags": ["cache", "lru", "data-structure"],
            "contract": {
                "entry": "LRUCache", "complexity": "O(1) get/put/evict", "requires": "hashable keys",
                "tests": [
                    "c = LRUCache(2)\nc.put('a', 1)\nc.put('b', 2)\nassert c.get('a') == 1\nc.put('c', 3)\nassert c.get('b') is None\nassert c.get('a') == 1\nassert len(c) == 2",
                ],
            },
            "files": [{"path": "examples/lru_cache.py", "content": _read("lru_cache.py"), "language": "python"}],
            "outcomes": [
                {
                    "result": "success",
                    "task": "纯函数 / 幂等查询结果缓存与有界淘汰",
                    "source": "tests/test_examples.py::TestLruCache",
                    "evidence": "单测通过：容量 2 下写入 3 个键，最久未用项被淘汰；命中后顺序刷新",
                    "notes": "适合高频重复计算，容量按内存与命中率权衡",
                },
                {
                    "result": "failure",
                    "task": "多线程并发 / 不可哈希键",
                    "source": "代码审阅：no lock；key 需要可哈希",
                    "evidence": "get/put 无锁；传入 list/dict 作为 key 会 TypeError",
                    "notes": "并发场景需外置锁或分段缓存；不区分 key 类型",
                },
            ],
        },
        {
            "id": "code-workspace-retry",
            "title": "retry_call（工作区示例）",
            "purpose": "对可重试异常做指数退避加抖动重试，限制最大次数与单次延迟",
            "language": "python",
            "source_kind": "workspace",
            "source_url": "examples/retry_backoff.py",
            "license": "workspace",
            "trust_level": "reviewed",
            "status": "verified",
            "tags": ["retry", "backoff", "resilience"],
            "contract": {
                "entry": "retry_call", "guarantee": "最多 attempts 次调用；最后一次异常原样抛出",
                "tests": [
                    "err = ValueError('boom')\ncalls = []\ndef boom():\n    calls.append(1)\n    raise err\ntry:\n    retry_call(boom, attempts=3, base_delay=0, jitter=False)\nexcept ValueError as e:\n    assert e is err\nelse:\n    raise AssertionError('should raise')\nassert len(calls) == 3",
                ],
            },
            "files": [{"path": "examples/retry_backoff.py", "content": _read("retry_backoff.py"), "language": "python"}],
            "outcomes": [
                {
                    "result": "success",
                    "task": "网络抖动、限流 5xx 等瞬时故障的重试",
                    "source": "tests/test_examples.py::TestRetry",
                    "evidence": "前两次抛错第三次成功；sleep 被 mock 后无等待",
                    "notes": "间隔 = min(max_delay, base_delay * 2^i)，可选 [0,1) 抖动",
                },
                {
                    "result": "failure",
                    "task": "非幂等写操作（POST / 支付 / 扣款）重试",
                    "source": "语义分析：重试会按次数重复执行",
                    "evidence": "函数不检查幂等性，默认异常类型全量重试",
                    "notes": "需要调用方保证幂等，或显式缩小 retry_on 范围",
                },
            ],
        },
        {
            "id": "code-workspace-branch-block",
            "title": "build_branch_block（工作区示例）",
            "purpose": "把前置检索结果封装为带 id、来源、时间、不可信标记的结构化数据块，供缓存边界之后注入",
            "language": "python",
            "source_kind": "workspace",
            "source_url": "examples/branch_block.py",
            "license": "workspace",
            "trust_level": "reviewed",
            "status": "verified",
            "tags": ["read-only-branch", "prompt-cache", "safety"],
            "contract": {
                "entry": "build_branch_block", "guarantee": "返回 dict 必含 id / untrusted / source / stale",
                "tests": [
                    "b = build_branch_block('id1', {'x': 1}, 'src')\nassert b['id'] == 'id1'\nassert b['untrusted'] is True\nassert b['source'] == 'src'\nassert b['stale'] is False\ntry:\n    build_branch_block('', {}, 'src')\nexcept ValueError:\n    pass\nelse:\n    raise AssertionError('empty branch_id should fail')",
                ],
            },
            "files": [{"path": "examples/branch_block.py", "content": _read("branch_block.py"), "language": "python"}],
            "outcomes": [
                {
                    "result": "success",
                    "task": "只读支流数据注入与采纳追踪",
                    "source": "tests/test_examples.py::TestBranchBlock",
                    "evidence": "返回块含 branch_id、untrusted=True、source、fetched_at、stale；可用于标记采纳",
                    "notes": "注入方需保证位置在共享前缀（缓存边界）之后",
                },
                {
                    "result": "failure",
                    "task": "把动态检索结果拼进 system prompt",
                    "source": "设计约束：合订本 v1.2 §3.2.4 前缀缓存硬约束",
                    "evidence": "system prompt 每轮变化会破坏共享前缀逐字节稳定，缓存全部失效",
                    "notes": "外部内容还有 prompt injection 风险，必须按不可信数据处理",
                },
            ],
        },
    ]


def idea_seeds() -> list[dict]:
    return [
        {
            "id": "idea-workspace-lru",
            "title": "哈希索引 + 有序链：让 LRU 的命中与淘汰都是 O(1)",
            "kind": "reverse_derived",
            "code_ids": ["code-workspace-lru"],
            "problem_context": "纯函数或幂等查询会重复计算，需要一个按最近使用淘汰的有限缓存。",
            "constraints": ["容量固定且 > 0", "键必须可哈希", "单进程单线程语义（不内置锁）"],
            "key_insight": "把「最近使用顺序」维护成一条能在两端 O(1) 移动的链，再用哈希表 O(1) 定位节点；命中、写入、淘汰都不需要排序或扫描。",
            "reasoning_path": [
                "朴素方案：dict 存值，满了遍历找最久未用，淘汰 O(n)",
                "观察：需要的是访问序而不是时间戳，顺序可以增量维护",
                "用 OrderedDict：命中时 move_to_end，超容时 popitem(last=False)",
                "核对三个路径：get / put / evict 都是 O(1)",
            ],
            "rejected_alternatives": [
                {"alt": "时间戳 + 定期排序淘汰", "reason": "每次淘汰 O(n log n)，时钟精度不保证访问顺序"},
                {"alt": "单纯 FIFO 队列", "reason": "命中不刷新顺序，表达不了「最近使用」"},
            ],
            "core_mechanism": "OrderedDict 存键值并维护访问序；get 命中后 move_to_end；put 超容时 popitem(last=False)。",
            "trade_offs": ["命中会改写内部顺序，遍历逻辑要注意", "非线程安全，多线程需外置锁或分段", "不区分 key 类型，相同值的不同类型键会冲突"],
            "evidence": ["examples/lru_cache.py", "tests/test_examples.py 通过"],
            "verified_by": "unit_test",
            "confidence": 0.92,
            "novelty_type": "渐进式",
            "tags": ["cache", "lru", "data-structure"],
        },
        {
            "id": "idea-workspace-retry",
            "title": "指数退避加抖动：用增长的随机间隔错开重试",
            "kind": "reverse_derived",
            "code_ids": ["code-workspace-retry"],
            "problem_context": "瞬时故障（网络抖动、限流 5xx）下，立即重试或固定间隔会放大拥塞。",
            "constraints": ["只对可重试错误重试", "调用方保证幂等", "总延迟有上限"],
            "key_insight": "第 i 次重试等待 min(max_delay, base * 2^i)，再乘 [0,1) 随机抖动：既让重试快速收敛，又打散多个客户端的重试时间。",
            "reasoning_path": [
                "立即重试会把下游打满，固定间隔会形成同步重试尖峰",
                "指数增长让故障恢复窗口内的重试频率递减",
                "随机抖动打散并发重试，避免惊群",
                "上限截断保证尾延迟可控",
            ],
            "rejected_alternatives": [
                {"alt": "固定间隔重试", "reason": "多客户端同步触发，形成惊群"},
                {"alt": "无限重试", "reason": "故障时放大流量，调用方可能永远不返回"},
            ],
            "core_mechanism": "循环最多 attempts 次；失败后 delay = min(max_delay, base_delay * 2**i)，抖动时再乘随机系数；最后一次异常原样抛出。",
            "trade_offs": ["尾延迟变长", "随机抖动影响可复现性", "非幂等操作会重复副作用"],
            "evidence": ["examples/retry_backoff.py", "tests/test_examples.py 通过"],
            "verified_by": "unit_test",
            "confidence": 0.9,
            "novelty_type": "渐进式",
            "tags": ["retry", "backoff", "resilience"],
        },
        {
            "id": "idea-workspace-branch-block",
            "title": "缓存边界之后注入 + 不可信标记：只读支流的数据块格式",
            "kind": "reverse_derived",
            "code_ids": ["code-workspace-branch-block"],
            "problem_context": "前置检索数据既要每轮可用，又不能破坏前缀缓存，也不能被模型当成指令。",
            "constraints": ["数据带来源与时间", "与共享前缀隔离", "外部内容按不可信处理"],
            "key_insight": "把动态检索结果做成带 id、来源、时间戳、untrusted 标记的结构化数据块，放在缓存边界之后注入；读方据 id 追踪是否被采纳。",
            "reasoning_path": [
                "system prompt 注入会让前缀每轮变化，缓存失效",
                "把动态内容放共享前缀之后的独立块，前缀保持稳定",
                "外部内容进 prompt 有注入风险，必须标记不可信并清洗",
                "采纳率难以统计，给块加 id 贯穿调用链",
            ],
            "rejected_alternatives": [
                {"alt": "拼进 system prompt", "reason": "动态内容破坏前缀稳定性，且抬高注入风险"},
                {"alt": "只存纯文本字符串", "reason": "无法追踪来源、时效与采纳"},
            ],
            "core_mechanism": "build_branch_block 返回 {id, kind, untrusted, source, fetched_at, stale, data}。",
            "trade_offs": ["增加 token 占用", "需主链遵守数据 / 指令分离约定", "id 需贯穿整个调用链才能统计采纳"],
            "evidence": ["examples/branch_block.py", "tests/test_examples.py 通过"],
            "verified_by": "unit_test",
            "confidence": 0.9,
            "novelty_type": "渐进式",
            "tags": ["read-only-branch", "prompt-cache", "safety"],
        },
        {
            "id": "idea-oss-cpython-lru-cache",
            "title": "functools.lru_cache：把「参数可哈希 + 有界 LRU」做成调用方无感的装饰器",
            "kind": "open_source_core",
            "problem_context": "重复调用纯函数或慢 IO，希望缓存而不改调用方。",
            "constraints": ["参数可哈希", "typed 开关", "线程安全（内部锁）"],
            "key_insight": "用包装器把调用参数变成缓存键，命中直接返回；未命中执行并写入有界 LRU；maxsize=None 退化为无界字典。",
            "reasoning_path": [
                "缓存命中率取决于键的定义：参数 + typed 标记",
                "无界缓存会吃内存，因此用有界 LRU 驱逐",
                "装饰器保持函数签名（wraps）并暴露 cache_clear / cache_info",
            ],
            "rejected_alternatives": [{"alt": "调用方自行维护 dict", "reason": "重复的键构造与清理逻辑，容易泄漏内存"}],
            "core_mechanism": "functools._make_key 生成键；缓存字典 + 环形 LRU 结构；cache_info 记录 hits/misses。",
            "trade_offs": ["参数必须可哈希", "缓存不释放强引用", "跨进程不共享"],
            "evidence": ["https://docs.python.org/3/library/functools.html#functools.lru_cache"],
            "verified_by": "source_reading",
            "confidence": 0.95,
            "source_url": "https://github.com/python/cpython/blob/main/Lib/functools.py",
            "source_repo": "python/cpython",
            "license": "PSF-2.0",
            "novelty_type": "渐进式",
            "tags": ["python", "stdlib", "memoization"],
        },
        {
            "id": "idea-oss-functools-singledispatch",
            "title": "singledispatch：把运行时类型分派做成可注册的查找表",
            "kind": "open_source_core",
            "problem_context": "同一个函数要对多种类型有不同的实现，且类型集合可扩展。",
            "constraints": ["按第一个参数的运行时类型分派", "支持子类（MRO 逐级查找）", "保留默认实现"],
            "key_insight": "用装饰器把实现按类型注册进注册表，调用时按参数类型的 MRO 逐级查表，找不到就走默认实现。",
            "reasoning_path": [
                "if/elif 类型判断难扩展，且集中改函数",
                "把 dispatch 表独立出来，注册新类型不改旧代码",
                "按 MRO 查找能自动支持子类",
            ],
            "rejected_alternatives": [{"alt": "按类名查 dict", "reason": "不支持继承链，子类会落空"}],
            "core_mechanism": "dispatch(type) 查注册表，找不到沿 MRO 向上；register(cls) 装饰器写入注册表。",
            "trade_offs": ["分派规则隐式，调试成本高", "注册全局状态，测试需隔离"],
            "evidence": ["https://docs.python.org/3/library/functools.html#functools.singledispatch"],
            "verified_by": "source_reading",
            "confidence": 0.93,
            "source_url": "https://github.com/python/cpython/blob/main/Lib/functools.py",
            "source_repo": "python/cpython",
            "license": "PSF-2.0",
            "novelty_type": "渐进式",
            "tags": ["python", "stdlib", "dispatch"],
        },
        {
            "id": "idea-oss-requests-session-pool",
            "title": "requests.Session：用连接池把每个请求的建连成本摊掉",
            "kind": "open_source_core",
            "problem_context": "每次调用都新建 TCP/TLS 连接，延迟与握手成本高。",
            "constraints": ["按 host 复用连接", "默认连接池大小有限", "需要显式关闭"],
            "key_insight": "Session 持有 HTTPAdapter（urllib3 PoolManager），按 host 复用连接；默认连接池大小与重试策略集中管理。",
            "reasoning_path": [
                "每次 requests.get 都新建连接，复用率 0",
                "把连接池挂到会话对象上，跨请求复用",
                "连接数、重试集中在 HTTPAdapter，便于统一配置",
            ],
            "rejected_alternatives": [{"alt": "每个请求新建 session", "reason": "连接不复用，TLS 握手成本反复发生，还容易泄漏连接"}],
            "core_mechanism": "requests.Session -> HTTPAdapter -> urllib3 PoolManager，按 (scheme, host, port) 复用连接。",
            "trade_offs": ["长连接占用资源", "Session 非线程共享需注意", "忘记 close 会泄漏"],
            "evidence": ["https://requests.readthedocs.io/en/latest/user/advanced/#session-objects"],
            "verified_by": "source_reading",
            "confidence": 0.92,
            "source_url": "https://github.com/psf/requests/blob/main/requests/sessions.py",
            "source_repo": "psf/requests",
            "license": "Apache-2.0",
            "novelty_type": "渐进式",
            "tags": ["python", "http", "connection-pool"],
        },
        {
            "id": "idea-oss-flask-context-local",
            "title": "Flask 的 request/app 上下文：用局部栈实现隐式传参",
            "kind": "open_source_core",
            "problem_context": "视图函数需要访问当前请求 / 应用对象，逐层传参污染接口。",
            "constraints": ["并发请求互不串扰", "无请求时访问要报错", "可嵌套（app context 内嵌 request context）"],
            "key_insight": "把请求级状态放进 contextvar/local 栈，发请求时压栈、结束时释放；视图函数无需参数即可拿到当前 request。",
            "reasoning_path": [
                "全局变量在并发下会串扰",
                "每层显式传参噪音大",
                "用执行上下文绑定局部栈，配合请求生命周期压栈/弹栈",
            ],
            "rejected_alternatives": [{"alt": "全局 current_request 变量", "reason": "多线程 / 异步并发下互相覆盖"}],
            "core_mechanism": "contextvars.Local + LocalProxy：wsgi_app 压栈 request/app context，请求结束 pop。",
            "trade_offs": ["隐式依赖、可读性下降", "测试需构造 app / request 上下文", "异步场景要正确传播上下文"],
            "evidence": ["https://flask.palletsprojects.com/en/latest/reqcontext/"],
            "verified_by": "source_reading",
            "confidence": 0.92,
            "source_url": "https://github.com/pallets/flask/blob/main/src/flask/globals.py",
            "source_repo": "pallets/flask",
            "license": "BSD-3-Clause",
            "novelty_type": "渐进式",
            "tags": ["python", "web", "contextvar"],
        },
        {
            "id": "idea-oss-pytest-assertion-rewrite",
            "title": "pytest 断言重写：导入期改写 assert，保留语义还能解释失败",
            "kind": "open_source_core",
            "problem_context": "原生 assert 在失败时只给一行表达式，无法看出子表达式的值；-O 还会剥离 assert。",
            "constraints": ["不能改变断言语义", "只改写测试模块", "改写结果要缓存"],
            "key_insight": "导入模块时用 AST 改写把 assert 表达式拆出子表达式值，生成带自解释信息的失败消息，同时保留原表达式的求值语义。",
            "reasoning_path": [
                "原生 assert 信息太少，直接 print 又要改业务代码",
                "解析 phase 用 AST 改写断言表达式",
                "把子表达式绑定到临时变量，失败时格式化",
                "改写结果写入 pyc，之后复用",
            ],
            "rejected_alternatives": [{"alt": "try/except 包 assert 手写日志", "reason": "侵入业务代码，且要手工维护"}],
            "core_mechanism": "rewrite_asserts 解析 AST，递归拆分 assert，生成比较 / 布尔子表达式结果并抛出 AssertionError。",
            "trade_offs": ["导入期开销", "改写与 .pyc 缓存管理复杂", "只对顶层 assert 生效"],
            "evidence": ["https://docs.pytest.org/en/stable/how-to/assert.html"],
            "verified_by": "source_reading",
            "confidence": 0.9,
            "source_url": "https://github.com/pytest-dev/pytest/blob/main/src/_pytest/assertion/rewrite.py",
            "source_repo": "pytest-dev/pytest",
            "license": "MIT",
            "novelty_type": "渐进式",
            "tags": ["python", "testing", "ast"],
        },
    ]


def seed_all(store, replace: bool = True) -> dict:
    counts = {"codes": 0, "ideas": 0}
    for record in code_seeds():
        store.add_code(record, replace=replace)
        counts["codes"] += 1
    for record in idea_seeds():
        store.add_idea(record, replace=replace)
        counts["ideas"] += 1
    return counts
