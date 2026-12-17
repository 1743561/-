# -*- coding: utf-8 -*-
"""M-18 L1→L2/L3 structural reverse derivation.

Deterministic (no LLM): every derived idea must name its code_id and at
least one file + line anchor; source-less items go to the pending list.
"""
from __future__ import annotations

import ast
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from .atomic_io import write_json


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _anchors(files):
    out = []
    doc = ""
    for f in files:
        path = f.get("path") or "main"
        if not (path.endswith(".py") or "python" in str(f.get("language") or "").lower()):
            continue
        try:
            tree = ast.parse(f.get("content") or "")
        except SyntaxError:
            continue
        if not doc:
            doc = ast.get_docstring(tree) or ""
        for node in getattr(tree, "body", []):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                out.append({"path": path, "start_line": getattr(node, "lineno", None),
                            "end_line": getattr(node, "end_lineno", None), "symbol": node.name})
    return out, doc


def _rule_key(contract, doc):
    for key in ("rule_key", "guarantee", "requires", "complexity"):
        if contract.get(key):
            return str(contract.get(key)).strip().lower()
    return (doc or "").strip()[:160].lower()


def _confidence(multi_count):
    return 0.7 if multi_count >= 2 else 0.35


def run(store, code_ids=None, apply=True):
    report = {"ts": _now(), "created": [], "pending": [], "multi_source": [], "skipped": []}
    codes = store.list_codes(limit=5000)
    if code_ids:
        wanted = set(code_ids)
        codes = [c for c in codes if c["id"] in wanted]
    pre = []
    for c in codes:
        detail = store.get_code(c["id"])
        if not detail:
            continue
        anchors, doc = _anchors(detail.get("files", []))
        contract = detail.get("contract") or {}
        pre.append((c, detail, anchors, doc, _rule_key(contract, doc)))
    groups = {}
    for c, detail, anchors, doc, rk in pre:
        if rk:
            groups.setdefault(rk, set()).add(detail.get("source_repo") or c["id"])
    for c, detail, anchors, doc, rk in pre:
        if not anchors:
            report["pending"].append({"code_id": c["id"], "reason": "no_source_anchor"})
            continue
        multi = len(groups.get(rk, set()))
        if multi >= 2:
            report["multi_source"].append({"rule_key": rk, "code_id": c["id"], "sources": multi})
        contract = detail.get("contract") or {}
        anchors_text = [f"anchor:{a['path']}:L{a['start_line']}-L{a['end_line']}" for a in anchors]
        anchor_meta = anchors_text + [f"code_id:{c['id']}",
                                      f"sha256:{hashlib.sha256((detail.get('files') or [{}])[0].get('content','').encode()).hexdigest()[:12]}"]
        entry = contract.get("entry") or anchors[0]["symbol"] or "entry"
        base = {
            "kind": "reverse_derived", "code_ids": [c["id"]], "relation": "reverse_derived",
            "verified_by": "reverse_pipeline_structural",
            "confidence": _confidence(multi),
            "tags": ["reverse_derived", "layer:auto", "multi_source" if multi >= 2 else "single_source"],
            "extra": {"anchors": anchors, "could_be_decision_eligible": multi >= 2,
                      "multi_source_count": multi, "rule_key": rk,
                      "provenance": "reverse_pipeline.py"},
        }
        l2 = dict(base)
        l2.update({
            "id": "idea-rev-" + hashlib.sha1((c["id"] + "|L2").encode()).hexdigest()[:10],
            "title": f"L2 逆推：{c['title'][:56]}",
            "problem_context": c.get("purpose") or "",
            "key_insight": (doc.splitlines()[0].strip() if doc else "") or f"{entry} 的机制结构",
            "reasoning_path": [f"L1: {c['id']} ({c.get('source_url') or 'workspace'})",
                               f"L2: entry={entry}; anchors={len(anchors)}"],
            "core_mechanism": (doc.splitlines()[0].strip() if doc else f"{entry}: {contract.get('guarantee', '')}"),
            "constraints": [str(x) for x in contract.get("requires", "").split(";") if str(x).strip()]
                           if isinstance(contract.get("requires"), str) else list(contract.get("requires") or []),
            "evidence": anchor_meta,
        })
        l3 = dict(base)
        l3.update({
            "id": "idea-rev-" + hashlib.sha1((c["id"] + "|L3").encode()).hexdigest()[:10],
            "title": f"L3 不变量：{c['title'][:56]}",
            "problem_context": c.get("purpose") or "",
            "key_insight": "; ".join(f"{k}={contract[k]}" for k in ("guarantee", "requires", "complexity")
                                      if contract.get(k)) or "从锚点抽取后置条件/边界代价",
            "reasoning_path": [f"L1: {c['id']}", "L2: mechanism", "L3: invariant/postcondition/cost"],
            "core_mechanism": contract.get("guarantee") or contract.get("complexity") or "invariant",
            "constraints": list(contract.get("requires") or []) if isinstance(contract.get("requires"), list)
                           else ([contract.get("requires")] if contract.get("requires") else []),
            "evidence": anchor_meta,
        })
        for layer, idea in (("L2", l2), ("L3", l3)):
            idea["tags"] = list(idea["tags"]) + [layer]
            idea["extra"] = dict(idea["extra"], layer=layer)
            if apply:
                store.add_idea(idea, replace=True)
            report["created"].append({"idea_id": idea["id"], "code_id": c["id"], "layer": layer,
                                       "confidence": idea["confidence"], "multi_source": multi})
    if report["pending"] and apply:
        p = Path(store.db_path).resolve().parent / "reverse_pending.jsonl"
        seen = set()
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                try:
                    seen.add(json.loads(line).get("code_id"))
                except Exception:
                    pass
        with p.open("a", encoding="utf-8") as f:
            for x in report["pending"]:
                if x.get("code_id") not in seen:
                    f.write(json.dumps(x, ensure_ascii=False) + "\n")
                    seen.add(x.get("code_id"))
        report["pending_file"] = str(p)
    out = Path(store.db_path).resolve().parent / "reverse_pipeline.json"
    report["report"] = str(out)
    report["summary"] = {"created": len(report["created"]), "pending": len(report["pending"]),
                         "multi_source": len(report["multi_source"])}
    write_json(out, report)
    return report
