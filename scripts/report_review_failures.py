#!/usr/bin/env python
"""Generate the failed-core-source list (curated five + code_review issues)."""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214 import harvest  # noqa: E402

SUIT = {
    "contract": "Python 库/SDK 的接口契约、业务不变量、测试夹具",
    "validation": "API 入参、配置 schema、数据导入校验",
    "safety": "LLM 网关、聊天机器人、Agent 工具的输入过滤与护栏",
    "retrieval": "本地知识库、RAG 索引、搜索工具",
    "routing": "多模型/Agent 路由器、成本预算控制",
    "evaluation": "LLM/RAG/Agent 评测、回归基准、指标库",
    "diversity": "多候选生成、测试集多样性、结构化采样",
    "cache": "本地缓存、离线知识库、工具结果缓存",
    "concurrency": "本地文件/数据库并发写入、桌面工具状态保存",
    "optimization": "Prompt/流程自动优化、评测驱动的迭代实验",
    "other": "通用 Python 工具或数据脚本",
}

CURATED = [
    ("icontract", "Parquery/icontract", "MIT",
     "design-by-contract 装饰器：前置/后置条件、不变量、可继承契约",
     "Python 库/SDK、内部服务接口、数据管道前置条件",
     "candidate：下载超时，未入库；syntax/relevance 仍 pending"),
    ("deal", "life4/deal", "MIT",
     "design-by-contract 装饰器 + static analysis / test generation",
     "Python 后端、CLI 工具、轻量契约与 Hypothesis 测试",
     "candidate：下载超时，未入库；syntax/relevance 仍 pending"),
    ("sqlite-utils", "simonw/sqlite-utils", "Apache-2.0",
     "SQLite 工具库，含 FTS5 搜索辅助模式",
     "本地知识库、数据 CLI、RAG 的 SQLite 检索存储",
     "已复筛：无硬 issue；missing_import:click 是环境依赖 info，todo_marker 是 info"),
    ("deepeval", "confident-ai/deepeval", "Apache-2.0",
     "LLM 评测框架，选的是 hallucination metric 实现",
     "RAG/问答/聊天机器人评测、模型回归与幻觉指标",
     "已复筛：无硬 issue；missing_import:deepeval 是仓库上下文/环境 info"),
    ("gepa", "gepa-ai/gepa", "MIT",
     "GEPA 反射式 prompt/code 优化引擎",
     "Prompt 优化、Agent/评测驱动的自动迭代实验",
     "已复筛：无硬 issue；missing_import:gepa、tqdm 是环境 info"),
]


def main():
    review = json.loads((ROOT / "data" / "code_review.json").read_text(encoding="utf-8"))
    conn = sqlite3.connect(str(ROOT / "data" / "library.db"))
    rows = conn.execute("SELECT id,title,purpose,source_repo,license,tags FROM code_records").fetchall()
    conn.close()
    meta = {r[0]: r for r in rows}
    fails = []
    for entry in review.get("issues", []):
        cid = entry["code_id"]
        title, purpose, repo, lic, tags = meta.get(cid, (cid, "", "", "", "[]"))[1:]
        try:
            taglist = json.loads(tags or "[]")
        except Exception:
            taglist = []
        cat = next((t for t in taglist if t in SUIT), None) or harvest.classify(f"{title} {purpose}", taglist)
        fails.append({
            "code_id": cid, "title": title, "purpose": purpose, "source_repo": repo,
            "license": lic, "category": cat, "suit": SUIT.get(cat, SUIT["other"]),
            "issues": entry.get("issues", []),
        })
    out = ROOT / "data" / "harvest" / "review_failures.json"
    out.write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "summary": review.get("summary", {}), "failures": fails,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 核心源复核清单（环境误报修正后）", "",
        "更新时间：%s（自动生成，见 `scripts/report_review_failures.py`）" % datetime.now().strftime("%Y-%m-%d %H:%M"),
        "复核规则：setuptools/distutils 白名单；本地包上下文识别；缺第三方依赖记 info 不算 issue；todo_marker 记 info。",
        "", "## 定向收集的 5 个核心源", "",
        "| 源 | 许可证 | 用途 | 适合项目工程 | 复核结论 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, repo, lic, purpose, suit, why in CURATED:
        lines.append(f"| [{name}](https://github.com/{repo}) | {lic} | {purpose} | {suit} | {why} |")
    lines += ["", "## 自动采集：当前硬 issue（%d 条）" % len(fails), "",
              "| 代码组 | 许可证 | 分类 | 适合项目工程 | 未通过原因 |",
              "| --- | --- | --- | --- | --- |"]
    for f in fails:
        title = str(f["title"]).replace("|", "/").replace("\n", " ")[:90]
        repo = f["source_repo"] or ""
        link = f"[{title}]({repo})" if repo.startswith("http") else title
        issues = "; ".join(f["issues"]).replace("|", "/")
        lines.append(f"| {link} | {f['license']} | {f['category']} | {f['suit']} | {issues} |")
    lines += ["", f"完整机器可读清单：`data/harvest/review_failures.json`。",
              "", "说明：旧版 92 条大多为环境假阴性，复筛后 with_issues=0，仍为 trust_level=unverified，需人工复核；缺失依赖等保留在 code_review.json 的 infos。", ""]
    (ROOT / "docs" / "FAILED_CORE_SOURCES.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"failures": len(fails), "report": str(ROOT / "docs" / "FAILED_CORE_SOURCES.md")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
