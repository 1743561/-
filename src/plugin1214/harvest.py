# -*- coding: utf-8 -*-
"""候选代码组池：分类、多轮校验、失败归档与周报。"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .atomic_io import write_json

TARGET_MIN = 100
TARGET_MAX = 300

CATEGORY_RULES = {
    "contract": ["contract", "invariant", "assert", "postcondition", "precondition", "契约", "不变量"],
    "validation": ["valid", "schema", "type", "check", "test", "验证", "校验"],
    "safety": ["security", "path", "allow", "injection", "secret", "redact", "安全", "注入", "脱敏"],
    "retrieval": ["search", "retriev", "fts", "index", "rank", "检索", "召回"],
    "routing": ["router", "routing", "effort", "budget", "route", "路由", "预算"],
    "evaluation": ["eval", "benchmark", "metric", "judge", "score", "评测", "评估"],
    "diversity": ["divers", "vendi", "novel", "recomb", "多样性", "重组"],
    "cache": ["cache", "ttl", "lru", "buffer", "缓存"],
    "concurrency": ["lock", "atomic", "concur", "thread", "transaction", "并发", "原子"],
    "optimization": ["optim", "refine", "gepa", "gradient", "反馈", "优化"],
}


def classify(text: str, tags=None) -> str:
    hay = (str(text or "") + " " + " ".join(tags or [])).lower()
    best, best_score = "other", 0
    for name, words in CATEGORY_RULES.items():
        score = sum(1 for w in words if w.lower() in hay)
        if score > best_score:
            best, best_score = name, score
    return best


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _harvest_dir(data_dir):
    p = Path(data_dir) / "harvest"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _load_jsonl(path):
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def _write_jsonl(path, rows):
    Path(path).write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
    )


def load_candidates(data_dir):
    return _load_jsonl(Path(_harvest_dir(data_dir)) / "candidates.jsonl")


def add_candidate(data_dir, data: dict) -> str:
    hdir = _harvest_dir(data_dir)
    path = hdir / "candidates.jsonl"
    rows = _load_jsonl(path)
    cid = str(data.get("id") or "cand-" + hashlib.sha1(
        str(data.get("url") or data.get("repo") or data.get("title") or _now()).encode("utf-8")
    ).hexdigest()[:10])
    rec = {
        "id": cid,
        "title": data.get("title") or data.get("repo") or cid,
        "repo": data.get("repo"),
        "url": data.get("url"),
        "license": data.get("license"),
        "category": data.get("category") or classify(data.get("title","")),
        "status": data.get("status") or "candidate",
        "checks": data.get("checks") or {"source": "pending", "license": "pending", "syntax": "pending", "relevance": "pending"},
        "reason": data.get("reason") or "",
        "created_at": _now(),
    }
    rows = [r for r in rows if r.get("id") != cid]
    rows.append(rec)
    _write_jsonl(path, rows)
    return cid


def check_candidate(cand: dict, store=None) -> dict:
    """Multi-round gate without network side effects."""
    checks = {"source": "pass" if cand.get("url") or cand.get("repo") else "fail",
              "license": "pass" if str(cand.get("license") or "").strip() else "fail",
              "syntax": "pending", "relevance": "pass" if cand.get("category") else "pending"}
    reasons = []
    content = cand.get("content")
    if content is not None and str(cand.get("url", "")).split("?")[0].lower().endswith(".py"):
        try:
            compile(content, "candidate.py", "exec")
            checks["syntax"] = "pass"
        except SyntaxError as e:
            checks["syntax"] = "fail"
            reasons.append(f"syntax_error:{e.msg} (line {e.lineno})")
    if store is not None and content:
        sha = hashlib.sha256(str(content).encode("utf-8")).hexdigest()
        try:
            if store.conn.execute("SELECT 1 FROM code_files WHERE sha256=?", (sha,)).fetchone():
                reasons.append("duplicate_content")
        except sqlite3.Error:
            pass
    if checks["source"] == "fail":
        reasons.append("missing_source")
    if checks["license"] == "fail":
        reasons.append("missing_license")
    return {"checks": checks, "reasons": reasons, "status": "rejected" if reasons else "candidate"}


def reject_candidate(data_dir, cid: str, reason: str) -> dict:
    hdir = _harvest_dir(data_dir)
    path = hdir / "candidates.jsonl"
    rows = _load_jsonl(path)
    found = None
    for r in rows:
        if r.get("id") == cid:
            r["status"] = "rejected"
            r["reason"] = str(reason)
            found = r
            break
    _write_jsonl(path, rows)
    if found:
        _write_jsonl(_harvest_dir(data_dir) / "rejections.jsonl", [{
            "id": cid, "reason": str(reason), "at": _now(),
            "title": found.get("title"), "url": found.get("url"),
        }])
    return found or {"id": cid, "status": "rejected", "reason": str(reason)}


def weekly_report(data_dir, db_path=None) -> dict:
    hdir = _harvest_dir(data_dir)
    candidates = _load_jsonl(hdir / "candidates.jsonl")
    rejections = _load_jsonl(hdir / "rejections.jsonl")
    by_category = {}
    by_status = {}
    for c in candidates:
        cat = c.get("category") or classify(c.get("title",""))
        by_category[cat] = by_category.get(cat, 0) + 1
        st = c.get("status", "candidate")
        by_status[st] = by_status.get(st, 0) + 1
    reasons = {}
    for r in rejections:
        key = str(r.get("reason", "unknown")).split(":")[0]
        reasons[key] = reasons.get(key, 0) + 1
    accepted_recent = 0
    accepted_by_category = {}
    trust_levels = {}
    if db_path and Path(db_path).exists():
        cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
        conn = sqlite3.connect(str(db_path))
        try:
            accepted_recent = conn.execute(
                "SELECT COUNT(*) FROM code_records WHERE created_at >= ?", (cutoff,)
            ).fetchone()[0]
            for title, purpose, tags_text in conn.execute(
                "SELECT title, purpose, tags FROM code_records WHERE created_at >= ?", (cutoff,)
            ):
                try:
                    tags = json.loads(tags_text or "[]")
                except Exception:
                    tags = []
                cat = next((t for t in tags if t in CATEGORY_RULES), None)
                if not cat:
                    cat = classify(f"{title or ''} {purpose or ''}", tags)
                accepted_by_category[cat] = accepted_by_category.get(cat, 0) + 1
            for trust, n in conn.execute(
                "SELECT trust_level, COUNT(*) FROM code_records GROUP BY trust_level"
            ):
                trust_levels[trust or "unknown"] = n
        except sqlite3.Error:
            accepted_recent = 0
        finally:
            conn.close()
    try:
        review_summary = json.loads(
            (Path(data_dir) / "code_review.json").read_text(encoding="utf-8")
        ).get("summary")
    except Exception:
        review_summary = None
    report = {
        "recorded_at": _now(), "target_min": TARGET_MIN, "target_max": TARGET_MAX,
        "accepted_last_7d": accepted_recent, "candidate_pool": len(candidates),
        "by_status": by_status, "by_category": by_category,
        "accepted_by_category": accepted_by_category,
        "failure_reasons": reasons, "recent_accepted": accepted_recent,
        "remaining_to_min": max(0, TARGET_MIN - accepted_recent),
        "target_met": accepted_recent >= TARGET_MIN,
        "trust_levels": trust_levels,
        "review_summary": review_summary,
    }
    write_json(hdir / "weekly_report.json", report)
    return report
