#!/usr/bin/env python
"""Minimal offline markdown link check for local repository links."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def main():
    files = [ROOT / "README.md", ROOT / "SECURITY.md", ROOT / "CONTRIBUTING.md",
             ROOT / "CHANGELOG.md", ROOT / "NEXT_TASKS.md", ROOT / "HARVEST_PLAN.md",
             ROOT / "TEST_REPORT.md", ROOT / "WORKFLOW.md", *sorted((ROOT / "docs").glob("*.md"))]
    bad = []
    for f in files:
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8")
        for m in LINK.finditer(text):
            target = m.group(1).strip().split("#", 1)[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            p = (f.parent / target).resolve()
            if not p.exists():
                bad.append(f"{f.relative_to(ROOT)} -> {target}")
    for x in bad:
        print(x)
    print(f"checked {len(files)} files, broken={len(bad)}")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
