# -*- coding: utf-8 -*-
"""CLI：python -m plugin1214 <command>"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from .store import Store, DEFAULT_DB
from .seed import seed_all
from . import ingest
from . import baseline
from . import checks


def _read_json_arg(value: str):
    if value == "-":
        return json.load(sys.stdin)
    return json.loads(Path(value).read_text(encoding="utf-8"))


def _print(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def _split_tags(value):
    if not value:
        return []
    return [t.strip() for t in value.split(",") if t.strip()]


def cmd_code_add(store, args):
    if args.json:
        data = _read_json_arg(args.json)
    else:
        if not args.title or not args.purpose:
            raise SystemExit("code add 需要 --title 和 --purpose，或用 --json")
        files = []
        for f in args.file or []:
            p = Path(f)
            files.append({"path": str(p), "content": p.read_text(encoding="utf-8")})
        if args.content:
            files.append({"path": args.path or "inline", "content": args.content})
        data = {
            "title": args.title,
            "purpose": args.purpose,
            "language": args.language,
            "source_kind": args.kind,
            "source_url": args.source_url,
            "source_repo": args.source_repo,
            "license": args.license,
            "trust_level": args.trust,
            "status": args.status,
            "tags": _split_tags(args.tags),
            "files": files,
        }
    print(store.add_code(data, replace=args.replace))


def cmd_code_list(store, args):
    rows = store.list_codes(query=args.query, status=args.status, tag=args.tag, limit=args.limit)
    if args.json:
        _print(rows)
        return
    if not rows:
        print("(空)")
        return
    for r in rows:
        print(f"{r['id']}  [{r['status']}]  {r['title']}  "
              f"(success={r.get('success_count', 0)} failure={r.get('failure_count', 0)})")


def cmd_code_show(store, args):
    row = store.get_code(args.code_id)
    if not row:
        raise SystemExit(f"code 不存在: {args.code_id}")
    _print(row)


def cmd_code_annotate(store, args):
    oid = store.annotate_outcome(
        args.code_id, args.result, args.task,
        source=args.source, evidence=args.evidence, notes=args.notes,
    )
    _print({"outcome_id": oid, "code_id": args.code_id, "result": args.result})


def cmd_idea_add(store, args):
    if args.json:
        data = _read_json_arg(args.json)
    else:
        if not args.title or not args.key_insight:
            raise SystemExit("idea add 需要 --title 和 --key-insight，或用 --json")
        data = {
            "title": args.title,
            "kind": args.kind,
            "code_ids": args.code or [],
            "problem_context": args.problem_context or "",
            "constraints": _split_tags(args.constraints),
            "key_insight": args.key_insight,
            "reasoning_path": _split_tags(args.reasoning_path),
            "core_mechanism": args.core_mechanism or "",
            "trade_offs": _split_tags(args.trade_offs),
            "evidence": _split_tags(args.evidence),
            "verified_by": args.verified_by,
            "confidence": args.confidence,
            "source_url": args.source_url,
            "source_repo": args.source_repo,
            "license": args.license,
            "novelty_type": args.novelty_type,
            "tags": _split_tags(args.tags),
        }
    print(store.add_idea(data, replace=args.replace))


def cmd_idea_list(store, args):
    rows = store.list_ideas(query=args.query, kind=args.kind, code_id=args.code, tag=args.tag, limit=args.limit)
    if args.json:
        _print(rows)
        return
    if not rows:
        print("(空)")
        return
    for r in rows:
        print(f"{r['id']}  [{r['kind']}]  {r['title']}")


def cmd_idea_show(store, args):
    row = store.get_idea(args.idea_id)
    if not row:
        raise SystemExit(f"idea 不存在: {args.idea_id}")
    _print(row)


def cmd_ingest_file(store, args):
    cid = ingest.import_file(
        store, args.path,
        title=args.title, purpose=args.purpose, language=args.language,
        source_url=args.source_url, license=args.license, status=args.status,
        tags=_split_tags(args.tags), allow_external=args.allow_external,
    )
    print(cid)


def cmd_ingest_dir(store, args):
    ids = ingest.import_directory(
        store, args.path, purpose=args.purpose, tags=_split_tags(args.tags),
        recursive=not args.no_recursive, max_files=args.limit,
        allow_external=args.allow_external,
    )
    print(json.dumps({"imported": len(ids), "ids": ids}, ensure_ascii=False))


def cmd_ingest_url(store, args):
    cid = ingest.import_url(
        store, args.url, title=args.title, purpose=args.purpose,
        language=args.language, license=args.license, source_repo=args.source_repo,
        tags=_split_tags(args.tags), timeout=args.timeout,
    )
    print(cid)


def cmd_baseline(store, args):
    ledger_path = args.ledger or (Path(store.db_path).parent / "cost_ledger.jsonl")
    result = baseline.collect(ledger_path, required=args.required)
    _print(result)
    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_check(store, args):
    plugin_dir = Path(store.db_path).resolve().parent.parent
    result = checks.dynamic_check(plugin_dir)
    _print(result)
    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_audit_buckets(store, args):
    """导出分桶人工复核表（bucket_samples.csv）。

    用途：pre_step 的分桶结果（rule / llm / llm_cached）仅用于自动路由；
    这里把最近样本连同 text_preview 导出，给人在 label 列填正确桶，
    之后可用于评估分桶准确率或重拟合规则。label 列由人工填写，代码不自动判定。
    """
    data_dir = Path(store.db_path).resolve().parent
    events_path = data_dir / "host_events.jsonl"
    pre = []
    if events_path.exists():
        for line in events_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            e = json.loads(line)
            if e.get("type") == "pre_step" and "text_preview" in e:
                pre.append(e)
    seen = set()
    rows = []
    for e in reversed(pre):
        key = (e.get("sessionId"), e.get("turn"), e.get("bucket"), e.get("text_preview"))
        if key in seen:
            continue
        seen.add(key)
        rows.append(e)
        if len(rows) >= args.limit:
            break
    rows.reverse()
    out = Path(args.out) if args.out else (data_dir / "bucket_samples.csv")
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ts", "session_id", "turn", "bucket", "bucket_source", "text_preview", "label"])
        for e in rows:
            w.writerow([e.get("ts"), e.get("sessionId"), e.get("turn"), e.get("bucket"),
                        e.get("bucket_source"), e.get("text_preview"), ""])
    print(out, len(rows))


def cmd_audit_innovation(store, args):
    """跑创新候选的多层自动校验并导出人工确认表。

    用途：先做数量/格式/去重/每条维度/整体覆盖 5 层自动校验，
    只有通过（auto_pass）的候选进入 innovation_review.csv 供人工做最后确认；
    人工评分列留空，由人填写。详见 docs/HUMAN_REVIEW.md。
    """
    from . import innovation_audit
    exp_dir = Path(store.db_path).resolve().parent / "experiments"
    summary = innovation_audit.run(exp_dir)
    _print(summary)


def cmd_ingest_innovation(store, args):
    """把 auto_pass 的创新候选收录进思路库（标记 pending_human，人工确认最后做）。"""
    from . import idea_ingest
    exp_dir = Path(store.db_path).resolve().parent / "experiments"
    _print(idea_ingest.collect(store, exp_dir, code_id=getattr(args, "code", None)))


def cmd_review_code(store, args):
    """代码库定时复查：语法/空文件/占位标记/失败证据/重复病灶组；写 data/code_review.json。"""
    from . import code_review
    _print(code_review.review(store, apply=not getattr(args, "dry_run", False)))


def cmd_audit_novelty(store, args):
    """A10'：LLM judge 新颖度与词面唯一性代理的相关性；写 innovation_novelty_corr.json。"""
    from . import novelty_audit
    exp_dir = Path(store.db_path).resolve().parent / "experiments"
    _print(novelty_audit.run(exp_dir))


def cmd_calibrate(store, args):
    """I-02 置信度校准：读取 calibration_pairs.jsonl 并写 calibration.json。"""
    from . import calibration
    _print(calibration.run(Path(store.db_path).resolve().parent))


def cmd_analyze_diversity(store, args):
    """隔离多样性实验分析：Vendi / 父组合覆盖 / 机制轴覆盖 + 方向判定。"""
    from . import diversity_lab
    exp_dir = Path(store.db_path).resolve().parent / "experiments"
    _print(diversity_lab.run(exp_dir))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="plugin1214", description="1214 插件代码库 / 思路库")
    p.add_argument("--db", default=str(DEFAULT_DB), help="SQLite 路径（默认 data/library.db）")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="初始化数据库")
    sub.add_parser("seed", help="写入内置种子数据")
    sub.add_parser("stats", help="统计")

    bl = sub.add_parser("baseline", help="统计 1214 基线进度（默认目标 500 条）")
    bl.add_argument("--ledger")
    bl.add_argument("--required", type=int, default=500)
    bl.add_argument("--out")
    bl.set_defaults(func=cmd_baseline)

    ch = sub.add_parser("check", help="动态检查 C-01 / C-02 / C-03 / I-02")
    ch.add_argument("--out")
    ch.set_defaults(func=cmd_check)

    ab = sub.add_parser("audit-buckets", help="导出待人工复核的任务分桶样本 CSV")
    ab.add_argument("--limit", type=int, default=200)
    ab.add_argument("--out")
    ab.set_defaults(func=cmd_audit_buckets)

    ai = sub.add_parser("audit-innovation", help="导出创新实验的人工评审 CSV")
    ai.add_argument("--out")
    ai.set_defaults(func=cmd_audit_innovation)

    ii = sub.add_parser("ingest-innovation", help="把已通过自动校验的创新候选收录进思路库")
    ii.add_argument("--code", help="关联的 code_id（给了就按 reverse_derived 关联该代码组）")
    ii.set_defaults(func=cmd_ingest_innovation)

    rc = sub.add_parser("review-code", help="代码库定时复查（语法/占位/失败证据/重复病灶组）")
    rc.add_argument("--dry-run", action="store_true")
    rc.set_defaults(func=cmd_review_code)

    an = sub.add_parser("audit-novelty", help="A10' 新颖度指标相关性检查")
    an.set_defaults(func=cmd_audit_novelty)

    cal = sub.add_parser("calibrate", help="I-02 置信度校准")
    cal.set_defaults(func=cmd_calibrate)

    dv = sub.add_parser("analyze-diversity", help="分析隔离多样性实验（Vendi / 父组合 / 机制轴）")
    dv.set_defaults(func=cmd_analyze_diversity)

    code = sub.add_parser("code", help="代码库操作")
    csub = code.add_subparsers(dest="action", required=True)
    ca = csub.add_parser("add", help="新增代码组（--json 或 --title/--purpose + --file/--content）")
    ca.add_argument("--json")
    ca.add_argument("--title")
    ca.add_argument("--purpose")
    ca.add_argument("--language")
    ca.add_argument("--kind", default="workspace")
    ca.add_argument("--source-url")
    ca.add_argument("--source-repo")
    ca.add_argument("--license")
    ca.add_argument("--status", default="experimental")
    ca.add_argument("--trust", default="unverified")
    ca.add_argument("--tags")
    ca.add_argument("--file", action="append")
    ca.add_argument("--content")
    ca.add_argument("--path")
    ca.add_argument("--replace", action="store_true")
    ca.set_defaults(func=cmd_code_add)

    cl = csub.add_parser("list")
    cl.add_argument("--query")
    cl.add_argument("--status")
    cl.add_argument("--tag")
    cl.add_argument("--limit", type=int, default=200)
    cl.add_argument("--json", action="store_true")
    cl.set_defaults(func=cmd_code_list)

    cs = csub.add_parser("show")
    cs.add_argument("code_id")
    cs.set_defaults(func=cmd_code_show)

    co = csub.add_parser("annotate", help="追加成功源 / 失败源")
    co.add_argument("code_id")
    co.add_argument("--result", required=True, choices=["success", "failure"])
    co.add_argument("--task", required=True)
    co.add_argument("--source")
    co.add_argument("--evidence")
    co.add_argument("--notes")
    co.set_defaults(func=cmd_code_annotate)

    idea = sub.add_parser("idea", help="思路库操作")
    isub = idea.add_subparsers(dest="action", required=True)
    ia = isub.add_parser("add")
    ia.add_argument("--json")
    ia.add_argument("--title")
    ia.add_argument("--kind", default="reverse_derived",
                    choices=["reverse_derived", "open_source_core", "manual"])
    ia.add_argument("--code", action="append", help="关联 code_id，可多次")
    ia.add_argument("--problem-context")
    ia.add_argument("--constraints")
    ia.add_argument("--key-insight")
    ia.add_argument("--reasoning-path")
    ia.add_argument("--core-mechanism")
    ia.add_argument("--trade-offs")
    ia.add_argument("--evidence")
    ia.add_argument("--verified-by")
    ia.add_argument("--confidence", type=float, default=0.5)
    ia.add_argument("--source-url")
    ia.add_argument("--source-repo")
    ia.add_argument("--license")
    ia.add_argument("--novelty-type")
    ia.add_argument("--tags")
    ia.add_argument("--replace", action="store_true")
    ia.set_defaults(func=cmd_idea_add)

    il = isub.add_parser("list")
    il.add_argument("--query")
    il.add_argument("--kind")
    il.add_argument("--code")
    il.add_argument("--tag")
    il.add_argument("--limit", type=int, default=200)
    il.add_argument("--json", action="store_true")
    il.set_defaults(func=cmd_idea_list)

    ish = isub.add_parser("show")
    ish.add_argument("idea_id")
    ish.set_defaults(func=cmd_idea_show)

    imp = sub.add_parser("import", help="导入 JSONL（codes / ideas）")
    imp.add_argument("path")
    imp.add_argument("--replace", action="store_true")
    imp.set_defaults(func=lambda store, a: _print(store.import_jsonl(a.path, replace=a.replace)))

    exp = sub.add_parser("export", help="导出 JSONL 到目录")
    exp.add_argument("out_dir")
    exp.add_argument("--only", choices=["codes", "ideas"])
    exp.set_defaults(func=lambda store, a: _print(
        store.export_jsonl(a.out_dir, kinds=((a.only,) if a.only else ("codes", "ideas")))))

    ing = sub.add_parser("ingest", help="导入本地文件/目录/URL")
    isub2 = ing.add_subparsers(dest="action", required=True)

    f = isub2.add_parser("file")
    f.add_argument("path")
    f.add_argument("--purpose", required=True)
    f.add_argument("--title")
    f.add_argument("--language")
    f.add_argument("--source-url")
    f.add_argument("--license")
    f.add_argument("--status", default="experimental")
    f.add_argument("--tags")
    f.add_argument("--allow-external", action="store_true")
    f.set_defaults(func=cmd_ingest_file)

    d = isub2.add_parser("dir")
    d.add_argument("path")
    d.add_argument("--purpose", required=True)
    d.add_argument("--tags")
    d.add_argument("--limit", type=int, default=50)
    d.add_argument("--no-recursive", action="store_true")
    d.add_argument("--allow-external", action="store_true")
    d.set_defaults(func=cmd_ingest_dir)

    u = isub2.add_parser("url")
    u.add_argument("url")
    u.add_argument("--title", required=True)
    u.add_argument("--purpose", required=True)
    u.add_argument("--language")
    u.add_argument("--license")
    u.add_argument("--source-repo")
    u.add_argument("--tags")
    u.add_argument("--timeout", type=int, default=30)
    u.set_defaults(func=cmd_ingest_url)

    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = Store(args.db)
    try:
        if args.cmd == "init":
            print(str(store.db_path))
        elif args.cmd == "seed":
            _print(seed_all(store, replace=True))
        elif args.cmd == "stats":
            _print(store.stats())
        else:
            args.func(store, args)
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
