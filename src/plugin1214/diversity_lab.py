# -*- coding: utf-8 -*-
"""隔离多样性实验分析：Vendi Score / 父组合覆盖率 / 机制轴覆盖率。"""
from __future__ import annotations

import datetime as _dt
import json
import math
import re
from pathlib import Path

import numpy as np

AXES = {
    "storage": ["文件", "sqlite", "lmdb", "数据库", "json", "mmap", "目录", "对象", "缓存"],
    "invalidation": ["ttl", "lru", "etag", "失效", "过期", "版本", "校验", "哈希", "purge"],
    "concurrency": ["锁", "wal", "事务", "并发", "原子", "rename", "replace", "单写", "多读", "flock"],
    "safety": ["untrusted", "branch_block", "来源", "source", "stale", "fetched_at", "注入", "安全", "只读"],
}


def _clean(text):
    return re.sub(r"\[parents:[^\]]*\]", "", str(text or ""), flags=re.I)


def _bigrams(text):
    t = re.sub(r"\s+", "", _clean(text))
    return {t[i:i + 2] for i in range(len(t) - 1)}


def _cosine(a, b):
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / math.sqrt(len(a) * len(b))


def vendi_score(candidates):
    n = len(candidates)
    if n < 2:
        return 1.0
    sets = [_bigrams(c) for c in candidates]
    sim = np.ones((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            v = _cosine(sets[i], sets[j])
            sim[i, j] = sim[j, i] = v
    vals = np.linalg.eigvalsh(sim)
    vals = np.clip(vals, 0.0, None)
    total = float(vals.sum())
    if total <= 0:
        return 1.0
    p = vals / total
    p = p[p > 0]
    return float(math.exp(-float(np.sum(p * np.log(p)))))


def _parents(text):
    m = re.search(r"\[parents:\s*([^\]]+)\]", text or "", re.I)
    if not m:
        return []
    return list(dict.fromkeys(re.findall(r"code-[A-Za-z0-9_-]+", m.group(1))))


def _axes(text):
    t = (text or "").lower()
    return {k for k, words in AXES.items() if any(w in t for w in words)}


def _metrics(cands):
    pairs = set()
    multi = 0
    axes = set()
    for c in cands:
        ps = _parents(c)
        if len(ps) >= 2:
            multi += 1
            pairs.add("+".join(sorted(ps)))
        axes |= _axes(c)
    return {
        "n": len(cands),
        "vendi": round(vendi_score(cands), 4),
        "unique_parent_pairs": len(pairs),
        "multi_parent_candidates": multi,
        "axes_covered": sorted(axes),
        "axis_coverage": len(axes),
    }


def run(exp_dir) -> dict:
    exp_dir = Path(exp_dir)
    files = sorted(exp_dir.glob("exp-diversity_lab-*.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        raise SystemExit("没有 exp-diversity_lab-*.json，先运行 enhancer_experiment {suite:\"diversity_lab\", rounds:5}")
    report = json.loads(files[-1].read_text(encoding="utf-8"))
    lab = report.get("diversity_lab") or {}
    rounds = []
    for r in lab.get("rounds", []):
        b = _metrics(r.get("baseline", {}).get("candidates", []))
        i = _metrics(r.get("improved", {}).get("candidates", []))
        rounds.append({"round": r.get("round"), "baseline": b, "improved": i})
    if not rounds:
        raise SystemExit("experiment has no rounds")
    def avg(side, key):
        return round(sum(r[side][key] for r in rounds) / len(rounds), 4)
    summary = {
        "ts": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "source": str(files[-1]),
        "rounds": len(rounds),
        "library_unchanged": lab.get("library_unchanged"),
        "library_sha256_before": lab.get("library_sha256_before"),
        "library_sha256_after": lab.get("library_sha256_after"),
        "mean": {
            side: {k: avg(side, k) for k in ("vendi", "unique_parent_pairs", "multi_parent_candidates", "axis_coverage")}
            for side in ("baseline", "improved")
        },
        "per_round": rounds,
    }
    bm, im = summary["mean"]["baseline"], summary["mean"]["improved"]
    vendi_win = im["vendi"] > bm["vendi"]
    pair_win = im["unique_parent_pairs"] >= bm["unique_parent_pairs"]
    axis_win = im["axis_coverage"] >= bm["axis_coverage"]
    summary["verdict"] = {
        "vendi_improved": vendi_win,
        "parent_pairs_not_worse": pair_win,
        "axes_not_worse": axis_win,
        "direction": "right" if (vendi_win and pair_win and axis_win) else ("partly_right" if (vendi_win or pair_win) else "wrong"),
    }
    out = exp_dir / "diversity_lab_summary.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    summary["summary_file"] = str(out)
    return summary
