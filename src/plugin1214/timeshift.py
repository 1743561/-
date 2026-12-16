# -*- coding: utf-8 -*-
"""G 组：闲时时移。

闲时计费规则（2026-12 官方文档 / 第三方汇总）：
- 高峰：北京时间 周一至周五（不含法定节假日）09:00–12:00、14:00–18:00
- 闲时：其余时间，含周末与法定节假日全天
- 闲时价 = 高峰价的一半

注意：法定节假日表需要外部提供；默认 holidays 为空，调用方应传入当年节假日。
"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path
from dataclasses import dataclass
from enum import Enum

SHIFTABLE_TASKS = {
    "evolution",
    "experience_compact",
    "summary",
    "non_interactive_rerun",
    "offline_eval",
}


@dataclass(frozen=True)
class PeakRule:
    morning: tuple[str, str] = ("09:00", "12:00")
    afternoon: tuple[str, str] = ("14:00", "18:00")
    tz: str = "Asia/Shanghai"
    holidays: frozenset = frozenset()  # "YYYY-MM-DD"


PACKAGE_ROOT = Path(__file__).resolve().parents[2]


def load_holidays(path=None) -> frozenset:
    p = Path(path) if path else PACKAGE_ROOT / "data" / "holidays.json"
    if not p.exists():
        return frozenset()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        items = data.get("holidays", data) if isinstance(data, dict) else data
        return frozenset(str(x) for x in items)
    except Exception:
        return frozenset()


DEFAULT_RULE = PeakRule(holidays=load_holidays())


def _parse_hhmm(value: str) -> _dt.time:
    hh, mm = value.split(":")
    return _dt.time(int(hh), int(mm))


def is_peak(when: _dt.datetime, rule: PeakRule = DEFAULT_RULE) -> bool:
    if when.weekday() >= 5:
        return False
    if when.strftime("%Y-%m-%d") in rule.holidays:
        return False
    hm = when.time()
    m0, m1 = _parse_hhmm(rule.morning[0]), _parse_hhmm(rule.morning[1])
    a0, a1 = _parse_hhmm(rule.afternoon[0]), _parse_hhmm(rule.afternoon[1])
    return (m0 <= hm < m1) or (a0 <= hm < a1)


def classify_time_slot(when: _dt.datetime, rule: PeakRule = DEFAULT_RULE) -> str:
    return "peak" if is_peak(when, rule) else "offpeak"


class ShiftPolicy:
    """enabled 只有在 A9'（闲时计费政策）验证通过后才应置 True。"""

    def __init__(self, enabled: bool = False, rule: PeakRule = DEFAULT_RULE):
        self.enabled = enabled
        self.rule = rule

    def should_defer(self, task_kind: str, *, interactive: bool = False) -> tuple[bool, str]:
        if not self.enabled:
            return False, "disabled_unverified"
        if task_kind not in SHIFTABLE_TASKS:
            return False, "not_shiftable"
        return True, "defer"

    def note_time_slot(self, when: _dt.datetime) -> str:
        return classify_time_slot(when, self.rule)


def delivery_semantics(task_kind: str) -> str:
    """时移任务的交付语义。"""
    return {
        "evolution": "next_day",
        "experience_compact": "next_day",
        "summary": "deferred_cache",
        "non_interactive_rerun": "ledger_only",
        "offline_eval": "offline",
    }.get(task_kind, "unsupported")


class SummaryState(str, Enum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"


def resolve_summary(state: SummaryState, old_summary: str | None, raw_context: str) -> dict:
    """下一轮请求到达时摘要未就绪 → 用旧摘要（标 stale）或未压缩上下文。"""
    if state == SummaryState.READY:
        return {"text": None, "status": "ready", "source": "new"}
    if state == SummaryState.PENDING:
        if old_summary is not None:
            return {"text": old_summary, "status": "pending", "source": "old_stale", "stale": True}
        return {"text": raw_context, "status": "pending", "source": "raw_context", "stale": True}
    return {"text": raw_context, "status": "failed", "source": "raw_context", "stale": True}


def slot_priority(policy_enabled: bool, time_slot: str) -> str:
    """闲时窗口优先的调度位；不得绕过 100% 熔断。"""
    if policy_enabled and time_slot == "offpeak":
        return "offpeak_priority"
    return "normal"
