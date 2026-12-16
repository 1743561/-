# -*- coding: utf-8 -*-
"""把创新候选按「自动校验 + 多轮 LLM 验证」结果收录进思路库（不再等人工确认）。

流程：
1. innovation_validation.csv 通过 5 层自动校验；
2. enhancer_experiment {suite:"verify", rounds:3} 做多轮独立评分，通过多数票（novelty>=3、usefulness>=4）；
3. 这里只收录同时通过两层的候选；若候选带 [parents: code-a+code-b] 则按 reverse_derived 关联多个代码组。
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return v


def _parent_ids_from_idea(store, text):
    m = re.search(r"\[parents:\s*([^\]]+)\]", text or "", re.I)
    if not m:
        return []
    ids = re.findall(r"code-[A-Za-z0-9_-]+", m.group(1))
    out = []
    for cid in dict.fromkeys(ids):
        exists = store.conn.execute(
            "SELECT 1 FROM code_records WHERE id=?", (cid,)).fetchone()
        if exists:
            out.append(cid)
    return out


def collect(store, exp_dir, code_id: str | None = None) -> dict:
    exp_dir = Path(exp_dir)
    review_csv = exp_dir / "innovation_review.csv"
    verify_file = exp_dir / "innovation_multi_verify.json"
    if not review_csv.exists():
        raise SystemExit(f"缺少 {review_csv}，先运行 audit-innovation")
    if not verify_file.exists():
        raise SystemExit(f"缺少 {verify_file}，先运行 enhancer_experiment {{suite:\"verify\", rounds:3}}")
    rows = list(csv.DictReader(review_csv.open(encoding="utf-8-sig")))
    multi = json.loads(verify_file.read_text(encoding="utf-8"))
    scores = {
        (_int(it.get("round")), it.get("arm"), _int(it.get("idea_index"))): it
        for it in multi.get("items", [])
    }
    accepted_ids = []
    for r in rows:
        key = (_int(r.get("round")), r.get("arm"), _int(r.get("idea_index")))
        it = scores.get(key)
        if not it or not it.get("passed"):
            continue
        idea = (r.get("idea") or "").strip()
        if not idea:
            continue
        h = hashlib.sha1(idea.encode("utf-8")).hexdigest()[:10]
        iid = "idea-innov-" + h
        novelty = r.get("llm_novelty_1_5") or None
        usefulness = r.get("llm_usefulness_1_5") or None
        try:
            conf = float(usefulness) / 5 if usefulness else 0.5
        except ValueError:
            conf = 0.5
        parent_ids = [code_id] if code_id else _parent_ids_from_idea(store, idea)
        kind = "reverse_derived" if parent_ids else "manual"
        tags = ["innovation", "auto_accepted", "multi_verified"]
        if len(parent_ids) >= 2:
            tags.append("code_recombined")
        elif parent_ids:
            tags.append("code_derived")
        else:
            tags.append("offline-cache")
        idea_data = {
            "id": iid,
            "title": f"方案 R{r.get('round')}-{r.get('arm')}-{r.get('idea_index')}: {idea[:32]}",
            "kind": kind,
            "problem_context": "从代码库代码组重组生成的候选（创新实验）" if parent_ids else "创新实验生成候选",
            "constraints": ["5 条候选之一", "自动校验通过", "多轮验证通过"],
            "key_insight": idea,
            "reasoning_path": [
                f"来源：innovation suite（round {r.get('round')}, arm {r.get('arm')}）",
            ] + ([f"父代码组：{','.join(parent_ids)}"] if parent_ids else []),
            "core_mechanism": idea,
            "evidence": [
                f"auto_checks={r.get('auto_checks')}",
                f"llm_novelty={novelty}", f"llm_usefulness={usefulness}",
                f"multi_pass_count={it.get('pass_count')}",
            ] + ([f"parents={','.join(parent_ids)}"] if parent_ids else []),
            "verified_by": "auto_validation+llm_judge_multi",
            "confidence": conf,
            "model_version": "1214",
            "novelty_type": "渐进式",
            "tags": tags,
            "extra": {
                "round": r.get("round"), "arm": r.get("arm"),
                "idea_index": r.get("idea_index"),
                "llm_novelty_1_5": novelty, "llm_usefulness_1_5": usefulness,
                "multi_pass_count": it.get("pass_count"),
                "multi_scores": it.get("rounds"),
                "auto_accepted": True,
                "code_id": code_id,
                "parent_code_ids": parent_ids,
            },
        }
        if parent_ids:
            idea_data["code_ids"] = parent_ids
            idea_data["relation"] = "reverse_derived"
        store.add_idea(idea_data, replace=True)
        accepted_ids.append(iid)
    if code_id:
        # 只清理关联到该代码组、本次未通过的创新思路，不动其它代码组的收录
        linked_rows = store.conn.execute(
            "SELECT idea_id FROM idea_codes WHERE code_id=?", (code_id,)).fetchall()
        linked = [r["idea_id"] for r in linked_rows if r["idea_id"].startswith("idea-innov-")]
        for iid in linked:
            if iid not in accepted_ids:
                store.conn.execute("DELETE FROM ideas WHERE id=?", (iid,))
    store.conn.commit()
    return {"accepted": len(accepted_ids), "ids": accepted_ids, "code_id": code_id,
            "verify_rounds": multi.get("rounds"), "thresholds": multi.get("thresholds")}
