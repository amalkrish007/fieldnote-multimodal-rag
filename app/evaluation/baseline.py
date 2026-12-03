from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import settings


def load_baseline(baseline_dir: str | Path | None = None) -> dict[str, Any]:
    root = Path(baseline_dir) if baseline_dir else settings.project_root / "data" / "evaluation" / "baseline"
    pointer = root / "baseline_pointer.json"
    summary = root / "evaluation_summary.json"
    config = root / "evaluation_config.json"
    if not summary.exists():
        raise FileNotFoundError(f"No baseline summary found at {summary}")
    return {
        "pointer": json.loads(pointer.read_text(encoding="utf-8")) if pointer.exists() else None,
        "summary": json.loads(summary.read_text(encoding="utf-8")),
        "config": json.loads(config.read_text(encoding="utf-8")) if config.exists() else None,
        "baseline_dir": str(root),
    }


def compare_to_baseline(
    current_summary: dict[str, Any],
    *,
    baseline_dir: str | Path | None = None,
) -> dict[str, Any]:
    baseline = load_baseline(baseline_dir)
    base_summary = baseline["summary"]
    deltas: dict[str, Any] = {"retrieval": {}, "answer": {}, "latency_ms": {}}

    for section in ("retrieval", "answer"):
        for key, base_value in (base_summary.get(section) or {}).items():
            current_value = (current_summary.get(section) or {}).get(key)
            if isinstance(base_value, (int, float)) and isinstance(current_value, (int, float)):
                deltas[section][key] = {
                    "baseline": base_value,
                    "current": current_value,
                    "delta": current_value - base_value,
                }

    for key in ("average", "p50", "p95", "total_evaluation_ms"):
        base_value = (base_summary.get("latency_ms") or {}).get(key)
        current_value = (current_summary.get("latency_ms") or {}).get(key)
        if isinstance(base_value, (int, float)) and isinstance(current_value, (int, float)):
            deltas["latency_ms"][key] = {
                "baseline": base_value,
                "current": current_value,
                "delta": current_value - base_value,
            }

    return {
        "baseline_dir": baseline["baseline_dir"],
        "deltas": deltas,
    }
