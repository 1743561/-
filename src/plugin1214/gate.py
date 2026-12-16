# -*- coding: utf-8 -*-
"""D 组：能力闸门。CUA 锁死 + 任务级预检 + 不可用工具硬失败 + 并行只读约束。"""
from __future__ import annotations

from dataclasses import dataclass

GUI_KEYWORDS = (
    "打开浏览器", "点击鼠标", "点击按钮", "截个图", "屏幕截图", "操作桌面",
    "桌面应用", "桌面环境", "gui", "cua", "computer use", "截图", "鼠标", "键盘输入",
    "可视界面", "图形界面",
)


@dataclass(frozen=True)
class ToolSpec:
    name: str
    read_only: bool = True
    side_effects: bool = False
    cua: bool = False


@dataclass(frozen=True)
class CapabilityDecision:
    allowed: bool
    reason: str  # ok / no_gui_environment
    message: str = ""


def task_needs_gui(text: str) -> bool:
    t = (text or "").lower()
    return any(k.lower() in t for k in GUI_KEYWORDS)


def capability_gate(task_text: str, cua_enabled: bool = False) -> CapabilityDecision:
    """任务级闸门：本环境无 GUI 时，需要桌面操作的任务直接拒答，不进升档。"""
    if not cua_enabled and task_needs_gui(task_text):
        return CapabilityDecision(
            False,
            "no_gui_environment",
            "本环境无 GUI，无法执行桌面操作；请在具备图形界面的主环境执行。",
        )
    return CapabilityDecision(True, "ok", "")


def filter_tools(tools: list[ToolSpec], cua_enabled: bool = False) -> list[ToolSpec]:
    if cua_enabled:
        return list(tools)
    return [t for t in tools if not t.cua]


def tool_available(name: str, tools: list[ToolSpec]) -> bool:
    return any(t.name == name for t in tools)


def is_unavailable_tool_call(name: str, tools: list[ToolSpec]) -> bool:
    """输出校验用：调用未注册工具 = 硬失败信号。"""
    return not tool_available(name, tools)


def parallel_tool_calls_allowed(tools: list[ToolSpec]) -> bool:
    """请求内并行只允许纯读工具；有副作用或 CUA 的工具必须串行。"""
    return all(t.read_only and not t.side_effects and not t.cua for t in tools)


def split_parallel_and_serial(tools: list[ToolSpec]) -> tuple[list[ToolSpec], list[ToolSpec]]:
    parallel = [t for t in tools if t.read_only and not t.side_effects and not t.cua]
    serial = [t for t in tools if t not in parallel]
    return parallel, serial
