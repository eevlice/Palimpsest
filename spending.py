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


def log_call(project_id, project_name, provider, model, effort, tokens, cost, kind=None, ms=None, paras=None,
             batch=False):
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
    if paras:
        entry["paras"] = paras          # short paragraphs translated together in this one call
    if batch:
        entry["batch"] = True           # a Message Batch request (gece modu): half price, no duration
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
        # night-mode (Message Batch) calls get a row of their own: half price, so they are told apart
        key = (r.get("provider", "?"), r.get("model", "?"), bool(r.get("batch")))
        agg = by_model.setdefault(key, {
            "provider": key[0], "model": key[1], "batch": key[2], "calls": 0, "cost": 0.0,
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
# batch translation sends its first call alone since 6df81e9: call times before it were measured three at a time
TIMED_FROM = "2026-12-07T14:09"
# fewer logged calls than this and the estimate falls back to a typical paragraph
ESTIMATE_MIN = 10


def translation_average(provider, model):
    """What one paragraph's translation costs and takes with this model, for the batch estimate: the mean cost and
    the median duration per paragraph of the translation calls (marked kind "translate"; a group call counts as its
    paragraphs, its cost and its duration shared by them; night (batch) calls are left out). Only code that marks the kind also
    counts the uncached input, so unmarked calls are left out even after COST_FIXED_AT (a server started before
    the fix keeps logging them under-counted). Returns {"n", "cost", "ms_n", "ms"}; cost/ms None below ESTIMATE_MIN."""
    costs, times = [], []
    for r in _read_all():
        if r.get("provider") != provider or r.get("model") != model or r.get("kind") != "translate" or r.get("batch"):
            continue
        ts = r.get("ts") or ""
        n = r.get("paras") or 1
        if ts >= COST_FIXED_AT:
            costs.extend([(r.get("cost", 0) or 0) / n] * n)        # a group call: its cost shared by its paragraphs
        if ts >= TIMED_FROM and r.get("ms"):
            times.extend([r["ms"] / n] * n)
    times.sort()
    k = len(times)
    median = (times[k // 2] if k % 2 else (times[k // 2 - 1] + times[k // 2]) / 2) if k else None
    return {"n": len(costs), "cost": sum(costs) / len(costs) if len(costs) >= ESTIMATE_MIN else None,
            "ms_n": k, "ms": median if k >= ESTIMATE_MIN else None}
