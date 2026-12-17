#!/usr/bin/env python
"""Read-only architecture visibility: size hotspots, JS blocks, Python import cycles."""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def js_blocks():
    lines = (ROOT / "index.js").read_text(encoding="utf-8").splitlines()
    starts = []
    for i, line in enumerate(lines, 1):
        m = re.match(r"^(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(", line)
        if m:
            starts.append((i, m.group(1)))
    out = []
    for i, (n, name) in enumerate(starts):
        end = (starts[i + 1][0] - 1) if i + 1 < len(starts) else len(lines)
        out.append({"name": name, "start": n, "lines": end - n + 1})
    return sorted(out, key=lambda x: -x["lines"])


def python_graph():
    mods = {p.stem: p for p in (ROOT / "src" / "plugin1214").glob("*.py")}
    graph = {}
    for name, path in mods.items():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        deps = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 1:
                if node.module:
                    deps.add(node.module.split(".")[0])
                else:
                    for a in node.names:
                        deps.add(a.name)
        graph[name] = sorted(deps & mods.keys())
    state, stack, cycles = {}, [], []
    def visit(n):
        state[n] = 1; stack.append(n)
        for m in graph.get(n, []):
            if state.get(m) == 1:
                cycles.append(stack[stack.index(m):] + [m])
            elif not state.get(m):
                visit(m)
        stack.pop(); state[n] = 2
    for n in graph:
        if not state.get(n):
            visit(n)
    return graph, cycles


def main():
    files = [ROOT / "index.js", *(ROOT / "src" / "plugin1214").glob("*.py"),
             *(ROOT / "src").glob("*.js"), *(ROOT / "scripts").glob("*.py")]
    sizes = sorted(({"file": str(p.relative_to(ROOT)), "lines": len(p.read_text(encoding="utf-8").splitlines())}
                    for p in files), key=lambda x: -x["lines"])
    graph, cycles = python_graph()
    tests_only = []
    for name in graph:
        # conservative: report modules nobody imports from src (tests may use them)
        if not any(name in deps for deps in graph.values()):
            tests_only.append(name)
    out = {"top_files": sizes[:12], "js_blocks": js_blocks()[:8],
           "python_cycles": cycles, "no_src_importer": sorted(tests_only)}
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
