# -*- coding: utf-8 -*-
"""E 组：分桶 + 验证器矩阵 + 校准 + 置信度 + 升档换轨。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

BUCKETS = ("code", "repo", "fact", "long_horizon", "conversation", "unknown")

_BUCKET_KEYWORDS = (
    ("repo", ("仓库", "整个项目", "多文件", "找 bug", "重构", "代码库", "repo")),
    ("long_horizon", ("长程", "多步", "长时间", "整个流程", "部署", "持续观察", "agent", "自动化任务")),
    ("code", ("函数", "报错", "堆栈", "单元测试", "pytest", "写一个脚本", "代码", "重构函数", "python", "实现")),
    ("fact", ("事实", "数据", "查一下", "是什么", "多少", "查询", "统计")),
    ("conversation", ("聊聊", "陪", "心情", "聊天", "闲聊", "情绪")),
)


@dataclass(frozen=True)
class BucketDecision:
    bucket: str
    reason: str


def classify_task(text: str) -> BucketDecision:
    t = (text or "").lower()
    for bucket, keywords in _BUCKET_KEYWORDS:
        for k in keywords:
            if k.lower() in t:
                return BucketDecision(bucket, k)
    return BucketDecision("unknown", "no_match")


VERIFIER_STRENGTH = {
    "code": "hardest",
    "repo": "hard",
    "fact": "medium",
    "long_horizon": "medium",
    "conversation": "soft",
    "unknown": "soft",
}


@dataclass
class VerifierResult:
    verifier_id: str
    passed: bool | None
    checks: list = field(default_factory=list)
    cost_tokens: int = 0
    cost_ms: int = 0
    strength: str = "unknown"


class Verifier:
    verifier_id = "base"
    bucket = "unknown"
    strength = "soft"

    def verify(self, artifact, context=None) -> VerifierResult:
        raise NotImplementedError


class CallableVerifier(Verifier):
    def __init__(self, verifier_id: str, bucket: str, fn: Callable, strength: str | None = None):
        self.verifier_id = verifier_id
        self.bucket = bucket
        self.fn = fn
        self.strength = strength or VERIFIER_STRENGTH.get(bucket, "soft")

    def verify(self, artifact, context=None) -> VerifierResult:
        out = self.fn(artifact, context or {})
        if isinstance(out, VerifierResult):
            return out
        if isinstance(out, dict):
            return VerifierResult(
                verifier_id=self.verifier_id,
                passed=out.get("passed"),
                checks=list(out.get("checks") or []),
                cost_tokens=int(out.get("cost_tokens", 0)),
                cost_ms=int(out.get("cost_ms", 0)),
                strength=self.strength,
            )
        return VerifierResult(self.verifier_id, bool(out), [], strength=self.strength)


@dataclass
class CalibrationRecord:
    bucket: str
    verifier_id: str
    true_positive: int = 0
    false_positive: int = 0
    false_negative: int = 0
    true_negative: int = 0

    @property
    def labeled(self) -> int:
        return self.true_positive + self.false_positive + self.false_negative + self.true_negative

    @property
    def fp_rate(self) -> float | None:
        denom = self.false_positive + self.true_negative
        return None if denom == 0 else self.false_positive / denom

    @property
    def fn_rate(self) -> float | None:
        denom = self.false_negative + self.true_positive
        return None if denom == 0 else self.false_negative / denom


class VerifierCalibrator:
    """人工标注集上统计验证器误报率 / 漏报率。"""

    def __init__(self):
        self.records: dict[tuple[str, str], CalibrationRecord] = {}

    def update(self, bucket: str, verifier_id: str, expected: bool, actual: bool | None) -> None:
        if actual is None:
            return
        key = (bucket, verifier_id)
        rec = self.records.setdefault(key, CalibrationRecord(bucket, verifier_id))
        if expected and actual:
            rec.true_positive += 1
        elif expected and not actual:
            rec.false_negative += 1
        elif not expected and actual:
            rec.false_positive += 1
        else:
            rec.true_negative += 1

    def stats(self, bucket: str, verifier_id: str) -> dict:
        rec = self.records.get((bucket, verifier_id))
        if not rec:
            return {"labeled": 0, "fp_rate": None, "fn_rate": None}
        return {
            "labeled": rec.labeled,
            "tp": rec.true_positive,
            "fp": rec.false_positive,
            "fn": rec.false_negative,
            "tn": rec.true_negative,
            "fp_rate": rec.fp_rate,
            "fn_rate": rec.fn_rate,
        }

    def exceeds_max_fp(self, bucket: str, verifier_id: str, max_fp: float = 0.05) -> bool:
        fp = self.stats(bucket, verifier_id)["fp_rate"]
        return fp is not None and fp > max_fp


RUBRIC_MAP = {"high": 0.85, "mid": 0.5, "low": 0.2}


def parse_confidence(structured=None, rubric=None) -> float | None:
    """结构化数值优先，其次 rubric 三档。"""
    if structured is not None:
        try:
            v = float(structured)
            if 0.0 <= v <= 1.0:
                return v
        except (TypeError, ValueError):
            pass
    if rubric is not None:
        return RUBRIC_MAP.get(str(rubric).strip().lower())
    return None


def compute_ece(pairs: list[tuple[float, bool]], n_bins: int = 5) -> float:
    """期望校准误差：每个置信度分箱的 |acc - conf| 加权求和。"""
    if not pairs:
        return 0.0
    bins = [[] for _ in range(n_bins)]
    for conf, correct in pairs:
        idx = min(n_bins - 1, max(0, int(conf * n_bins)))
        bins[idx].append((conf, bool(correct)))
    total = len(pairs)
    ece = 0.0
    for items in bins:
        if not items:
            continue
        avg_conf = sum(c for c, _ in items) / len(items)
        acc = sum(1 for _, ok in items if ok) / len(items)
        ece += (len(items) / total) * abs(acc - avg_conf)
    return ece


class ConfidenceCalibrator:
    def __init__(self, min_samples: int = 30, n_bins: int = 5):
        self.min_samples = min_samples
        self.n_bins = n_bins
        self._bin_mean: dict[int, float] = {}
        self._samples = 0
        self.ece: float | None = None

    @property
    def is_cold_start(self) -> bool:
        return self._samples < self.min_samples

    def fit(self, pairs: list[tuple[float, bool]]) -> bool:
        self._samples = len(pairs)
        if not pairs:
            self._bin_mean = {}
            self.ece = None
            return False
        self.ece = compute_ece(pairs, self.n_bins)
        buckets: dict[int, list[bool]] = {}
        for conf, correct in pairs:
            idx = min(self.n_bins - 1, max(0, int(conf * self.n_bins)))
            buckets.setdefault(idx, []).append(bool(correct))
        self._bin_mean = {i: sum(v) / len(v) for i, v in buckets.items()}
        return not self.is_cold_start

    def calibrate(self, raw: float) -> float:
        if self.is_cold_start or not self._bin_mean:
            return raw
        idx = min(self.n_bins - 1, max(0, int(raw * self.n_bins)))
        if idx in self._bin_mean:
            return self._bin_mean[idx]
        return raw


@dataclass(frozen=True)
class EscalationDecision:
    action: str  # stay / verify_first / escalate
    reason: str
    next_tier: int | None = None


def decide_escalation(
    tier: int,
    *,
    verify_failed: bool = False,
    confidence: float | None = None,
    confidence_threshold: float | None = None,
    cold_start: bool = False,
    human_review_flag: bool = False,
    retries_used: int = 0,
    max_retries: int = 1,
    budget_ok: bool = True,
) -> EscalationDecision:
    """升档换轨：验证失败 / 低置信 / 人审回流；重跑上限内才升档。"""
    urgent = verify_failed or human_review_flag
    if urgent:
        if budget_ok and tier < 2 and retries_used < max_retries:
            return EscalationDecision("escalate", "verify_failed", tier + 1)
        return EscalationDecision("stay", "exhausted")
    if confidence is not None and confidence_threshold is not None:
        if confidence < confidence_threshold:
            if cold_start:
                return EscalationDecision("verify_first", "low_confidence_cold_start")
            if budget_ok and tier < 2 and retries_used < max_retries:
                return EscalationDecision("escalate", "low_confidence", tier + 1)
            return EscalationDecision("stay", "exhausted")
    return EscalationDecision("stay", "ok")
