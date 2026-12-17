#!/usr/bin/env python
"""FTS5 vs LIKE recall/latency A/B on a category-tag labeled query set."""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plugin1214.store import _fts_query  # noqa: E402

CATEGORIES = ["contract", "validation", "safety", "retrieval", "routing",
              "evaluation", "diversity", "cache", "concurrency", "optimization"]


def main():
    conn = sqlite3.connect(str(ROOT / "data" / "library.db"))
    rows = []
    for cat in CATEGORIES:
        expected = {r[0] for r in conn.execute(
            "SELECT id FROM code_records WHERE tags LIKE ?", (f'%"{cat}"%',))}
        fts = {r[0] for r in conn.execute(
            "SELECT c.id FROM code_records c WHERE c.rowid IN "
            "(SELECT rowid FROM code_fts WHERE code_fts MATCH ?)", (_fts_query(cat),))}
        like = {r[0] for r in conn.execute(
            "SELECT id FROM code_records WHERE title LIKE ? OR purpose LIKE ? OR tags LIKE ? OR source_url LIKE ?",
            (f"%{cat}%",) * 4)}
        recall = len(expected & fts) / len(expected) if expected else 1.0
        like_recall = len(expected & like) / len(expected) if expected else 1.0
        precision = len(expected & fts) / len(fts) if fts else 1.0
        # warmup + three timing passes
        for _ in range(20):
            conn.execute("SELECT c.id FROM code_records c WHERE c.rowid IN "
                         "(SELECT rowid FROM code_fts WHERE code_fts MATCH ?)", (_fts_query(cat),)).fetchall()
            conn.execute("SELECT id FROM code_records WHERE title LIKE ? OR purpose LIKE ? OR tags LIKE ? OR source_url LIKE ?",
                         (f"%{cat}%",) * 4).fetchall()
        t0 = time.perf_counter()
        for _ in range(100):
            conn.execute("SELECT c.id FROM code_records c WHERE c.rowid IN "
                         "(SELECT rowid FROM code_fts WHERE code_fts MATCH ?)", (_fts_query(cat),)).fetchall()
        fts_ms = (time.perf_counter() - t0) * 1000 / 100
        t0 = time.perf_counter()
        for _ in range(100):
            conn.execute("SELECT id FROM code_records WHERE title LIKE ? OR purpose LIKE ? OR tags LIKE ? OR source_url LIKE ?",
                         (f"%{cat}%",) * 4).fetchall()
        like_ms = (time.perf_counter() - t0) * 1000 / 100
        rows.append({"query": cat, "expected": len(expected), "fts": len(fts), "like": len(like),
                     "fts_recall": round(recall, 4), "like_recall": round(like_recall, 4),
                     "fts_precision": round(precision, 4),
                     "fts_ms": round(fts_ms, 4), "like_ms": round(like_ms, 4)})
    conn.close()
    out = {"query_set": "tag-labeled categories (expected = records tagged with category)",
           "rows": rows,
           "mean_fts_recall": round(sum(r["fts_recall"] for r in rows) / len(rows), 4),
           "mean_fts_ms": round(sum(r["fts_ms"] for r in rows) / len(rows), 4),
           "mean_like_ms": round(sum(r["like_ms"] for r in rows) / len(rows), 4)}
    (ROOT / "data" / "fts_benchmark.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("mean_fts_recall", "mean_fts_ms", "mean_like_ms")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
