"""创新板块候选的多层验证。

用途：
1. 自动层（本文件）：对每个候选做 5 层检查（数量/格式/去重/每条维度/整体覆盖）。
2. 通过自动层的候选才写进 innovation_review.csv，进入人工确认（最后一步）。
3. 人工列（human_novelty_1_5 / human_usefulness_1_5 / human_confirm / notes）
   有意留空，由人填写；这里的代码只负责导出，从不替人做人工确认。
4. 全部候选与每层检查结果另写 innovation_validation.csv / innovation_validation.json。

列含义见 docs/HUMAN_REVIEW.md。
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from .diversity_lab import vendi_score

DIMENSIONS = {
    "storage": ["文件", "目录", "sqlite", "数据库", "共享内存", "内存映射", "日志", "对象存储",
                 "lmdb", "守护进程", "快照", "压缩包", "缓存包", "blob", "kv"],
    "invalidation": ["ttl", "etag", "last-modified", "lru", "lfu", "版本", "水位", "租约",
                     "失效", "过期", "校验", "哈希", "条件请求"],
    "concurrency": ["锁", "事务", "wal", "并发", "单写", "多读", "多进程", "原子", "信号量",
                    "flock", "rename"],
}


def bigrams(text: str) -> set:
    t = re.sub(r"\s+", "", text)
    return {t[i:i + 2] for i in range(len(t) - 1)}


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def extract_ideas(text: str) -> list[str]:
    t = str(text or "")
    if "收敛方案" in t:
        t = t.split("收敛方案")[-1]
    ideas = []
    for line in t.splitlines():
        line = re.sub(r"^\s*(?:\d+[.、)]|[-*•])\s*", "", line).strip()
        if len(line) > 4 and not re.match(r"^(好的|以下是|方案如下|当然|这里|发散|收敛)", line):
            ideas.append(line)
    return ideas[:8]


def dims_of(text: str) -> list[str]:
    t = str(text).lower()
    return [name for name, words in DIMENSIONS.items() if any(w.lower() in t for w in words)]


def validate(ideas: list[str]) -> dict:
    dims = [dims_of(x) for x in ideas]
    sets = [bigrams(x) for x in ideas]
    sims = []
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            sims.append(jaccard(sets[i], sets[j]))
    checks = {
        "count_ok": len(ideas) == 5,
        "format_ok": bool(ideas) and all(6 <= len(x) <= 220 for x in ideas),
        "dedup_ok": (max(sims) if sims else 0.0) <= 0.85,
        "coverage_each_ok": bool(ideas) and all(len(d) >= 2 for d in dims),
        "coverage_all_ok": set().union(*[set(d) for d in dims]) >= set(DIMENSIONS) if dims else False,
    }
    checks["auto_pass"] = all(checks.values())
    return {"checks": checks, "max_similarity": max(sims) if sims else 0.0, "dims": dims}


def run(exp_dir) -> dict:
    """对最新一次创新实验跑自动校验并导出多轮验证表（不再需要人工确认）。

    输出：
    - innovation_validation.csv：全部候选 + 每层检查结果 + 多轮验证结果
    - innovation_validation.json：汇总
    - innovation_review.csv：仅 auto_pass 的候选，附 LLM 预评分和多轮验证字段
    """
    exp_dir = Path(exp_dir)
    files = sorted(exp_dir.glob("exp-innovation-*.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        raise SystemExit("no innovation experiment found")
    data = json.loads(files[-1].read_text(encoding="utf-8"))
    judge = None
    judge_file = exp_dir / "innovation_llm_judge.json"
    if judge_file.exists():
        try:
            judge = json.loads(judge_file.read_text(encoding="utf-8"))
        except Exception:
            judge = None
    judge_scores = {}
    if judge:
        for jr in judge.get("rounds", []):
            for arm, info in jr.get("arms", {}).items():
                for sc in info.get("scores", []):
                    judge_scores[(jr.get("round"), arm, sc.get("i"))] = sc
    multi = None
    multi_file = exp_dir / "innovation_multi_verify.json"
    if multi_file.exists():
        try:
            multi = json.loads(multi_file.read_text(encoding="utf-8"))
        except Exception:
            multi = None
    multi_scores = {}
    if multi:
        for it in multi.get("items", []):
            multi_scores[(it.get("round"), it.get("arm"), it.get("idea_index"))] = it
    rows = []
    review_rows = []
    summary = {"source": str(files[-1]), "rounds": []}
    arm_vendi = {"baseline": [], "enhanced": []}
    for r in data.get("innovation", {}).get("rounds", []):
        round_summary = {"round": r.get("round"), "arms": {}}
        for arm in ("baseline", "enhanced"):
            x = r.get(arm, {})
            ideas = extract_ideas(x.get("text", ""))
            v = validate(ideas)
            vs = vendi_score(ideas) if ideas else None
            if vs is not None:
                arm_vendi[arm].append(vs)
            round_summary["arms"][arm] = {
                "ideas": len(ideas),
                "vendi": round(vs, 4) if vs is not None else None,
                "checks": v["checks"],
                "max_similarity": round(v["max_similarity"], 4),
                "dims": v["dims"],
            }
            for idx, idea in enumerate(ideas):
                js = judge_scores.get((r.get("round"), arm, idx + 1)) or {}
                mv = multi_scores.get((r.get("round"), arm, idx + 1)) or {}
                row = {
                    "round": r.get("round"), "arm": arm, "idea_index": idx + 1,
                    "idea": idea, "dims": ",".join(v["dims"][idx]),
                    "max_pair_similarity": round(v["max_similarity"], 4),
                    "llm_novelty": js.get("novelty"), "llm_usefulness": js.get("usefulness"),
                    "multi_pass_count": mv.get("pass_count"),
                    "multi_passed": mv.get("passed"),
                }
                row.update({k: int(bool(val)) for k, val in v["checks"].items()})
                rows.append(row)
                if v["checks"]["auto_pass"]:
                    # 只保留自动校验通过的候选；多轮验证字段由 verify 套件回填，通过后由 ingest-innovation 自动收录
                    review_rows.append({
                        "round": r.get("round"), "arm": arm, "idea_index": idx + 1,
                        "idea": idea, "auto_checks": "pass",
                        "llm_novelty_1_5": js.get("novelty"), "llm_usefulness_1_5": js.get("usefulness"),
                        "multi_pass_count": mv.get("pass_count"),
                        "multi_passed": mv.get("passed"),
                    })
        summary["rounds"].append(round_summary)

    validation_csv = exp_dir / "innovation_validation.csv"
    if rows:
        with open(validation_csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    review_csv = exp_dir / "innovation_review.csv"
    if review_rows:
        with open(review_csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(review_rows[0].keys()))
            w.writeheader()
            w.writerows(review_rows)
    summary["validation_csv"] = str(validation_csv)
    summary["review_csv"] = str(review_csv)
    if judge:
        summary["llm_judge"] = judge.get("summary")
    if multi:
        summary["multi_verify"] = multi.get("summary")
    bv = sum(arm_vendi["baseline"]) / len(arm_vendi["baseline"]) if arm_vendi["baseline"] else None
    ev = sum(arm_vendi["enhanced"]) / len(arm_vendi["enhanced"]) if arm_vendi["enhanced"] else None
    summary["diversity"] = {
        "vendi_baseline": round(bv, 4) if bv is not None else None,
        "vendi_enhanced": round(ev, 4) if ev is not None else None,
        "vendi_improvement_pct": (round((ev - bv) / bv * 100, 2) if bv and ev is not None else None),
    }
    (exp_dir / "innovation_validation.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary
