# -*- coding: utf-8 -*-
"""F-01：档位与执行形态策略。长程桶强制单链；多链只在 Tier 2 + 仓库级 / 创新桶。"""
from __future__ import annotations


def choose_execution(
    bucket: str,
    tier: int,
    *,
    is_innovation: bool = False,
    parallel_ready_tools: bool = False,
) -> str:
    """返回 execution_mode。"""
    if bucket == "long_horizon":
        return "single_chain_longrun"
    if is_innovation:
        return "request_level_parallel" if tier >= 2 else "single_chain"
    if tier >= 2 and bucket == "repo":
        return "request_level_parallel"
    if parallel_ready_tools:
        return "intra_request_tool_parallel"
    return "single_chain"


def multi_chain_allowed(bucket: str, tier: int, *, is_innovation: bool = False) -> bool:
    if bucket == "long_horizon":
        return False
    if tier < 2:
        return False
    return bucket == "repo" or is_innovation


def max_tier_for_budget(budget_ratio: float) -> int:
    """80% → 1，95% → 1，100% → 0；预算未知（None 或 0）按不限制处理。"""
    if budget_ratio is None:
        return 2
    if budget_ratio >= 1.0:
        return 0
    if budget_ratio >= 0.80:
        return 1
    return 2


def clamp_tier(tier: int, budget_ratio: float | None) -> int:
    return min(tier, max_tier_for_budget(budget_ratio))
