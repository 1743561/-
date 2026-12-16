# -*- coding: utf-8 -*-
"""B-01 版本识别：只跟随 1214（1017 已删除）。

接口名 deepseek-flash 视为 1214；识别不到就记 unknown（规则模式 + 告警）。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

VALID_VERSIONS = ("1214",)
ECHO_KEYS = ("model_version", "model_version_echo", "version", "model")


@dataclass(frozen=True)
class VersionDecision:
    model_version: str  # 1017 / 1214 / unknown
    source: str         # response_echo / caller_tag / unknown
    mode: str           # versioned / rules_only

    @property
    def is_unknown(self) -> bool:
        return self.model_version == "unknown"


def _candidate(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    for v in VALID_VERSIONS:
        if v in text:
            return v
    return None


def _walk(payload: Any, depth: int = 0) -> str | None:
    if payload is None or depth > 3:
        return None
    if isinstance(payload, (str, int, float)):
        return _candidate(payload)
    if isinstance(payload, dict):
        for key in ECHO_KEYS:
            if key in payload:
                found = _candidate(payload.get(key))
                if found:
                    return found
        for value in payload.values():
            if isinstance(value, (dict, list)):
                found = _walk(value, depth + 1)
                if found:
                    return found
    if isinstance(payload, (list, tuple)):
        for item in payload:
            found = _walk(item, depth + 1)
            if found:
                return found
    return None


def parse_version_echo(payload: Any) -> str | None:
    """从响应对象 / 字典 / 字符串里读版本回显。读不到返回 None。"""
    return _walk(payload)


def normalize_caller_tag(tag: Any) -> str | None:
    if tag is None:
        return None
    text = str(tag).strip().lower()
    for alias, version in (
        ("deepseek-1214", "1214"),
        ("deepseek_1214", "1214"),
        ("v1214", "1214"),
    ):
        if text == alias:
            return version
    if text in VALID_VERSIONS:
        return text
    return None


def detect_version(echo: Any = None, caller_tag: Any = None) -> VersionDecision:
    """判定顺序固定：响应回显 → 调用方标签 → unknown。"""
    from_echo = parse_version_echo(echo)
    if from_echo:
        return VersionDecision(from_echo, "response_echo", "versioned")
    from_tag = normalize_caller_tag(caller_tag)
    if from_tag:
        return VersionDecision(from_tag, "caller_tag", "versioned")
    return VersionDecision("unknown", "unknown", "rules_only")


class VersionTracker:
    """连续 unknown 达到阈值触发告警（给 B-01 的“告警”补实现）。"""

    def __init__(self, threshold: int = 5):
        if threshold < 1:
            raise ValueError("threshold 必须 >= 1")
        self.threshold = threshold
        self.streak = 0
        self.unknown_total = 0

    def observe(self, decision: VersionDecision) -> bool:
        if decision.is_unknown:
            self.streak += 1
            self.unknown_total += 1
            return self.streak >= self.threshold
        self.streak = 0
        return False

    def reset(self) -> None:
        self.streak = 0
