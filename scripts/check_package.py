#!/usr/bin/env python
"""Offline package manifest sanity check (npm is not available in this runtime)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    need = ["name", "version", "license", "author", "repository", "keywords", "engines"]
    missing = [k for k in need if not p.get(k)]
    if p.get("private") is True:
        missing.append("private must be absent")
    if p.get("license") != "MIT":
        missing.append("license should be MIT")
    if p.get("name") != "dsh-plugin-1214-enhancer":
        missing.append("package name")
    for rel in p.get("files", []):
        if "*" in rel:
            if not list(ROOT.glob(rel)):
                missing.append(f"files pattern empty: {rel}")
        elif not (ROOT / rel).exists() and not (ROOT / rel).is_dir():
            missing.append(f"files missing: {rel}")
    if missing:
        print("FAIL", missing)
        raise SystemExit(1)
    print("package manifest OK")


if __name__ == "__main__":
    main()
