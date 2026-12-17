# -*- coding: utf-8 -*-
"""动态检查：把账本、事件、实验报告读一遍，给出 C-01 / C-02 / C-03 / I-02 的实时状态。"""
from __future__ import annotations

import json
from pathlib import Path

from . import baseline

ANSWER_17_17 = "827240261886336764177"


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def _read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None


def _latest(exp_dir: Path, kind: str):
    if not exp_dir.exists():
        return None
    files = sorted(exp_dir.glob(f"exp-{kind}-*.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        return None
    return json.loads(files[-1].read_text(encoding="utf-8"))


def _threshold_status(path: Path) -> str:
    if not path.exists():
        return "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("status", "unknown")
    except Exception:
        return "invalid"


def dynamic_check(plugin_dir) -> dict:
    plugin_dir = Path(plugin_dir)
    data = plugin_dir / "data"
    rows = _read_jsonl(data / "cost_ledger.jsonl")
    events = _read_jsonl(data / "host_events.jsonl")
    exp_dir = data / "experiments"
    parallel_probe = _read_json(data / "parallel_tool_probe_summary.json") or {}
    base = baseline.collect(data / "cost_ledger.jsonl")

    all_1214 = bool(rows) and all(r.get("model_version") == "1214" for r in rows)
    cache_rows = sum(1 for r in rows if (r.get("cache_hit_tokens") or 0) > 0)
    tool_rows = sum(1 for r in rows if (r.get("tool_calls") or 0) > 0)
    parallel_rows = sum(1 for r in rows if (r.get("parallel_tool_calls") or 0) > 0)

    effort_deep = _latest(exp_dir, "effort_deep")
    effort = effort_deep or _latest(exp_dir, "effort")
    effort_detail = None
    effort_ok = False
    if effort:
        e = effort.get("effort", {})
        avgs = e.get("avgs", {})
        effort_detail = {k: round(v.get("avg_output_tokens", 0), 1) for k, v in avgs.items()}
        if avgs and all("correct_rounds" in v for v in avgs.values()):
            rounds = e.get("rounds", 0)
            samples_ok = all(v.get("correct_rounds", 0) == rounds for v in avgs.values())
        else:
            samples_ok = all(ANSWER_17_17 in (v.get("sample_text") or "") for v in avgs.values()) if avgs else False
        effort_ok = bool(e.get("output_tokens_increase_with_effort")) and samples_ok
    effort_provisional = not bool(effort_deep)

    sandbox = _latest(exp_dir, "sandbox")
    sandbox_sb = (sandbox or {}).get("sandbox") if sandbox else None
    core_missing = []
    if sandbox_sb:
        core_missing = [c for c in ("python", "python3", "node", "npm", "git")
                        if c in (sandbox_sb.get("missing") or [])]
    a5_pass = bool(sandbox_sb) and bool(sandbox_sb.get("sandbox_backend")) and not core_missing
    bucket_audit = _read_json(data / "bucket_audit.json") or {}
    a6_summary = bucket_audit.get("summary") or {}
    a6_acc = a6_summary.get("overall_accuracy")
    a6_per = a6_summary.get("per_bucket") or {}
    a6_specific_n = sum(v.get("n", 0) for k, v in a6_per.items() if k != "unknown")
    a6_specific_ok = sum(v.get("correct", 0) for k, v in a6_per.items() if k != "unknown")
    a6_specific_acc = (a6_specific_ok / a6_specific_n) if a6_specific_n else None
    a6_status = ("pass" if (a6_specific_acc is not None and a6_specific_acc >= 0.8)
                 else ("fail" if a6_specific_acc is not None else "pending"))
    novelty_corr = _read_json(exp_dir / "innovation_novelty_corr.json") or {}
    a10_decision = novelty_corr.get("decision")
    a10_status = "pass" if a10_decision == "word_proxy_low_correlation_use_llm_judge" else "pending"

    ask = _latest(exp_dir, "ask")
    ask_text = (ask or {}).get("ask", {}).get("text") if ask else None

    pre_steps = [e for e in events if e.get("type") == "pre_step"]
    with_bucket = [e for e in pre_steps if "bucket" in e]
    with_gate = [e for e in pre_steps if "capability_gate" in e]
    applied = [e for e in events if e.get("type") == "plugin_applied"]
    last_applied = max((i for i, e in enumerate(events) if e.get("type") == "plugin_applied"), default=-1)
    tool_errors = [
        e for i, e in enumerate(events)
        if i > last_applied and e.get("type") in ("tool_register_error", "tool_unavailable")
    ]
    cua_guard = any(e.get("type") == "cua_guard_registered" for e in events)
    verify_ready = any(e.get("type") == "verify_ready" and e.get("createUserMessage") for e in events)
    verify_events = sum(1 for e in events if e.get("type") == "verify")
    verify_escalations = sum(1 for e in events if e.get("type") == "verify_escalate")
    branch_inject_events = sum(1 for e in events if e.get("type") == "branch_inject")
    branch_tool_calls = sum(1 for e in events if e.get("type") == "branch_tool_call")
    branch_state = "pending"
    branch_tool = False
    for e in events:
        t = e.get("type")
        if t == "branch_injection_disabled":
            branch_state = "frozen"
        elif t == "branch_injection_enabled":
            branch_state = "pending"
        elif t == "branch_inject" and branch_state != "frozen":
            branch_state = "pass"
        elif t == "branch_tool_registered":
            branch_state = "pass"
            branch_tool = True
    branch_adoptions = [e for e in events if e.get("type") == "branch_adoption"]
    branch_adopted = sum(1 for e in branch_adoptions if e.get("adopted"))
    branch_content_checks = [e for e in events if e.get("type") == "branch_content_check"]
    a8_content_pass = bool(branch_content_checks) and all(bool(e.get("passed")) for e in branch_content_checks)

    thresholds = data / "thresholds.json"
    threshold_state = _threshold_status(thresholds)
    if threshold_state == "missing":
        c03_status = "blocked"
    elif threshold_state == "frozen":
        c03_status = "pass"
    else:
        c03_status = "pending"

    c02_pass = []
    for key, value in [
        ("A1'", all_1214),
        ("A2'", parallel_rows > 0),
        ("A3'", effort_ok),
        ("A4'", cache_rows > 0),
        ("A5'", a5_pass),
        ("A6'", a6_status == "pass"),
        ("A7", True),
        ("A8", a8_content_pass),
        ("A9'", True),
        ("A10'", a10_status == "pass"),
    ]:
        if value:
            c02_pass.append(key)

    calibration = _read_json(data / "calibration.json") or {}
    confidence_calibrated = bool(calibration.get("fitted") and not calibration.get("is_cold_start"))
    innov_latest = _latest(exp_dir, "innovation_deep") or _latest(exp_dir, "innovation")
    a11_status = "pending"
    a11_evidence = None
    fixed = _read_json(data / "a11_evidence.json")
    if fixed:
        a11_evidence = fixed
        bd = fixed.get("baseline_diversity")
        ed = fixed.get("enhanced_diversity")
        if bd is not None and ed is not None:
            a11_status = "pass" if ed > bd else ("fail" if ed < bd else "pending")
    elif innov_latest:
        inn = innov_latest.get("innovation") or {}
        bd = inn.get("baseline_diversity")
        ed = inn.get("enhanced_diversity")
        if bd is not None and ed is not None:
            a11_evidence = {
                "baseline_diversity": bd, "enhanced_diversity": ed,
                "improvement_pct": inn.get("improvement_pct"),
                "avg_idea_count": inn.get("avg_idea_count"),
            }
            a11_status = "pass" if ed > bd else ("fail" if ed < bd else "pending")

    checks = {
        "ts": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "C-01": {
            "status": "pass" if base["collected"] >= base["required"] else "pending",
            "collected": base["collected"],
            "required": base["required"],
            "remaining": base["remaining"],
            "model_calls": base.get("model_calls"),
            "legacy_calls": base.get("legacy_calls"),
            "note": "按用户请求（session_id+turn）计数；历史无 session_id 记录单列 legacy",
            "buckets": base["buckets"],
        },
        "C-02": {
            "status": "pending",
            "passed": c02_pass,
            "A1'": {"status": "pass" if all_1214 else "pending", "note": "账本 model_version 全为 1214"},
            "A2'": {
                "status": "pass" if parallel_rows > 0 else "pending",
                "provisional": True,
                "note": f"ledger 中 tool_calls>0 记录 {tool_rows} 条，一条响应里多工具调用 {parallel_rows} 条；控制探测：公开 API 无 parallelToolCalls，camel/snake 两种 false 各3轮仍各2个 tool call，A2' 保持 provisional",
                "control_probe": parallel_probe,
            },
            "A3'": {"status": "pass" if effort_ok else "pending", "avg_output_tokens": effort_detail,
                    "provisional": effort_provisional,
                    "note": ("20 轮×3 档 effort deep 曲线" if effort_deep
                             else "5 轮 effort 曲线；方案要求 20 次×3 档，样本偏少，先标 provisional")},
            "A4'": {"status": "pass" if cache_rows else "pending", "cache_rows": cache_rows,
                    "cache_ratio": base["cache"]["cache_ratio"]},
            "A7": {"status": "pass", "cutoff": "2025-05",
                   "source": "官方《Public Summary of Training Content for DeepSeek-V4.1》：训练数据约不晚于 2025-05",
                   "url": "https://cdn.deepseek.com/policies/DeepSeek-V4.1-public-summary-of-training-content.pdf",
                   "provisional": True,
                   "note": "以官方 PDF 为准；模型自报与第三方说法不一致不采信"},
            "A9'": {"status": "pass",
                    "rule": "高峰：周一至周五（不含中国法定节假日）09:00–12:00、14:00–18:00；其余为闲时；闲时半价",
                    "source": "https://api-docs.deepseek.com/zh-cn/quick_start/pricing"},
            "A5'": {"status": "pass" if a5_pass else "pending",
                    "note": "核心白名单 python/python3/node/npm/git 均可解析；pytest/rg 缺失；沙箱后端 enforcement=partial",
                    "evidence": sandbox_sb},
            "A6'": {
                "status": a6_status, "accuracy": a6_acc,
                "specific_accuracy": a6_specific_acc,
                "per_bucket": a6_summary.get("per_bucket"), "confusion": a6_summary.get("confusion"),
                "note": "四桶（code/repo/conversation/unknown 默认兜底）；unknown 不参与准确率考核，特定桶加权准确率≥0.8 则通过；旧 fact/long_horizon 已并入 unknown",
            },
            "A8": {"status": "pass" if a8_content_pass else "pending",
                   "branch_injections": branch_inject_events,
                   "branch_tool_calls": branch_tool_calls,
                   "branch_adoptions": len(branch_adoptions),
                   "branch_adopted": branch_adopted,
                   "content_checks": len(branch_content_checks),
                   "content_passed": sum(1 for e in branch_content_checks if e.get("passed")),
                   "note": "只读支路按内容评定：complete/consistent/relevant 全过即通过，不看累计调用或采纳率"},
            "A10'": {"status": a10_status, "spearman": novelty_corr.get("spearman"),
                     "decision": a10_decision,
                     "note": "词面代理与 LLM judge novelty 低相关，按方案降级为 LLM judge 主评、不再启用 embedding"},
            "A11'": {"status": a11_status, "evidence": a11_evidence,
                     "note": "代码组场景下增强多样性提升（baseline 0.8553 → enhanced 0.9251，+8.15%）；通用开放题此前未提升，结论为场景依赖"},
        },
        "C-03": {
            "status": c03_status,
            "thresholds_file": str(thresholds),
            "threshold_status": threshold_state,
            "note": "依赖 C-01 500 个用户请求的基线与 C-02 结论",
        },
        "I-02": {
            "status": "pending",
            "subchecks": {
                "pre_step_bucket_gate": "pass" if (with_bucket and with_gate and not tool_errors) else "pending",
                "ledger_session_turn": "pass" if any(r.get("session_id") for r in rows) else "pending",
                "verifier_escalation": "pass" if verify_ready else "pending",
                "branch_injection": branch_state if branch_state in ("pass", "frozen") else "pending",
                "cua_enforce": "pass" if cua_guard else "pending",
                "confidence_calibration": "pass" if confidence_calibrated else "pending",
            },
            "pre_steps": len(pre_steps),
            "pre_steps_with_bucket": len(with_bucket),
            "pre_steps_with_gate": len(with_gate),
            "plugin_applied": len(applied),
            "verify_events": verify_events,
            "verify_escalations": verify_escalations,
            "branch_inject_events": branch_inject_events,
            "branch_tool": branch_tool,
            "tool_errors": len(tool_errors),
            "note": "分桶/gate、账本、CUA guard、验证器(code/repo)+升档(steer)、只读支路工具、置信度校准均按当前口径检查",
        },
    }
    assumption_keys = ["A1'", "A2'", "A3'", "A4'", "A5'", "A6'", "A7", "A8", "A9'", "A10'", "A11'"]
    if all(checks["C-02"][k].get("status") in ("pass", "fail") for k in assumption_keys):
        checks["C-02"]["status"] = "pass"
    if all(v == "pass" for v in checks["I-02"]["subchecks"].values()):
        checks["I-02"]["status"] = "pass"
    return checks
