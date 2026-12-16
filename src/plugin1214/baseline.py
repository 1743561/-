# -*- coding: utf-8 -*-
"""C-01 基线收集进度：账本 + 工作区会话穿刺样本，统计样本量与分桶配额。

口径（按 2026-12-16 建议）：500 条 = 500 个用户请求（按 session_id + turn 去重），
不是模型调用次数；同一请求的多步只算一个样本。
A6' 复核失败后按方案降级：fact 与 long_horizon 桶并入 unknown 默认桶（配额重定）。
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

REQUIRED_TOTAL = 500
DEFAULT_QUOTAS = {
    "code": 0.25,
    "repo": 0.15,
    "conversation": 0.20,
    "unknown": 0.40,
}


def _quantities(required: int, quotas: dict) -> dict:
    return {b: int(round(required * q)) for b, q in quotas.items()}


def collect(ledger_path, required: int = REQUIRED_TOTAL, quotas: dict | None = None) -> dict:
    path = Path(ledger_path)
    quotas = quotas or DEFAULT_QUOTAS
    rows = []
    if path.exists():
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    rows = [r for r in rows if r.get("model_version") == "1214"]

    # 建议：旧记录（分桶接入前）冻结，不计入分层基线；只统计有 task_bucket_source 的请求
    eligible = [
        r for r in rows
        if r.get("session_id") and r.get("task_bucket_source") not in (None, "", "legacy")
        and not r.get("subagent_session")
    ]
    legacy = len(rows) - len(eligible)
    # 用户请求 = (session_id, turn) 去重
    request_rows: dict[tuple, dict] = {}
    for r in eligible:
        sid = r.get("session_id")
        turn = r.get("turn")
        if turn is not None:
            request_rows.setdefault((sid, turn), r)
    # 会话穿刺样本（工作区 root session，按 session_id+turn 去重）；仅补 ledger 里没有的请求
    pierce_file = path.parent / "session_samples.jsonl"
    pierced = 0
    if pierce_file.exists():
        for line in pierce_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                s = json.loads(line)
            except Exception:
                continue
            key = (s.get("session_id"), s.get("turn"))
            if key[0] and key[1] is not None and key not in request_rows:
                request_rows[key] = s
                pierced += 1
    sample_rows = list(request_rows.values())
    buckets = Counter(
        "unknown" if (r.get("task_bucket") or "unknown") in ("fact", "long_horizon")
        else (r.get("task_bucket") or "unknown")
        for r in sample_rows
    )
    targets = _quantities(required, quotas)
    bucket_status = {}
    for b in sorted(set(buckets) | set(targets)):
        have = buckets.get(b, 0)
        target = targets.get(b, 0)
        bucket_status[b] = {"have": have, "target": target, "remaining": max(0, target - have)}
    total_input = sum(r.get("input_tokens", 0) for r in rows)
    total_cache = sum(r.get("cache_hit_tokens", 0) for r in rows)
    return {
        "ledger": str(path),
        "required": required,
        "collected": len(sample_rows),
        "model_calls": len(rows),
        "legacy_calls": legacy,
        "pierced_samples": pierced,
        "sample_sources": dict(Counter(
            "pierce" if r.get("source") == "session_pierce" else "ledger"
            for r in sample_rows
        )),
        "status": "ready" if len(sample_rows) >= required else "collecting",
        "remaining": max(0, required - len(sample_rows)),
        "buckets": bucket_status,
        "cache": {
            "records_with_cache": sum(1 for r in rows if (r.get("cache_hit_tokens") or 0) > 0),
            "input_tokens": total_input,
            "cache_hit_tokens": total_cache,
            "cache_ratio": (total_cache / total_input) if total_input else None,
        },
        "time_slots": dict(Counter(r.get("time_slot", "unknown") for r in rows)),
        "tiers": dict(Counter(r.get("tier", 0) for r in rows)),
        "avg_output_tokens": (sum(r.get("output_tokens", 0) for r in rows) / len(rows)) if rows else None,
    }
