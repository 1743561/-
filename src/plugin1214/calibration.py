# -*- coding: utf-8 -*-
"""I-02 置信度校准：读取校准问答对，拟合分箱校准器并写 data/calibration.json。"""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

from .quality import ConfidenceCalibrator


def run(data_dir) -> dict:
    data_dir = Path(data_dir)
    pair_file = data_dir / "calibration_pairs.jsonl"
    if not pair_file.exists():
        raise SystemExit("缺少 calibration_pairs.jsonl，先运行 enhancer_experiment {suite:\"confidence\"}")
    rows = []
    for line in pair_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    pairs = [(float(r.get("confidence", 0.5)), bool(r.get("correct"))) for r in rows]
    cal = ConfidenceCalibrator(min_samples=30)
    fitted = cal.fit(pairs)
    out = {
        "ts": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "n": len(pairs),
        "accuracy": (sum(1 for _, ok in pairs if ok) / len(pairs)) if pairs else None,
        "mean_confidence": (sum(c for c, _ in pairs) / len(pairs)) if pairs else None,
        "ece": cal.ece,
        "is_cold_start": cal.is_cold_start,
        "fitted": fitted,
        "note": "ConfidenceCalibrator(min_samples=30, n_bins=5)；校准问答来自 enhancer_experiment confidence 套件",
    }
    (data_dir / "calibration.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out
