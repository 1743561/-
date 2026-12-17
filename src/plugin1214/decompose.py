# -*- coding: utf-8 -*-
"""静态拆解第三方未知代码：不执行、不 import，只抽取结构与风险线索。"""
from __future__ import annotations

import ast
import json
from datetime import datetime, timezone
from pathlib import Path
from .atomic_io import write_json


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


RISK_PATTERNS = {
    "process_or_dynamic_exec": [
        "subprocess.", "os.system(", "os.popen(", "os.exec", "os.spawn",
        "eval(", "exec(", "compile(", "__import__(",
    ],
    "network": ["requests.", "urllib.", "httpx.", "aiohttp.", "socket.", "http.client", "smtplib.", "ftplib."],
    "filesystem_write": [".write_text(", ".write_bytes(", "shutil.rmtree(", "os.remove(", "os.unlink(", "os.rename(", "os.chmod("],
    "secrets_or_env": ["os.environ", "os.getenv", "getenv(", "api_key", "password", "secret", "token"],
    "deserialization": ["pickle.", "yaml.load(", "marshal.loads", "shelve."],
    "native": ["ctypes.", "cffi.", "mmap."],
}


def _defs(tree):
    result = []
    for node in getattr(tree, "body", []):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = ast.get_docstring(node) or ""
            result.append({
                "name": node.name,
                "kind": type(node).__name__,
                "line": getattr(node, "lineno", None),
                "end_line": getattr(node, "end_lineno", None),
                "doc": doc.splitlines()[0][:160] if doc else "",
            })
    return result


def analyze_record(detail):
    """Return a non-executing structural decomposition for one code record."""
    functions = []
    classes = []
    imports = set()
    flags = {}
    syntax_ok = True
    for f in detail.get("files", []):
        content = f.get("content") or ""
        path = f.get("path") or ""
        if not (path.endswith(".py") or "python" in str(f.get("language") or "").lower()):
            continue
        try:
            tree = ast.parse(content)
        except SyntaxError:
            syntax_ok = False
            continue
        for item in _defs(tree):
            (classes if item["kind"] == "ClassDef" else functions).append(item)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                imports.add(node.module.split(".")[0])
        low = content.lower()
        for flag, needles in RISK_PATTERNS.items():
            hits = []
            for i, line in enumerate(content.splitlines(), 1):
                ll = line.lower()
                for n in needles:
                    if n.lower() in ll:
                        hits.append({"line": i, "token": n, "code": line.strip()[:180]})
                        break
            if hits:
                flags[flag] = hits[:12]
    flags_list = sorted(flags)
    return {
        "syntax_ok": syntax_ok,
        "functions": functions[:80],
        "classes": classes[:40],
        "imports": sorted(imports),
        "risk_flags": flags_list,
        "risk_examples": flags,
        "verdict": "needs_manual_audit" if flags_list else "structure_extracted",
        "note": "仅静态拆解，未执行；第三方代码不得直接运行。",
    }


def run(store, apply_tags=True):
    codes = store.list_codes(limit=5000)
    out = {"generated_at": _now(), "total": len(codes), "items": [], "summary": {}}
    flag_counts = {}
    for c in codes:
        detail = store.get_code(c["id"])
        if not detail:
            continue
        external = detail.get("source_kind") == "open_source" or bool(detail.get("source_repo"))
        decomp = analyze_record(detail)
        item = {"code_id": c["id"], "title": c["title"], "external": external, **decomp}
        out["items"].append(item)
        for flag in decomp["risk_flags"]:
            flag_counts[flag] = flag_counts.get(flag, 0) + 1
        if apply_tags and external:
            tags = set(c.get("tags") or []) | {"decomposed"}
            if decomp["risk_flags"]:
                tags.add("external_untrusted")
            store.conn.execute("UPDATE code_records SET tags=? WHERE id=?",
                               (json.dumps(sorted(tags), ensure_ascii=False), c["id"]))
    out["summary"] = {
        "external": sum(1 for x in out["items"] if x["external"]),
        "with_risk_flags": sum(1 for x in out["items"] if x["risk_flags"]),
        "by_flag": flag_counts,
    }
    if apply_tags:
        store.conn.commit()
    path = Path(store.db_path).resolve().parent / "code_decomposition.json"
    write_json(path, out)
    out["report"] = str(path)
    return out
