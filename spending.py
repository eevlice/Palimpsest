#!/usr/bin/env python3
"""
Append-only spending log across all projects and providers.

~/.palimpsest/spending.jsonl - one JSON object per line, one line per API call.
Lives next to keys.py's config dir so it survives project re-clones too.
"""

import os
import json
import datetime

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".palimpsest")
LOG_FILE = os.path.join(CONFIG_DIR, "spending.jsonl")

MAX_RECENT = 500


def log_call(project_id, project_name, provider, model, effort, tokens, cost, kind=None, ms=None):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    entry = {
        "ts": datetime.datetime.now().isoformat(timespec="seconds"),
        "project_id": project_id,
        "project_name": project_name,
        "provider": provider,
        "model": model,
        "effort": effort,
        "tokens": tokens,
        "cost": cost,
    }
    if kind:
        entry["kind"] = kind            # "translate": one paragraph's translation call
    if ms is not None:
        entry["ms"] = int(ms)           # how long the call took
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _read_all():
    if not os.path.exists(LOG_FILE):
        return []
    out = []
    with open(LOG_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return out


def summary():
    """Aggregated totals by (provider, model), plus a grand total and recent calls."""
    rows = _read_all()
    by_model = {}
    total_cost = 0.0
    total_calls = 0
    for r in rows:
        key = (r.get("provider", "?"), r.get("model", "?"))
        agg = by_model.setdefault(key, {
            "provider": key[0], "model": key[1], "calls": 0, "cost": 0.0,
            "input": 0, "output": 0, "cache_read": 0, "cache_write": 0,
        })
        agg["calls"] += 1
        agg["cost"] += r.get("cost", 0) or 0
        tk = r.get("tokens") or {}
        agg["input"] += tk.get("input", 0) or 0
        agg["output"] += tk.get("output", 0) or 0
        agg["cache_read"] += tk.get("cache_read", 0) or 0
        agg["cache_write"] += tk.get("cache_write", 0) or 0
        total_cost += r.get("cost", 0) or 0
        total_calls += 1

    by_model_list = sorted(by_model.values(), key=lambda x: x["cost"], reverse=True)
    for row in by_model_list:
        row["cost"] = round(row["cost"], 6)

    return {
        "total_cost": round(total_cost, 6),
        "total_calls": total_calls,
        "by_model": by_model_list,
        "recent": rows[-MAX_RECENT:][::-1],
    }


# Anthropic calls logged before this moment left the uncached input out of their cost (fixed in 69fc175)
COST_FIXED_AT = "2026-12-04T13:14"


def translation_average(provider, model):
    """What one paragraph's translation has cost and taken with this model: the mean cost of the translation calls
    logged since COST_FIXED_AT (marked kind "translate"; before the mark existed, a call of a project with an effort
    set, which setup and glossary calls never have), and the mean duration of those that carry one.
    Returns {"n", "cost", "ms_n", "ms"}; cost/ms None without data."""
    costs, times = [], []
    for r in _read_all():
        if r.get("provider") != provider or r.get("model") != model or (r.get("ts") or "") < COST_FIXED_AT:
            continue
        kind = r.get("kind")
        if kind == "translate" or (kind is None and r.get("project_id") not in ("", None, "compare_context")
                                   and r.get("effort", "off") != "off"):
            costs.append(r.get("cost", 0) or 0)
            if r.get("ms"):
                times.append(r["ms"])
    return {"n": len(costs), "cost": sum(costs) / len(costs) if costs else None,
            "ms_n": len(times), "ms": sum(times) / len(times) if times else None}
