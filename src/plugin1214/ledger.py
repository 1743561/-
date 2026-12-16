# -*- coding: utf-8 -*-
"""B-02/B-03 成本账本 v3：全字段 CostRecord + JSONL 读写 + 版本隔离聚合。"""
from __future__ import annotations

import datetime as _dt
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .safety import assert_workspace_write, assert_not_fish

MODEL_VERSIONS = {"1214", "unknown"}
TIME_SLOTS = {"peak", "offpeak", "unknown"}
EXECUTION_MODES = {
    "single_chain",
    "request_level_parallel",
    "intra_request_tool_parallel",
    "single_chain_longrun",
}
BUCKETS = {"code", "repo", "fact", "long_horizon", "conversation", "unknown"}
ESCALATION_REASONS = {"verify_failed", "low_confidence", "human_review", "none"}
FROZEN_VERSIONS: set[str] = set()

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEDGER = PACKAGE_ROOT / "data" / "cost_ledger.jsonl"


@dataclass
class CostRecord:
    req_id: str
    ts: str = ""
    time_slot: str = "unknown"
    model_version: str = "unknown"
    model_route: str = ""
    profile: str = "full"
    execution_mode: str = "single_chain"
    tier: int = 0
    escalation_reason: str = "none"
    task_bucket: str = "unknown"
    session_id: str = ""
    turn: int = 0
    task_bucket_source: str = ""
    subagent_session: bool = False
    input_tokens: int = 0
    output_tokens: int = 0
    cache_hit_tokens: int = 0
    tool_calls: int = 0
    parallel_tool_calls: int = 0
    sandbox_seconds: float = 0.0
    compute_ms: int = 0
    per_chain_cost: dict = field(default_factory=dict)
    marginal_gain: dict = field(default_factory=dict)
    branch: list = field(default_factory=list)
    verify: dict = field(default_factory=dict)
    quality_score: float = 0.0
    confidence_raw: float | None = None
    confidence_calibrated: float | None = None
    human_reviewed: bool = False
    early_stop_reason: str = ""
    estimate_error: float = 0.0
    degrade_events: list = field(default_factory=list)
    innovation: dict | None = None
    schema_version: int = 3

    def __post_init__(self):
        if not self.ts:
            self.ts = _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")

    def validate(self) -> None:
        if not self.req_id:
            raise ValueError("req_id 必填")
        if self.model_version not in MODEL_VERSIONS:
            raise ValueError(f"model_version 非法: {self.model_version}")
        if self.time_slot not in TIME_SLOTS:
            raise ValueError(f"time_slot 非法: {self.time_slot}")
        if self.execution_mode not in EXECUTION_MODES:
            raise ValueError(f"execution_mode 非法: {self.execution_mode}")
        if self.task_bucket not in BUCKETS:
            raise ValueError(f"task_bucket 非法: {self.task_bucket}")
        if self.tier not in (0, 1, 2):
            raise ValueError(f"tier 非法: {self.tier}")
        if self.escalation_reason not in ESCALATION_REASONS:
            raise ValueError(f"escalation_reason 非法: {self.escalation_reason}")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "CostRecord":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})


class CostLedger:
    def __init__(self, path=None):
        self.path = Path(path).resolve() if path else DEFAULT_LEDGER.resolve()
        assert_not_fish(self.path)
        assert_workspace_write(self.path)

    def append(self, record: CostRecord | dict) -> CostRecord:
        rec = record if isinstance(record, CostRecord) else CostRecord.from_dict(record)
        rec.validate()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec.to_dict(), ensure_ascii=False) + "\n")
        return rec

    def read_all(self) -> list[CostRecord]:
        if not self.path.exists():
            return []
        out = []
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    out.append(CostRecord.from_dict(json.loads(line)))
        return out

    @staticmethod
    def policy_update_allowed(model_version: str) -> bool:
        """只有同版本、非 frozen、非 unknown 的数据能驱动策略更新。"""
        return model_version in MODEL_VERSIONS and model_version != "unknown" and model_version not in FROZEN_VERSIONS

    def aggregate(self, model_version: str | None = None, exclude_unknown: bool = True) -> dict:
        """版本隔离聚合：默认按版本分组、排除 unknown。"""
        records = self.read_all()
        groups: dict[str, list[CostRecord]] = {}
        for r in records:
            if exclude_unknown and r.model_version == "unknown" and model_version is None:
                continue
            if model_version is not None and r.model_version != model_version:
                continue
            groups.setdefault(r.model_version, []).append(r)
        return {
            version: {
                "requests": len(items),
                "input_tokens": sum(r.input_tokens for r in items),
                "output_tokens": sum(r.output_tokens for r in items),
                "cache_hit_tokens": sum(r.cache_hit_tokens for r in items),
                "compute_ms": sum(r.compute_ms for r in items),
                "by_tier": _count(r.tier for r in items),
                "by_bucket": _count(r.task_bucket for r in items),
                "policy_update_allowed": self.policy_update_allowed(version),
            }
            for version, items in groups.items()
        }

    def stats(self) -> dict:
        records = self.read_all()
        return {
            "path": str(self.path),
            "records": len(records),
            "by_model_version": _count(r.model_version for r in records),
            "by_time_slot": _count(r.time_slot for r in records),
        }


def _count(values) -> dict:
    out: dict[Any, int] = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return out
