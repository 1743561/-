#!/usr/bin/env python
"""Batch repo queue (GitHub/GitLab) for K-03.

Input JSONL: {"url": "https://gitlab.com/g/r", "category": "safety",
              "license": "MIT", "description": "..."}
license is optional: common LICENSE files are detected. Unknown license is skipped.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214.store import Store  # noqa: E402


def detect_license(root: Path):
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING", "COPYING.md"):
        p = root / name
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8", errors="replace").lower()
        if "permission is hereby granted, free of charge" in text or "mit license" in text:
            return "MIT"
        if "apache license" in text:
            return "Apache-2.0"
        if "gnu general public license" in text and ("version 3" in text or "v3" in text):
            return "GPL-3.0"
        if "gnu general public license" in text:
            return "GPL-2.0"
        if "redistribution and use in source and binary forms" in text:
            return "BSD-3-Clause"
    return ""


def choose_python(root: Path):
    names = []
    for p in root.rglob("*.py"):
        rel = str(p.relative_to(root))
        if any(part.lower() in ("test", "tests", "docs", "venv", ".git") for part in p.parts):
            continue
        try:
            n = p.stat().st_size
        except OSError:
            continue
        if 500 <= n <= 50000:
            names.append((rel.count("/"), len(rel), rel, p))
    names.sort()
    return names[0][3] if names else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--db", default=str(ROOT / "data" / "library.db"))
    args = ap.parse_args()
    store = Store(args.db)
    existing = {str(r[0]).rstrip("/").removesuffix(".git")
                for r in store.conn.execute(
                    "SELECT source_repo FROM code_records WHERE source_repo IS NOT NULL")}
    added = []
    with open(args.file, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            url = str(item.get("url") or "").strip()
            if not url or url.rstrip("/").removesuffix(".git") in existing:
                continue
            category = str(item.get("category") or "other")
            with tempfile.TemporaryDirectory(prefix="1214_repoq_") as td:
                dest = Path(td) / "repo"
                try:
                    res = subprocess.run(["git", "clone", "--depth", "1", "--quiet", url, str(dest)],
                                         capture_output=True, text=True, timeout=180)
                except subprocess.TimeoutExpired:
                    print(json.dumps({"skipped": url, "reason": "clone_timeout"}))
                    continue
                if res.returncode != 0 or not dest.exists():
                    print(json.dumps({"skipped": url, "reason": "clone_failed"}))
                    continue
                lic = str(item.get("license") or detect_license(dest)).strip()
                if not lic:
                    print(json.dumps({"skipped": url, "reason": "no_license"}))
                    continue
                py = choose_python(dest)
                if not py:
                    print(json.dumps({"skipped": url, "reason": "no_python_file"}))
                    continue
                content = py.read_text(encoding="utf-8", errors="replace")
                try:
                    compile(content, str(py.relative_to(dest)), "exec")
                except SyntaxError:
                    print(json.dumps({"skipped": url, "reason": "syntax_error"}))
                    continue
                name = url.rstrip("/").split("/")[-1].removesuffix(".git")
                cid = store.add_code({
                    "title": f"{name} · {py.name}"[:120],
                    "purpose": (str(item.get("description") or "repo queue")[:300]
                                + f"（auto harvest: repo queue, {url}）"),
                    "language": "python", "source_kind": "open_source",
                    "source_url": url, "source_repo": url, "license": lic,
                    "trust_level": "unverified", "status": "experimental",
                    "tags": [category, "auto_harvest", "repo_queue"],
                    "files": [{"path": str(py.relative_to(dest)), "content": content,
                               "language": "python"}],
                })
                existing.add(url.rstrip("/").removesuffix(".git"))
                added.append(cid)
                print(json.dumps({"id": cid, "url": url, "license": lic}))
    store.close()
    print(json.dumps({"added": len(added)}))


if __name__ == "__main__":
    main()
