# -*- coding: utf-8 -*-
"""路径守卫：只写本工作区，绝不碰大肥鱼的家。"""
from __future__ import annotations

import os
from pathlib import Path

WORKSPACE = Path(os.environ.get("DSH_1214_WORKSPACE") or Path(__file__).resolve().parents[3])
FISH_HOME = Path(os.environ.get("DSH_FISH_HOME") or (Path.home() / ".dsh-fish" / "home"))


def _resolve(path) -> Path:
    return Path(path).expanduser().resolve()


def is_fish_path(path) -> bool:
    try:
        _resolve(path).relative_to(_resolve(FISH_HOME))
        return True
    except ValueError:
        return False


def assert_not_fish(path) -> None:
    if is_fish_path(path):
        raise PermissionError(f"拒绝访问大肥鱼的家: {path}")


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
    """读取外部代码可以，但大肥鱼的家一律拒绝。"""
    assert_not_fish(path)
