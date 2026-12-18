# -*- coding: utf-8 -*-
"""M-17 contract verifier: read contract.tests, execute in an isolated child process."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from .atomic_io import write_json


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


DRIVER = r'''
import json, sys, traceback
p = json.load(open(sys.argv[1], encoding="utf-8"))
out = []
for test in p.get("tests", []):
    ns = {"__name__": "contract_target"}
    error = None
    trace = ""
    try:
        for f in p.get("files", []):
            exec(compile(f["content"], f.get("path") or "<contract_file>", "exec"), ns)
        if p.get("entry") and p["entry"] not in ns:
            raise AssertionError("contract entry not found: " + p["entry"])
        exec(compile(test, "<contract_test>", "exec"), ns)
    except Exception as e:
        error = type(e).__name__ + ": " + str(e)
        trace = traceback.format_exc()[-800:]
    out.append({"test": test[:200], "ok": error is None, "error": error, "trace": trace})
print(json.dumps(out, ensure_ascii=False))
'''


def run(store, apply=True, timeout=10, allow_unverified=False):
    report = {"ts": _now(), "results": [], "skipped_untrusted": [], "summary": {}}
    eligible = passed = 0
    for c in store.list_codes(limit=5000):
        detail = store.get_code(c["id"])
        if not detail:
            continue
        if not allow_unverified and detail.get("trust_level") not in ("reviewed", "trusted"):
            report["skipped_untrusted"].append(c["id"])
            continue
        contract = detail.get("contract") or {}
        tests = contract.get("tests") if isinstance(contract, dict) else None
        if not isinstance(tests, list) or not tests:
            continue
        eligible += 1
        payload = {
            "entry": contract.get("entry"),
            "tests": [str(t) for t in tests],
            "files": [{"path": f.get("path") or "main.py", "content": f.get("content") or ""}
                      for f in detail.get("files", [])],
        }
        with tempfile.TemporaryDirectory(prefix="1214_contract_") as td:
            base = Path(td)
            (base / "payload.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            (base / "driver.py").write_text(DRIVER, encoding="utf-8")
            try:
                proc = subprocess.run(
                    [sys.executable, "-I", str(base / "driver.py"), str(base / "payload.json")],
                    cwd=td, capture_output=True, text=True, timeout=timeout,
                    encoding="utf-8", errors="replace",
                )
                lines = [x for x in (proc.stdout or "").splitlines() if x.strip()]
                results = json.loads(lines[-1]) if lines else None
                if not isinstance(results, list):
                    raise ValueError((proc.stderr or "no result")[-800:])
            except (subprocess.TimeoutExpired, json.JSONDecodeError, ValueError) as e:
                results = [{"test": "runner", "ok": False, "error": str(e)[:800], "trace": ""}]
        ok = bool(results) and all(r.get("ok") for r in results)
        if ok:
            passed += 1
        item = {
            "code_id": c["id"], "entry": contract.get("entry"),
            "tests": len(results), "passed": sum(1 for r in results if r.get("ok")),
            "ok": ok, "details": results,
        }
        if apply:
            evidence = json.dumps([r.get("error") for r in results if not r.get("ok")],
                                  ensure_ascii=False)[:1000] or f"{len(results)} contract tests passed"
            task = f"contract_verify:{contract.get('entry')}"
            result = "success" if ok else "failure"
            prior = next((o for o in detail.get("outcomes", [])
                          if o.get("source") == "contract_verify" and o.get("task") == task
                          and o.get("result") == result), None)
            if prior:
                item["outcome_id"] = prior.get("id")
                item["outcome_reused"] = True
            else:
                item["outcome_id"] = store.annotate_outcome(
                    c["id"], result, task, source="contract_verify", evidence=evidence,
                    notes="contract.tests sandboxed with -I and timeout",
                )
        report["results"].append(item)
    report["summary"] = {"eligible": eligible, "passed": passed, "failed": eligible - passed,
                         "skipped_untrusted": len(report["skipped_untrusted"])}
    out = Path(store.db_path).resolve().parent / "contract_verification.json"
    write_json(out, report)
    report["report"] = str(out)
    return report
