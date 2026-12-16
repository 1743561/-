# -*- coding: utf-8 -*-
"""代码库定时复查。

检查项：
- 结构：无文件、空文件
- 语法：Python 文件 compile 检查
- 内容：占位/未实现（NotImplementedError、TODO/FIXME）、禁用 fish 路径
- 证据：失败次数多于成功次数、verified 但没有任何结果证据
- 病灶代码组：多个代码记录共享同一文件哈希（重复/抄袭簇）

复查只打标签和记录，不自动删除代码；严重问题打 quarantine 标签并写进报告。
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import ast
import importlib.util
import json
import sys
from pathlib import Path

from .safety import FISH_HOME

SEVERE_PREFIXES = ("syntax_error", "no_files", "empty_file", "fish_path", "not_implemented")


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def review(store, apply: bool = True) -> dict:
    report = {
        "ts": _now(), "codes": 0, "issues": [], "duplicate_groups": [],
        "summary": {}, "quarantine": [],
        "python": sys.executable, "python_version": sys.version.split()[0],
    }
    codes = store.list_codes(limit=5000)
    report["codes"] = len(codes)
    issues_by_code: dict[str, set] = {}
    tags_by_code = {}
    extra_by_code = {}
    sha_groups: dict[str, set] = {}
    for c in codes:
        detail = store.get_code(c["id"])
        if not detail:
            continue
        issues = set()
        imported = set()
        files = detail.get("files", [])
        if not files:
            issues.add("no_files")
        for f in files:
            content = f.get("content") or ""
            path = f.get("path") or ""
            lang = (f.get("language") or "").lower()
            if not content.strip():
                issues.add("empty_file")
            if str(FISH_HOME) in content:
                issues.add("fish_path")
            if "NotImplementedError" in content:
                issues.add("not_implemented")
            if "TODO" in content or "FIXME" in content:
                issues.add("todo_marker")
            if (path.endswith(".py") or lang in ("py", "python")) and content.strip():
                try:
                    compile(content, path or "<code>", "exec")
                except SyntaxError as e:
                    issues.add(f"syntax_error: {e.msg} (line {e.lineno})")
                try:
                    tree = ast.parse(content)
                    for node in ast.walk(tree):
                        if isinstance(node, ast.Import):
                            for alias in node.names:
                                imported.add(alias.name.split(".")[0])
                        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                            imported.add(node.module.split(".")[0])
                except SyntaxError:
                    pass
            sha = f.get("sha256") or hashlib.sha256(content.encode("utf-8")).hexdigest()
            sha_groups.setdefault(sha, set()).add(c["id"])
        outcomes = detail.get("outcomes", [])
        successes = sum(1 for o in outcomes if o.get("result") == "success")
        failures = sum(1 for o in outcomes if o.get("result") == "failure")
        if failures and failures > successes:
            issues.add(f"failures_exceed_success({failures}>{successes})")
        if not outcomes and c.get("status") == "verified":
            issues.add("verified_without_outcomes")
        for mod in sorted(imported):
            try:
                available = importlib.util.find_spec(mod) is not None
            except Exception:
                available = False
            if not available:
                issues.add(f"missing_import:{mod}")
        issues_by_code[c["id"]] = issues
        tags_by_code[c["id"]] = set(c.get("tags") or [])
        extra_by_code[c["id"]] = dict(c.get("extra") or {})
    for sha, ids in sha_groups.items():
        ids = sorted(ids)
        if len(ids) > 1:
            report["duplicate_groups"].append({"sha256": sha, "code_ids": ids})
            for cid in ids:
                issues_by_code.setdefault(cid, set()).add("duplicate_file_group")
    for cid, issues in issues_by_code.items():
        if not issues:
            continue
        issues = sorted(issues)
        report["issues"].append({"code_id": cid, "issues": issues})
        extra = extra_by_code.get(cid, {})
        extra["last_review"] = {"ts": report["ts"], "issues": issues}
        tags = set(tags_by_code.get(cid, set())) | {"needs_review"}
        if any(i.startswith(SEVERE_PREFIXES) for i in issues) or "duplicate_file_group" in issues:
            tags.add("quarantine")
            report["quarantine"].append(cid)
        if apply:
            store.conn.execute(
                "UPDATE code_records SET tags=?, extra=?, updated_at=? WHERE id=?",
                (json.dumps(sorted(tags), ensure_ascii=False),
                 json.dumps(extra, ensure_ascii=False), report["ts"], cid),
            )
    if apply:
        store.conn.commit()
    report["summary"] = {
        "codes": report["codes"],
        "with_issues": len(report["issues"]),
        "quarantine": len(report["quarantine"]),
        "duplicate_groups": len(report["duplicate_groups"]),
    }
    out = Path(store.db_path).resolve().parent / "code_review.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    report["report"] = str(out)
    return report
