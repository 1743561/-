# -*- coding: utf-8 -*-
"""F-02 ~ F-06：只读支流（A/B/C）、注入块、超时 fallback、采纳统计。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .gate import ToolSpec

BRANCH_MODES = ("intra_request_parallel", "prehook", "side_agent")
TOOL_WHITELIST = {"search", "read_url", "read_file", "read_data"}
INJECTION_POSITION = "after_cache_boundary"


@dataclass(frozen=True)
class BranchModeSpec:
    mode: str
    blocking: bool
    timeout_seconds: float
    threshold_kb: int | None = None


def mode_spec(mode: str, prehook_seconds: float = 8.0, side_agent_seconds: float = 15.0,
              threshold_kb: int = 250) -> BranchModeSpec:
    if mode == "prehook":
        return BranchModeSpec(mode, True, prehook_seconds)
    if mode == "side_agent":
        return BranchModeSpec(mode, False, side_agent_seconds, threshold_kb)
    if mode == "intra_request_parallel":
        return BranchModeSpec(mode, False, 0.0)
    raise ValueError(f"未知 branch mode: {mode}")


def needs_side_agent(content_kb: float, depth: int, threshold_kb: int = 250) -> bool:
    return content_kb > threshold_kb or depth > 2


def branch_tool_allowed(tool: ToolSpec) -> bool:
    """只读白名单 + 无写 + 无副作用 + 非 CUA。"""
    return (
        tool.name in TOOL_WHITELIST
        and tool.read_only
        and not tool.side_effects
        and not tool.cua
    )


def build_branch_block(branch_id: str, data: Any, source: str, *,
                       fetched_at: str | None = None, stale: bool = False,
                       mode: str | None = None) -> dict:
    if not branch_id:
        raise ValueError("branch_id 必填")
    return {
        "id": branch_id,
        "kind": "read_only_branch_data",
        "untrusted": True,
        "source": source,
        "fetched_at": fetched_at,
        "stale": bool(stale),
        "mode": mode,
        "data": data,
    }


def place_injection(prefix_messages: list, block: dict, position: str = INJECTION_POSITION) -> list:
    """把支流块放到缓存边界之后；绝不允许写进 system prompt。"""
    if position != INJECTION_POSITION:
        raise ValueError("支流注入只允许放在缓存边界之后")
    if not block.get("untrusted"):
        raise ValueError("支流块必须标 untrusted")
    return [*prefix_messages, {"role": "data", "untrusted": True, "block": block}]


def prehook_result(timed_out: bool, data=None, last_value=None) -> dict:
    """B 前置支流超时 fallback：上次值（stale）或明确报缺，主链继续但须声明。"""
    if not timed_out:
        return {"status": "ok", "value": data, "stale": False}
    if last_value is not None:
        return {"status": "timeout_stale", "value": last_value, "stale": True}
    return {"status": "timeout_missing", "value": None, "stale": True}


def side_agent_result(timed_out: bool, summary=None) -> dict:
    if timed_out:
        return {"status": "timeout", "value": None}
    return {"status": "ok", "value": summary}


@dataclass
class BranchRecord:
    branch_id: str
    mode: str
    tokens: int = 0
    compute_ms: int = 0
    adopted: bool = False
    bucket: str = "unknown"


class BranchStats:
    def __init__(self):
        self.records: list[BranchRecord] = []

    def add(self, record: BranchRecord) -> None:
        if record.mode not in BRANCH_MODES:
            raise ValueError(f"未知 mode: {record.mode}")
        self.records.append(record)

    def adoption_rate(self) -> float | None:
        if not self.records:
            return None
        return sum(1 for r in self.records if r.adopted) / len(self.records)

    def cost_per_adopted(self) -> float | None:
        adopted = [r for r in self.records if r.adopted]
        if not adopted:
            return None
        total = sum(r.compute_ms for r in self.records) + sum(r.tokens for r in self.records)
        return total / len(adopted)

    def by_bucket(self) -> dict:
        out: dict[str, dict] = {}
        for r in self.records:
            d = out.setdefault(r.bucket, {"calls": 0, "adopted": 0, "tokens": 0, "compute_ms": 0})
            d["calls"] += 1
            d["adopted"] += 1 if r.adopted else 0
            d["tokens"] += r.tokens
            d["compute_ms"] += r.compute_ms
        return out


def adoption_can_be_closed(records: list[BranchRecord], threshold: float) -> bool:
    """A8：采纳率低于阈值时可关闭（需要先有足够样本）。"""
    if not records:
        return False
    rate = sum(1 for r in records if r.adopted) / len(records)
    return rate < threshold
