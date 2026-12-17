#!/usr/bin/env python
"""Bulk discovery helper for the weekly 100-300 code-group target.

Uses GitHub's public repository search, requires a recognized license and a
small compilable Python file; skips oversized repos and duplicates.
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214.store import Store  # noqa: E402

QUERIES = [
    ("contract", "python design by contract"),
    ("validation", "python schema validation"),
    ("safety", "python prompt injection detection"),
    ("retrieval", "python full text search bm25"),
    ("routing", "llm router cost"),
    ("evaluation", "llm evaluation metric python"),
    ("diversity", "diversity metric python"),
    ("cache", "python lru cache"),
    ("concurrency", "python atomic file write"),
    ("optimization", "python prompt optimization"),
]


def curl(url, timeout=30):
    return subprocess.run(
        ["curl.exe", "-L", "-sS", "--max-time", str(timeout),
         "-H", "User-Agent: 1214-bulk-harvester", url],
        capture_output=True, check=False,
    )


def curl_json(url):
    res = curl(url)
    if res.returncode != 0:
        return None
    try:
        return json.loads(res.stdout.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return None


def pick_python(zf):
    names = [n for n in zf.namelist()
             if n.endswith(".py") and 500 <= zf.getinfo(n).file_size <= 50000
             and "test" not in n.lower() and "docs" not in n.lower()]
    names.sort(key=lambda n: (n.count("/"), len(n), n))
    return names[0] if names else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--per-query", type=int, default=8)
    ap.add_argument("--db", default=str(ROOT / "data" / "library.db"))
    ap.add_argument("--query", action="append", default=[],
                    help="自定义查询，格式 分类=query；给了就替换默认查询表")
    ap.add_argument("--exclude-license", default="",
                    help="按许可证前缀排除，例如 GPL,AGPL")
    args = ap.parse_args()
    queries = QUERIES
    if args.query:
        queries = []
        for spec in args.query:
            cat, sep, q = spec.partition("=")
            queries.append((cat if sep else "other", q if sep else spec))
    store = Store(args.db)
    existing = set()
    for r in store.conn.execute("SELECT source_repo FROM code_records WHERE source_repo IS NOT NULL"):
        existing.add(str(r[0]))
    added = []
    for category, query in queries:
        if len(added) >= args.limit:
            break
        url = ("https://api.github.com/search/repositories?q=" + query.replace(" ", "+")
               + f"&sort=stars&order=desc&per_page={args.per_query}")
        data = curl_json(url)
        if not data or not isinstance(data.get("items"), list):
            print("search failed", query, flush=True)
            continue
        for item in data["items"]:
            if len(added) >= args.limit:
                break
            lic = item.get("license") or {}
            spdx = lic.get("spdx_id")
            html = item.get("html_url") or ""
            full = item.get("full_name") or ""
            if not spdx or spdx == "NOASSERTION" or not full or html in existing:
                continue
            if any(spdx.lower().startswith(x.strip().lower())
                   for x in args.exclude_license.split(",") if x.strip()):
                continue
            if item.get("size", 0) > 20000:
                continue
            with tempfile.TemporaryDirectory() as td:
                zp = Path(td) / "repo.zip"
                res = subprocess.run(
                    ["curl.exe", "-L", "-sS", "--max-time", "60", "-o", str(zp),
                     f"https://codeload.github.com/{full}/zip/HEAD"],
                    capture_output=True, check=False,
                )
                if res.returncode != 0 or not zp.exists():
                    continue
                try:
                    with zipfile.ZipFile(zp) as zf:
                        name = pick_python(zf)
                        if not name:
                            continue
                        content = zf.read(name).decode("utf-8", "replace")
                        try:
                            compile(content, name, "exec")
                        except SyntaxError:
                            continue
                except (zipfile.BadZipFile, OSError):
                    continue
            title = f"{item.get('name')} · {Path(name).name}"[:120]
            purpose = ((item.get("description") or "GitHub repository")[:300]
                       + f"（auto harvest: {query}）")
            cid = store.add_code({
                "title": title, "purpose": purpose, "language": "python",
                "source_kind": "open_source",
                "source_url": f"https://github.com/{full}/blob/HEAD/{name}",
                "source_repo": html, "license": spdx,
                "trust_level": "unverified", "status": "experimental",
                "tags": [category, "auto_harvest"],
                "files": [{"path": name, "content": content, "language": "python"}],
            })
            existing.add(html)
            added.append((cid, full, category))
            print(json.dumps({"id": cid, "repo": full, "category": category}), flush=True)
    store.close()
    print(f"added={len(added)}")


if __name__ == "__main__":
    main()
