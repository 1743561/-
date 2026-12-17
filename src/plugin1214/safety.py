# -*- coding: utf-8 -*-
"""路径守卫：只写本工作区，拒绝受保护路径。"""
from __future__ import annotations

import os
from pathlib import Path


class WorkspaceRootError(RuntimeError):
    """工作区根解析失败或过宽。"""


def _inferred_workspace():
    try:
        return Path(__file__).resolve().parents[3]
    except IndexError:
        return None


def _too_broad_workspace(root: Path) -> bool:
    """禁止盘根、家目录、家目录的直接子目录和家目录的父目录。"""
    p = Path(root).expanduser().resolve()
    home = Path.home().expanduser().resolve()
    anchor = Path(p.anchor).resolve()
    if p == anchor or p == home or p == home.parent:
        return True
    if p.parent == home or p.parent == anchor:
        return True
    return False


def resolve_workspace(explicit=None) -> Path:
    candidate = explicit or os.environ.get("DSH_1214_WORKSPACE") or _inferred_workspace()
    if not candidate:
        raise WorkspaceRootError("无法确定工作区根。请设置 config.workspaceRoot 或 DSH_1214_WORKSPACE。")
    root = Path(candidate).expanduser().resolve()
    if _too_broad_workspace(root):
        raise WorkspaceRootError(
            f"工作区根解析为 {root}，过于宽泛，拒绝启动。"
            "请显式设置 config.workspaceRoot 或环境变量 DSH_1214_WORKSPACE。"
        )
    return root


WORKSPACE = resolve_workspace()
FISH_HOME = Path(os.environ.get("DSH_FISH_HOME") or (Path.home() / ".dsh-fish" / "home"))
PROTECTED_PATHS = [FISH_HOME, *[
    Path(x.strip()).expanduser()
    for x in (os.environ.get("DSH_1214_PROTECTED_PATHS") or "").split(os.pathsep)
    if x.strip()
]]
ALLOWED_READ_PATHS = [
    Path(x.strip()).expanduser()
    for x in (os.environ.get("DSH_1214_ALLOW_READ_PATHS") or "").split(os.pathsep)
    if x.strip()
]


def _resolve(path) -> Path:
    return Path(path).expanduser().resolve()


def is_fish_path(path) -> bool:
    p = _resolve(path)
    for root in PROTECTED_PATHS:
        try:
            p.relative_to(_resolve(root))
            return True
        except ValueError:
            continue
    return False


def assert_not_fish(path) -> None:
    if is_fish_path(path):
        raise PermissionError(f"路径受保护：{path}；请通过 protectedPaths 配置调整")


def is_within_workspace(path) -> bool:
    try:
        _resolve(path).relative_to(_resolve(WORKSPACE))
        return True
    except ValueError:
        return False


def assert_workspace_write(path) -> None:
    assert_not_fish(path)
    if not is_within_workspace(path):
        raise PermissionError(f"只允许写入本工作区: {path}")


def assert_readable(path) -> None:
    """读侧默认拒绝：只允许工作区或通过 --allow-read / 环境变量显式放行的路径。"""
    assert_not_fish(path)
    p = _resolve(path)
    if is_within_workspace(p):
        return
    for root in ALLOWED_READ_PATHS:
        try:
            p.relative_to(_resolve(root))
            return
        except ValueError:
            continue
    raise PermissionError(f"读取路径未授权：{p}；请通过 --allow-read 或 allowReadPaths 配置")


def allow_read_root(path) -> None:
    p = Path(path).expanduser().resolve()
    if p not in ALLOWED_READ_PATHS:
        ALLOWED_READ_PATHS.append(p)
