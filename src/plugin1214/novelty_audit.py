# -*- coding: utf-8 -*-
"""A10' 的新颖度指标相关性检查。

人工确认取消后，用 LLM judge novelty 作为参考，和词面唯一性代理算 Spearman 相关。
这只是指标校准，不是人工标注；相关性低时按方案降级：LLM judge 主评，词面代理只做初筛。
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

from .innovation_audit import bigrams, jaccard


def _ranks(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg_rank = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        i = j + 1
    return ranks


def spearman(x, y):
    n = len(x)
    if n < 2:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / n, sum(ry) / n
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return (num / den) if den else None


def run(exp_dir) -> dict:
    exp_dir = Path(exp_dir)
    judge_file = exp_dir / "innovation_llm_judge.json"
    if not judge_file.exists():
        raise SystemExit("缺少 innovation_llm_judge.json，先运行 enhancer_experiment {suite:\"judge\"}")
    judge = json.loads(judge_file.read_text(encoding="utf-8"))
    items = []
    for r in judge.get("rounds", []):
        for arm, info in r.get("arms", {}).items():
            scores = info.get("scores", [])
            sets = [bigrams(s.get("idea", "")) for s in scores]
            for i, s in enumerate(scores):
                others = [sets[j] for j in range(len(scores)) if j != i]
                max_sim = max((jaccard(sets[i], o) for o in others), default=0.0)
                items.append({
                    "round": r.get("round"), "arm": arm, "idea_index": i + 1,
                    "novelty": s.get("novelty"), "usefulness": s.get("usefulness"),
                    "word_uniqueness": round(1 - max_sim, 4),
                    "idea": str(s.get("idea", ""))[:140],
                })
    xs = [it["novelty"] for it in items if isinstance(it.get("novelty"), (int, float))]
    ys = [it["word_uniqueness"] for it in items if isinstance(it.get("novelty"), (int, float))]
    rho = spearman(xs, ys)
    decision = ("word_proxy_low_correlation_use_llm_judge"
                if rho is not None and abs(rho) < 0.3
                else "word_proxy_usable_as_prefilter")
    out = {
        "ts": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "n": len(xs),
        "spearman": round(rho, 4) if rho is not None else None,
        "decision": decision,
        "note": "人工确认取消；参照为 LLM judge novelty（不是人工标注）；词面代理 = 1 - 同组最大 bigram 相似度",
        "items": items,
    }
    path = exp_dir / "innovation_novelty_corr.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"n": out["n"], "spearman": out["spearman"], "decision": decision, "report": str(path)}
