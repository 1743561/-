# -*- coding: utf-8 -*-
"""项目隔离基础：由 git remote / 工作区路径推导 project_id，并做规则版 K-06 判断。"""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

from .safety import WORKSPACE


def _git_remote(root: Path) -> str:
    try:
        r = subprocess.run(["git", "-C", str(root), "config", "--get", "remote.origin.url"],
                           capture_output=True, text=True, timeout=4)
        url = (r.stdout or "").strip()
    except Exception:
        return ""
    if not url:
        return ""
    url = re.sub(r"//[^/@]+@", "//", url).rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]
    return url.lower()


def project_info(workspace_root=None) -> dict:
    root = Path(workspace_root or WORKSPACE).expanduser().resolve()
    remote = _git_remote(root)
    seed = remote or str(root).lower()
    pid = "proj-" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]
    return {"project_id": pid, "source": "git_remote" if remote else "workspace_path",
            "root": str(root), "remote": remote or None}


def project_id(workspace_root=None) -> str:
    return project_info(workspace_root)["project_id"]


def judge_user_project(text: str, workspace_root=None) -> dict:
    """K-06 rule-based judgment (no LLM); global only when explicitly requested."""
    text = str(text or "")
    global_hit = bool(re.search(r"所有\s*(项目|工程)|全部\s*(项目|工程)|跨\s*(项目|工程)|全局|global", text, re.I))
    if global_hit and re.search(r"(不要|不能|禁止|不得|别)[^。\n]{0,16}(全局|跨|所有\s*(项目|工程)|全部\s*(项目|工程))", text):
        global_hit = False
    info = project_info(workspace_root)
    constraints = []
    for line in text.splitlines() or [text]:
        if re.search(r"必须|不能|不要|只能|需要|禁止|不得|约束", line):
            line = line.strip()
            if line and line not in constraints:
                constraints.append(line[:240])
    return {
        "project_id": info["project_id"],
        "project_scope": "global" if global_hit else "current",
        "user_requirement": text.strip()[:300],
        "constraints": constraints[:12],
        "confidence": 0.8 if global_hit else 0.6,
    }
