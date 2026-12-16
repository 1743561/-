# -*- coding: utf-8 -*-
"""H 组：创新板块。三层库、新奇性、发散预算、cutoff 分库、对齐度、预算上限。"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

LAYERS = ("L1", "L2", "L3")
STRICT_LAYER_RULES = {
    "L1": {"prompt_allowed": False, "sandbox_only": True, "requires_license": True},
    "L2": {"prompt_allowed": True, "sandbox_only": False, "requires_license": False},
    "L3": {"prompt_allowed": True, "sandbox_only": False, "requires_license": False},
}


def layer_of(source_kind: str) -> str:
    """把存储记录映射到 L1/L2/L3。"""
    mapping = {
        "code": "L1",
        "code_record": "L1",
        "atomic_unit": "L1",
        "pattern_annotation": "L2",
        "innovation_idea": "L2",
        "dead_end": "L2",
        "invariant": "L3",
        "verifier_template": "L3",
    }
    return mapping.get(source_kind, "L2")


def prompt_allowed(layer: str) -> bool:
    if layer not in LAYERS:
        raise ValueError(f"未知层: {layer}")
    return STRICT_LAYER_RULES[layer]["prompt_allowed"]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        raise ValueError("向量维度不一致或为空")
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


EMBEDDING_VALIDATED = False  # A10' 未验证前不改


def novelty_score(candidate_embedding, history_embeddings) -> float | None:
    """novelty = 1 - 最大余弦相似度；返回 None 表示需人工评审。"""
    if not candidate_embedding or not history_embeddings:
        return None
    max_sim = max(cosine_similarity(candidate_embedding, h) for h in history_embeddings)
    return 1.0 - max(-1.0, min(1.0, max_sim))


def needs_human_novelty_review(validated: bool = EMBEDDING_VALIDATED) -> bool:
    return not validated


@dataclass(frozen=True)
class DivergenceBudget:
    max_candidates: int = 3
    max_tokens: int | None = None
    max_compute_ms: int | None = None
    require_quality_floor: bool = True


def can_start_divergence(used_candidates: int, budget: DivergenceBudget) -> bool:
    return used_candidates < budget.max_candidates


def allow_novelty_pruning(is_innovation_bucket: bool) -> bool:
    """创新桶关闭的只是新奇性剪枝；正确性 / 验证失败硬门保留。"""
    return not is_innovation_bucket


SPLITS = ("dev", "holdout", "canary")


def assign_split(created_at: str, cutoff: str, *, canary: bool = False) -> str:
    if canary:
        return "canary"
    return "dev" if created_at < cutoff else "holdout"


def tuning_allowed(split: str) -> bool:
    return split == "dev"


@dataclass
class AlignmentRecord:
    task_id: str
    reference_points: list[str]
    candidate_points: list[str]
    score: float
    use: str = "routing_only"

    def __post_init__(self):
        if self.use != "routing_only":
            raise ValueError("决策链对齐度只允许用于路由/先验学习，不作创新 KPI")


def alignment_score(reference_points: list[str], candidate_points: list[str]) -> float:
    ref, cand = set(reference_points), set(candidate_points)
    if not ref and not cand:
        return 1.0
    union = ref | cand
    return len(ref & cand) / len(union) if union else 0.0


@dataclass
class InnovationBudgetTracker:
    max_compute_ms: int
    max_tokens: int
    max_variants: int
    used_compute_ms: int = 0
    used_tokens: int = 0
    variants: int = 0
    accepted: int = 0

    def can_spend(self, compute_ms: int = 0, tokens: int = 0, new_variants: int = 1) -> bool:
        return (
            self.used_compute_ms + compute_ms <= self.max_compute_ms
            and self.used_tokens + tokens <= self.max_tokens
            and self.variants + new_variants <= self.max_variants
        )

    def record(self, compute_ms: int = 0, tokens: int = 0, *, accepted: bool = False, variants: int = 1) -> None:
        self.used_compute_ms += compute_ms
        self.used_tokens += tokens
        self.variants += variants
        if accepted:
            self.accepted += 1

    def cost_per_accepted(self) -> float | None:
        if self.accepted == 0:
            return None
        return (self.used_compute_ms + self.used_tokens) / self.accepted
