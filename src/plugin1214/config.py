# -*- coding: utf-8 -*-
"""B-04 默认配置（v1.2 §5）+ 深合并 + placeholder 清单。"""
from __future__ import annotations

import copy
import json
from pathlib import Path

DEFAULT_CONFIG: dict = {
    "plugin": {
        "name": "dsh-plugin-1214-enhancer",
        "target_model": "deepseek-flash",
        "profile": "full",
    },
    "model_detector": {
        "model_version": "1214",
        "unknown_policy": "warn_only",
        "unknown_alert_threshold": 5,
    },
    "cost_governor": {
        "ledger_path": "data/cost_ledger.jsonl",
        "schema_version": 3,
        "version_isolation": {
            "aggregate_by": "model_version",
            "unknown_excluded": True,
        },
        "execution_mode": {
            "long_horizon": "single_chain_longrun",
            "repo": "request_level_parallel_only_at_tier2",
        },
        "tier_limits": {
            "tier0": {"chains": 1, "effort": "low", "verifier": "bucket", "retries": 0},
            "tier1": {"chains": 1, "effort": "high", "self_critique": True, "verifier": "full", "retries": 1},
            "tier2": {"chains_max": 3, "allow": ["repo_non_longrun", "innovation_bucket"], "retries": 1},
        },
        "max_escalation_retries": 1,
        "time_shift": {"enabled": "auto", "tasks": [
            "evolution", "experience_compact", "summary", "non_interactive_rerun", "offline_eval"
        ]},
        "prefix_cache": {
            "enabled": "auto",
            "require_deterministic_context": True,
            "ci_regression": True,
        },
        "budget": {
            "per_request_tokens": None,
            "per_day_tokens": None,
            "per_day_requests": None,
            "innovation_share": None,
            "degrade_ladder": [
                {"at": 0.80, "max_tier": 1},
                {"at": 0.90, "disable": ["thought_extension", "evolution_engine"]},
                {"at": 0.95, "max_tier": 1, "draft_chains": 1},
                {"at": 1.00, "max_tier": 0},
            ],
        },
        "adaptive_chains": {
            "lambda_cost_quality": None,
            "min_samples_per_bucket": 30,
        },
    },
    "quality": {
        "buckets": ["code", "repo", "fact", "long_horizon", "conversation", "unknown"],
        "default_bucket": "unknown",
        "verifier_calibration": {"sample_rate": 0.02, "min_per_bucket_per_week": 30, "max_fp_rate": 0.05},
        "conversation_scoring": {"raters": 2, "scale": 5, "items": ["relevance", "presence", "novelty", "no_template"]},
        "confidence": {"source": ["structured", "rubric3"], "calibration": "ece", "cold_start": "verifier_only", "ece_target": None},
    },
    "read_only_branch": {
        "modes": ["intra_request_parallel", "prehook", "side_agent"],
        "tools_whitelist": ["search", "read_url", "read_file", "read_data"],
        "prehook_blocking_seconds": 8,
        "side_agent_timeout_seconds": 15,
        "side_agent_threshold_kb": 250,
        "model": "same_family_low_effort",
        "injection_position": "after_cache_boundary",
        "untrusted_content": True,
    },
    "cua": {"enabled": False, "task_gate": True},
    "innovation": {
        "enabled": True,
        "tier_only": 2,
        "budget_share": None,
        "max_variants_per_task": 20,
        "max_variant_seconds": 60,
        "max_compute_minutes_per_task": 20,
        "divergence_floor_quality": True,
    },
}

PLACEHOLDER_PATHS = (
    "cost_governor.budget.per_request_tokens",
    "cost_governor.budget.per_day_tokens",
    "cost_governor.budget.per_day_requests",
    "cost_governor.budget.innovation_share",
    "cost_governor.adaptive_chains.lambda_cost_quality",
    "quality.verifier_calibration.max_fp_rate",
    "innovation.budget_share",
    "quality.confidence.ece_target",
)


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


class Config:
    def __init__(self, raw: dict):
        self.raw = raw

    def get(self, dotted: str, default=None):
        node = self.raw
        for part in dotted.split("."):
            if isinstance(node, dict) and part in node:
                node = node[part]
            else:
                return default
        return node

    def placeholder_values(self) -> dict:
        return {p: self.get(p) for p in PLACEHOLDER_PATHS}


def default_config() -> Config:
    return Config(copy.deepcopy(DEFAULT_CONFIG))


def load_config(path=None) -> Config:
    if not path:
        return default_config()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Config(_deep_merge(DEFAULT_CONFIG, data))
