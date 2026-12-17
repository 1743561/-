# -*- coding: utf-8 -*-
"""1214 插件的本地存储：代码库 + 思路库（SQLite）。

- code_records: 代码组（用处 purpose / 来源 / 许可 / 状态）
- code_files:   代码正文与哈希
- outcomes:     成功源 / 失败源标注
- ideas:        思路库（代码逆推 + 开源核心思路）
- idea_codes:   思路与代码的关联
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import re
import sqlite3
import uuid
from pathlib import Path

from .safety import assert_workspace_write, assert_not_fish

MODEL_VERSION = "1214"
CODE_STATUSES = {"verified", "experimental", "failed", "archived"}
SCHEMA_VERSION = 1

_SECRET_RE = re.compile(
    r"sk-[A-Za-z0-9_-]{16,}"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|(?i:(?:api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[^\s'\"]{8,})"
)
_PRIVATE_KEY_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")


def sanitize_export_value(value):
    """导出前脱敏：字符串中的常见凭据形态替换为 [REDACTED]。"""
    if isinstance(value, str):
        value = _PRIVATE_KEY_RE.sub("[REDACTED]", value)
        return _SECRET_RE.sub("[REDACTED]", value)
    if isinstance(value, list):
        return [sanitize_export_value(v) for v in value]
    if isinstance(value, dict):
        return {k: sanitize_export_value(v) for k, v in value.items()}
    return value
TRUST_LEVELS = {"unverified", "reviewed", "trusted", "sandbox_only"}
IDEA_KINDS = {"reverse_derived", "open_source_core", "manual"}
RELATIONS = {"reverse_derived", "implements", "inspired_by", "compares"}
RESULT_VALUES = {"success", "failure"}

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = PACKAGE_ROOT / "data" / "library.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS code_records (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    purpose TEXT NOT NULL,
    language TEXT,
    source_kind TEXT NOT NULL DEFAULT 'workspace',
    source_url TEXT,
    source_repo TEXT,
    license TEXT,
    trust_level TEXT NOT NULL DEFAULT 'unverified',
    status TEXT NOT NULL DEFAULT 'experimental',
    tags TEXT NOT NULL DEFAULT '[]',
    contract TEXT NOT NULL DEFAULT '{}',
    model_version TEXT NOT NULL DEFAULT '1214',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    extra TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS code_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code_id TEXT NOT NULL REFERENCES code_records(id) ON DELETE CASCADE,
    path TEXT,
    content TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    language TEXT
);

CREATE TABLE IF NOT EXISTS outcomes (
    id TEXT PRIMARY KEY,
    code_id TEXT NOT NULL REFERENCES code_records(id) ON DELETE CASCADE,
    result TEXT NOT NULL CHECK(result IN ('success','failure')),
    task TEXT NOT NULL,
    source TEXT,
    evidence TEXT,
    notes TEXT,
    model_version TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ideas (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'reverse_derived',
    problem_context TEXT NOT NULL DEFAULT '',
    constraints TEXT NOT NULL DEFAULT '[]',
    key_insight TEXT NOT NULL DEFAULT '',
    reasoning_path TEXT NOT NULL DEFAULT '[]',
    rejected_alternatives TEXT NOT NULL DEFAULT '[]',
    core_mechanism TEXT NOT NULL DEFAULT '',
    trade_offs TEXT NOT NULL DEFAULT '[]',
    evidence TEXT NOT NULL DEFAULT '[]',
    verified_by TEXT,
    confidence REAL NOT NULL DEFAULT 0.5,
    source_url TEXT,
    source_repo TEXT,
    license TEXT,
    model_version TEXT NOT NULL DEFAULT '1214',
    novelty_type TEXT,
    hit_count INTEGER NOT NULL DEFAULT 0,
    adopted_count INTEGER NOT NULL DEFAULT 0,
    tags TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    extra TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS idea_codes (
    idea_id TEXT NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
    code_id TEXT NOT NULL REFERENCES code_records(id) ON DELETE CASCADE,
    relation TEXT NOT NULL DEFAULT 'reverse_derived',
    PRIMARY KEY (idea_id, code_id)
);

CREATE INDEX IF NOT EXISTS idx_outcomes_code ON outcomes(code_id);
CREATE INDEX IF NOT EXISTS idx_files_code ON code_files(code_id);
CREATE INDEX IF NOT EXISTS idx_idea_codes_code ON idea_codes(code_id);

CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS code_fts USING fts5(
    title, purpose, tags, content='code_records', content_rowid='rowid'
);
CREATE VIRTUAL TABLE IF NOT EXISTS idea_fts USING fts5(
    title, key_insight, problem_context, core_mechanism, tags, content='ideas', content_rowid='rowid'
);
CREATE TRIGGER IF NOT EXISTS code_fts_ai AFTER INSERT ON code_records BEGIN
    INSERT INTO code_fts(rowid, title, purpose, tags) VALUES (new.rowid, new.title, new.purpose, new.tags);
END;
CREATE TRIGGER IF NOT EXISTS code_fts_ad AFTER DELETE ON code_records BEGIN
    INSERT INTO code_fts(code_fts, rowid, title, purpose, tags)
    VALUES ('delete', old.rowid, old.title, old.purpose, old.tags);
END;
CREATE TRIGGER IF NOT EXISTS code_fts_au AFTER UPDATE OF title, purpose, tags ON code_records BEGIN
    INSERT INTO code_fts(code_fts, rowid, title, purpose, tags)
    VALUES ('delete', old.rowid, old.title, old.purpose, old.tags);
    INSERT INTO code_fts(rowid, title, purpose, tags) VALUES (new.rowid, new.title, new.purpose, new.tags);
END;
CREATE TRIGGER IF NOT EXISTS idea_fts_ai AFTER INSERT ON ideas BEGIN
    INSERT INTO idea_fts(rowid, title, key_insight, problem_context, core_mechanism, tags)
    VALUES (new.rowid, new.title, new.key_insight, new.problem_context, new.core_mechanism, new.tags);
END;
CREATE TRIGGER IF NOT EXISTS idea_fts_ad AFTER DELETE ON ideas BEGIN
    INSERT INTO idea_fts(idea_fts, rowid, title, key_insight, problem_context, core_mechanism, tags)
    VALUES ('delete', old.rowid, old.title, old.key_insight, old.problem_context, old.core_mechanism, old.tags);
END;
CREATE TRIGGER IF NOT EXISTS idea_fts_au AFTER UPDATE OF title, key_insight, problem_context, core_mechanism, tags ON ideas BEGIN
    INSERT INTO idea_fts(idea_fts, rowid, title, key_insight, problem_context, core_mechanism, tags)
    VALUES ('delete', old.rowid, old.title, old.key_insight, old.problem_context, old.core_mechanism, old.tags);
    INSERT INTO idea_fts(rowid, title, key_insight, problem_context, core_mechanism, tags)
    VALUES (new.rowid, new.title, new.key_insight, new.problem_context, new.core_mechanism, new.tags);
END;
"""


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _loads(text, default):
    if not text:
        return default
    try:
        return json.loads(text)
    except Exception:
        return default


def _tags(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [t.strip() for t in value.split(",") if t.strip()]
    return [str(t).strip() for t in value if str(t).strip()]


def _fts_query(text: str):
    terms = [t.replace('"', '""') for t in str(text or "").split() if t.strip()]
    return " ".join(f'"{t}"' for t in terms) if terms else None


def _project_visible(record: dict, project_id: str) -> bool:
    """Legacy unscoped records stay visible; explicit other-project records need global."""
    extra = record.get("extra") or {}
    rid = extra.get("project_id")
    if not rid:
        return True
    return rid == project_id or extra.get("project_scope") == "global"


def _with_default_project(extra):
    out = dict(extra or {})
    if not out.get("project_id"):
        try:
            from .project import project_id
            out["project_id"] = project_id()
        except Exception:
            pass
    return out


def _id(prefix: str, seed: str = "") -> str:
    if seed:
        return prefix + "-" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:10]
    return prefix + "-" + uuid.uuid4().hex[:10]


class Store:
    def __init__(self, db_path=None):
        self.db_path = Path(db_path).resolve() if db_path else DEFAULT_DB.resolve()
        assert_not_fish(self.db_path)
        assert_workspace_write(self.db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        row = self.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone()
        if row is None:
            self.conn.execute("INSERT INTO schema_meta(key,value) VALUES('schema_version',?)", (str(SCHEMA_VERSION),))
        elif str(row[0]) != str(SCHEMA_VERSION):
            raise RuntimeError(
                f"schema_version={row[0]}，当前代码需要 {SCHEMA_VERSION}；请先运行 python -m plugin1214 migrate"
            )
        self.conn.commit()
        self.fts5_available = False
        try:
            self.conn.executescript(FTS_SCHEMA)
            self.conn.execute("INSERT INTO code_fts(code_fts) VALUES('rebuild')")
            self.conn.execute("INSERT INTO idea_fts(idea_fts) VALUES('rebuild')")
            self.conn.commit()
            self.fts5_available = True
        except sqlite3.OperationalError:
            # SQLite without FTS5: keep working through LIKE fallback.
            self.conn.rollback()

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ---------- 代码库 ----------
    def _code_row(self, row, detail=False):
        d = {
            "id": row["id"],
            "title": row["title"],
            "purpose": row["purpose"],
            "language": row["language"],
            "source_kind": row["source_kind"],
            "source_url": row["source_url"],
            "source_repo": row["source_repo"],
            "license": row["license"],
            "trust_level": row["trust_level"],
            "status": row["status"],
            "tags": _loads(row["tags"], []),
            "contract": _loads(row["contract"], {}),
            "model_version": row["model_version"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "extra": _loads(row["extra"], {}),
        }
        for k in ("file_count", "outcome_count", "success_count", "failure_count"):
            if k in row.keys():
                d[k] = row[k]
        if detail:
            d["files"] = [
                dict(r)
                for r in self.conn.execute(
                    "SELECT path, content, sha256, language FROM code_files "
                    "WHERE code_id=? ORDER BY id",
                    (row["id"],),
                )
            ]
            d["outcomes"] = [
                dict(r)
                for r in self.conn.execute(
                    "SELECT * FROM outcomes WHERE code_id=? ORDER BY created_at",
                    (row["id"],),
                )
            ]
        return d

    def add_code(self, data: dict, replace: bool = False) -> str:
        title = str(data.get("title") or "").strip()
        purpose = str(data.get("purpose") or "").strip()
        if not title or not purpose:
            raise ValueError("code 记录必须提供 title 和 purpose")

        cid = str(data.get("id") or "").strip()
        if not cid:
            cid = _id("code", seed=f"{title}|{data.get('source_url') or ''}")
        if replace:
            self.conn.execute("DELETE FROM code_records WHERE id=?", (cid,))
        elif self.conn.execute("SELECT 1 FROM code_records WHERE id=?", (cid,)).fetchone():
            raise ValueError(f"code id 已存在: {cid}")

        status = data.get("status") or "experimental"
        if status not in CODE_STATUSES:
            raise ValueError(f"未知 status: {status}；可选 {sorted(CODE_STATUSES)}")
        trust = data.get("trust_level") or "unverified"
        if trust not in TRUST_LEVELS:
            raise ValueError(f"未知 trust_level: {trust}；可选 {sorted(TRUST_LEVELS)}")

        files = list(data.get("files") or [])
        if not files and data.get("content"):
            files = [
                {
                    "path": data.get("path") or "main",
                    "content": data.get("content"),
                    "language": data.get("language"),
                }
            ]
        if not files:
            raise ValueError("code 记录必须至少包含一个文件内容")

        norm_files = []
        for f in files:
            content = str(f.get("content") or "")
            if not content.strip():
                raise ValueError("文件内容不能为空")
            norm_files.append(
                {
                    "path": f.get("path") or "main",
                    "content": content,
                    "language": f.get("language") or data.get("language"),
                    "sha256": _sha256(content),
                }
            )

        outcomes = list(data.get("outcomes") or [])
        for o in outcomes:
            if o.get("result") not in RESULT_VALUES:
                raise ValueError("outcome.result 只能是 success 或 failure")
            if not o.get("task"):
                raise ValueError("outcome 必须提供 task")

        now = _now()
        self.conn.execute(
            """INSERT INTO code_records
               (id, title, purpose, language, source_kind, source_url, source_repo,
                license, trust_level, status, tags, contract, model_version,
                created_at, updated_at, extra)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                cid,
                title,
                purpose,
                data.get("language"),
                data.get("source_kind") or "workspace",
                data.get("source_url"),
                data.get("source_repo"),
                data.get("license"),
                trust,
                status,
                json.dumps(_tags(data.get("tags")), ensure_ascii=False),
                json.dumps(data.get("contract") or {}, ensure_ascii=False),
                data.get("model_version") or MODEL_VERSION,
                now,
                now,
                json.dumps(_with_default_project(data.get("extra")), ensure_ascii=False),
            ),
        )
        for f in norm_files:
            self.conn.execute(
                "INSERT INTO code_files (code_id, path, content, sha256, language) "
                "VALUES (?,?,?,?,?)",
                (cid, f["path"], f["content"], f["sha256"], f["language"]),
            )
        for o in outcomes:
            self.conn.execute(
                """INSERT INTO outcomes
                   (id, code_id, result, task, source, evidence, notes, model_version, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    o.get("id") or _id("out", seed=f"{cid}|{o['result']}|{o['task']}"),
                    cid,
                    o["result"],
                    o["task"],
                    o.get("source"),
                    o.get("evidence"),
                    o.get("notes"),
                    o.get("model_version") or data.get("model_version") or MODEL_VERSION,
                    o.get("created_at") or now,
                ),
            )
        self.conn.commit()
        return cid

    def annotate_outcome(
        self,
        code_id: str,
        result: str,
        task: str,
        source: str | None = None,
        evidence: str | None = None,
        notes: str | None = None,
        model_version: str = MODEL_VERSION,
    ) -> str:
        if result not in RESULT_VALUES:
            raise ValueError("result 只能是 success 或 failure")
        if not task:
            raise ValueError("task 必填")
        if not self.conn.execute(
            "SELECT 1 FROM code_records WHERE id=?", (code_id,)
        ).fetchone():
            raise ValueError(f"code 不存在: {code_id}")
        oid = _id("out", seed=f"{code_id}|{result}|{task}|{_now()}")
        self.conn.execute(
            """INSERT INTO outcomes
               (id, code_id, result, task, source, evidence, notes, model_version, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (oid, code_id, result, task, source, evidence, notes, model_version, _now()),
        )
        self.conn.execute(
            "UPDATE code_records SET updated_at=? WHERE id=?", (_now(), code_id)
        )
        self.conn.commit()
        return oid

    def get_code(self, code_id: str) -> dict | None:
        row = self.conn.execute(
            """SELECT c.*,
                      (SELECT COUNT(*) FROM code_files f WHERE f.code_id=c.id) AS file_count,
                      (SELECT COUNT(*) FROM outcomes o WHERE o.code_id=c.id) AS outcome_count,
                      (SELECT COUNT(*) FROM outcomes o WHERE o.code_id=c.id AND o.result='success') AS success_count,
                      (SELECT COUNT(*) FROM outcomes o WHERE o.code_id=c.id AND o.result='failure') AS failure_count
               FROM code_records c WHERE c.id=?""",
            (code_id,),
        ).fetchone()
        if not row:
            return None
        return self._code_row(row, detail=True)

    def list_codes(self, query=None, status=None, tag=None, limit=200, project_id=None) -> list[dict]:
        def run(use_fts=False):
            sql = """SELECT c.*,
                            (SELECT COUNT(*) FROM code_files f WHERE f.code_id=c.id) AS file_count,
                            (SELECT COUNT(*) FROM outcomes o WHERE o.code_id=c.id) AS outcome_count,
                            (SELECT COUNT(*) FROM outcomes o WHERE o.code_id=c.id AND o.result='success') AS success_count,
                            (SELECT COUNT(*) FROM outcomes o WHERE o.code_id=c.id AND o.result='failure') AS failure_count
                     FROM code_records c"""
            conds, args = [], []
            if query:
                fts = _fts_query(query)
                if use_fts and fts:
                    conds.append("c.rowid IN (SELECT rowid FROM code_fts WHERE code_fts MATCH ?)")
                    args.append(fts)
                else:
                    like = f"%{query}%"
                    conds.append(
                        "(c.title LIKE ? OR c.purpose LIKE ? OR c.tags LIKE ? OR c.source_url LIKE ?)"
                    )
                    args += [like, like, like, like]
            if status:
                conds.append("c.status=?")
                args.append(status)
            if conds:
                sql += " WHERE " + " AND ".join(conds)
            sql += " ORDER BY c.updated_at DESC, c.id LIMIT ?"
            args.append(int(limit))
            rows = [self._code_row(r) for r in self.conn.execute(sql, args)]
            if tag:
                rows = [r for r in rows if tag in r["tags"]]
            if project_id:
                rows = [r for r in rows if _project_visible(r, project_id)]
            return rows

        if query and self.fts5_available:
            try:
                rows = run(True)
                if rows:
                    return rows
            except sqlite3.OperationalError:
                pass
        return run(False)

    # ---------- 思路库 ----------
    def _idea_row(self, row, detail=False):
        d = {
            "id": row["id"],
            "title": row["title"],
            "kind": row["kind"],
            "problem_context": row["problem_context"],
            "constraints": _loads(row["constraints"], []),
            "key_insight": row["key_insight"],
            "reasoning_path": _loads(row["reasoning_path"], []),
            "rejected_alternatives": _loads(row["rejected_alternatives"], []),
            "core_mechanism": row["core_mechanism"],
            "trade_offs": _loads(row["trade_offs"], []),
            "evidence": _loads(row["evidence"], []),
            "verified_by": row["verified_by"],
            "confidence": row["confidence"],
            "source_url": row["source_url"],
            "source_repo": row["source_repo"],
            "license": row["license"],
            "model_version": row["model_version"],
            "novelty_type": row["novelty_type"],
            "hit_count": row["hit_count"],
            "adopted_count": row["adopted_count"],
            "tags": _loads(row["tags"], []),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "extra": _loads(row["extra"], {}),
        }
        if detail:
            d["code_ids"] = [
                r["code_id"]
                for r in self.conn.execute(
                    "SELECT code_id FROM idea_codes WHERE idea_id=?", (row["id"],)
                )
            ]
        return d

    def add_idea(self, data: dict, replace: bool = False) -> str:
        title = str(data.get("title") or "").strip()
        key_insight = str(data.get("key_insight") or "").strip()
        if not title or not key_insight:
            raise ValueError("idea 记录必须提供 title 和 key_insight")
        kind = data.get("kind") or "reverse_derived"
        if kind not in IDEA_KINDS:
            raise ValueError(f"未知 kind: {kind}；可选 {sorted(IDEA_KINDS)}")
        code_ids = list(data.get("code_ids") or [])
        if kind == "reverse_derived" and not code_ids:
            raise ValueError("reverse_derived 思路必须至少关联一个 code_id")
        if kind == "open_source_core" and not (data.get("source_url") or data.get("source_repo")):
            raise ValueError("open_source_core 思路必须提供 source_url 或 source_repo")
        for cid in code_ids:
            if not self.conn.execute(
                "SELECT 1 FROM code_records WHERE id=?", (cid,)
            ).fetchone():
                raise ValueError(f"关联的 code 不存在: {cid}")

        iid = str(data.get("id") or "").strip()
        if not iid:
            iid = _id("idea", seed=f"{title}|{data.get('source_url') or ''}")
        if replace:
            self.conn.execute("DELETE FROM ideas WHERE id=?", (iid,))
        elif self.conn.execute("SELECT 1 FROM ideas WHERE id=?", (iid,)).fetchone():
            raise ValueError(f"idea id 已存在: {iid}")

        now = _now()
        self.conn.execute(
            """INSERT INTO ideas
               (id, title, kind, problem_context, constraints, key_insight,
                reasoning_path, rejected_alternatives, core_mechanism, trade_offs,
                evidence, verified_by, confidence, source_url, source_repo, license,
                model_version, novelty_type, hit_count, adopted_count, tags,
                created_at, updated_at, extra)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                iid,
                title,
                kind,
                data.get("problem_context") or "",
                json.dumps(data.get("constraints") or [], ensure_ascii=False),
                key_insight,
                json.dumps(data.get("reasoning_path") or [], ensure_ascii=False),
                json.dumps(data.get("rejected_alternatives") or [], ensure_ascii=False),
                data.get("core_mechanism") or "",
                json.dumps(data.get("trade_offs") or [], ensure_ascii=False),
                json.dumps(data.get("evidence") or [], ensure_ascii=False),
                data.get("verified_by"),
                float(data.get("confidence", 0.5)),
                data.get("source_url"),
                data.get("source_repo"),
                data.get("license"),
                data.get("model_version") or MODEL_VERSION,
                data.get("novelty_type"),
                int(data.get("hit_count", 0)),
                int(data.get("adopted_count", 0)),
                json.dumps(_tags(data.get("tags")), ensure_ascii=False),
                now,
                now,
                json.dumps(_with_default_project(data.get("extra")), ensure_ascii=False),
            ),
        )
        relation = data.get("relation") or "reverse_derived"
        if relation not in RELATIONS:
            relation = "reverse_derived"
        for cid in code_ids:
            self.conn.execute(
                "INSERT OR REPLACE INTO idea_codes (idea_id, code_id, relation) VALUES (?,?,?)",
                (iid, cid, relation),
            )
        self.conn.commit()
        return iid

    def get_idea(self, idea_id: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM ideas WHERE id=?", (idea_id,)).fetchone()
        return self._idea_row(row, detail=True) if row else None

    def list_ideas(self, query=None, kind=None, code_id=None, tag=None, limit=200, project_id=None) -> list[dict]:
        def run(use_fts=False):
            sql = "SELECT DISTINCT i.* FROM ideas i LEFT JOIN idea_codes ic ON ic.idea_id=i.id"
            conds, args = [], []
            if code_id:
                conds.append("ic.code_id=?")
                args.append(code_id)
            if kind:
                conds.append("i.kind=?")
                args.append(kind)
            if query:
                fts = _fts_query(query)
                if use_fts and fts:
                    conds.append("i.rowid IN (SELECT rowid FROM idea_fts WHERE idea_fts MATCH ?)")
                    args.append(fts)
                else:
                    like = f"%{query}%"
                    conds.append(
                        "(i.title LIKE ? OR i.key_insight LIKE ? OR i.problem_context LIKE ? "
                        "OR i.core_mechanism LIKE ? OR i.tags LIKE ?)"
                    )
                    args += [like] * 5
            if conds:
                sql += " WHERE " + " AND ".join(conds)
            sql += " ORDER BY i.updated_at DESC, i.id LIMIT ?"
            args.append(int(limit))
            rows = [self._idea_row(r) for r in self.conn.execute(sql, args)]
            if tag:
                rows = [r for r in rows if tag in r["tags"]]
            if project_id:
                rows = [r for r in rows if _project_visible(r, project_id)]
            return rows

        if query and self.fts5_available:
            try:
                rows = run(True)
                if rows:
                    return rows
            except sqlite3.OperationalError:
                pass
        return run(False)

    # ---------- 导入导出 ----------
    def export_jsonl(self, out_dir, kinds=("codes", "ideas"), exclude_license=None) -> dict:
        out_dir = Path(out_dir)
        assert_workspace_write(out_dir / "x.jsonl")
        out_dir.mkdir(parents=True, exist_ok=True)
        excluded = [x.strip().lower() for x in (exclude_license or []) if str(x).strip()]
        def is_excluded(license_name):
            lic = str(license_name or "").strip().lower()
            return bool(lic and any(lic.startswith(prefix) for prefix in excluded))
        written = {}
        if "codes" in kinds:
            path = out_dir / "codes.jsonl"
            code_rows = self.conn.execute("SELECT id FROM code_records ORDER BY id").fetchall()
            code_ids = []
            for r in code_rows:
                rec = self.get_code(r["id"])
                if rec and not is_excluded(rec.get("license")):
                    code_ids.append(r["id"])
            with open(path, "w", encoding="utf-8") as f:
                for cid in code_ids:
                    f.write(json.dumps(sanitize_export_value(self.get_code(cid)), ensure_ascii=False) + "\n")
            written["codes"] = (str(path), len(code_ids))
        if "ideas" in kinds:
            path = out_dir / "ideas.jsonl"
            idea_rows = self.conn.execute("SELECT id FROM ideas ORDER BY id").fetchall()
            idea_ids = []
            for r in idea_rows:
                rec = self.get_idea(r["id"])
                if rec and not is_excluded(rec.get("license")):
                    idea_ids.append(r["id"])
            with open(path, "w", encoding="utf-8") as f:
                for iid in idea_ids:
                    f.write(json.dumps(sanitize_export_value(self.get_idea(iid)), ensure_ascii=False) + "\n")
            written["ideas"] = (str(path), len(idea_ids))
        return written

    def import_jsonl(self, path, replace: bool = False) -> dict:
        path = Path(path)
        counts = {"codes": 0, "ideas": 0}
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if "purpose" in obj and ("files" in obj or "content" in obj):
                    self.add_code(obj, replace=replace)
                    counts["codes"] += 1
                elif "key_insight" in obj:
                    self.add_idea(obj, replace=replace)
                    counts["ideas"] += 1
                else:
                    raise ValueError("无法识别的 JSONL 记录（既不像 code 也不像 idea）")
        return counts

    def stats(self) -> dict:
        c = self.conn
        return {
            "db": str(self.db_path),
            "codes": c.execute("SELECT COUNT(*) FROM code_records").fetchone()[0],
            "code_files": c.execute("SELECT COUNT(*) FROM code_files").fetchone()[0],
            "outcomes": c.execute("SELECT COUNT(*) FROM outcomes").fetchone()[0],
            "success": c.execute("SELECT COUNT(*) FROM outcomes WHERE result='success'").fetchone()[0],
            "failure": c.execute("SELECT COUNT(*) FROM outcomes WHERE result='failure'").fetchone()[0],
            "ideas": c.execute("SELECT COUNT(*) FROM ideas").fetchone()[0],
            "ideas_by_kind": {
                r["kind"]: r["n"]
                for r in c.execute("SELECT kind, COUNT(*) AS n FROM ideas GROUP BY kind")
            },
            "links": c.execute("SELECT COUNT(*) FROM idea_codes").fetchone()[0],
            "codes_by_status": {
                r["status"]: r["n"]
                for r in c.execute("SELECT status, COUNT(*) AS n FROM code_records GROUP BY status")
            },
        }
