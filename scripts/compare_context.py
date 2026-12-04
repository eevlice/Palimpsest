"""Does a translation setting bring the model closer to what the translator approved?

Run: .venv/bin/python scripts/compare_context.py PROJECT.json [--mode eski|yeni|both] [--n 20] [--seed 1]
                                                [--model provider::id] [--effort low] [--out DIR] [--yes]

Takes N random approved paragraphs of a project (a copy is best; the file is only read), translates each again the
way the editor would, but with that paragraph's own approved translation kept out of the context, and measures how
close the new translation is to the approved one: chrF (character n-grams 1-6, beta 2; 0-100, higher is closer) and
the character edit distance over the longer length (0 = identical).

  eski  the context before 7ea32ed: 220-character edges of the paragraphs before and after, the last 4 approved
        pairs before it cut to 80 characters each.
  yeni  today's context (server.build_translation_call): the neighbours whole, the translation of the paragraph
        before, the approved pairs that share terms and names with it.

PAID: without --yes it prints the sample and a cost estimate and stops. With --yes it calls the model; each call and
the totals go to DIR (default: palimpsest-compare in the system temp folder), never to the app's spending log.
"""
import argparse
import datetime
import json
import os
import random
import sys
import tempfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import providers  # noqa: E402
import segtypes  # noqa: E402
import server  # noqa: E402


# ---------------------------------------------------------------- similarity

def chrf(hyp, ref, n=6, beta=2.0):
    """chrF on characters with spaces removed (as sacrebleu does), averaged over n-gram orders 1..n."""
    h, r = "".join(hyp.split()), "".join(ref.split())
    precs, recs = [], []
    for k in range(1, n + 1):
        hc = Counter(h[i:i + k] for i in range(len(h) - k + 1))
        rc = Counter(r[i:i + k] for i in range(len(r) - k + 1))
        if not hc or not rc:
            continue
        hit = sum((hc & rc).values())
        precs.append(hit / sum(hc.values()))
        recs.append(hit / sum(rc.values()))
    if not precs:
        return 100.0 if h == r else 0.0
    p, rc = sum(precs) / len(precs), sum(recs) / len(recs)
    if p + rc == 0:
        return 0.0
    b2 = beta * beta
    return 100 * (1 + b2) * p * rc / (b2 * p + rc)


def edit_ratio(a, b):
    """Levenshtein distance over the longer length: 0 identical, 1 nothing in common."""
    if a == b:
        return 0.0
    if not a or not b:
        return 1.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] / max(len(a), len(b))


# ---------------------------------------------------------------- the editor's payload, without the paragraph's own translation

def seg_kind(P, j):
    return segtypes.seg_type(P["segments"][j] or "")["type"]


def neighbor_index(P, i, d):
    j = i + d
    while 0 <= j < len(P["segments"]):
        if seg_kind(P, j) not in ("footnote", "image"):
            return j
        j += d
    return -1


def approved(P, j):
    return bool(P["approved"][j] and P["finals"][j])


def payload(P, i, model, effort):
    b, a = neighbor_index(P, i, -1), neighbor_index(P, i, 1)
    memory = [[j, P["segments"][j], P["finals"][j]] for j in range(len(P["segments"]))
              if j != i and approved(P, j) and seg_kind(P, j) not in ("image", "footnote")]
    return {
        "model": model, "effort": effort, "source_lang": P.get("source_lang", "English"),
        "target_lang": P.get("target_lang", "Turkish"), "synopsis": P.get("synopsis", ""),
        "terms": P.get("terms", ""), "rules": P.get("rules", "") or "", "style_sample": P.get("style", ""),
        "text": P["segments"][i], "before": P["segments"][b] if b >= 0 else "",
        "after": P["segments"][a] if a >= 0 else "", "memory": memory,
        "before_tr": (P["finals"][b] or "") if b >= 0 else "",
    }


def _edge(text, chars, from_end):
    if len(text) <= chars:
        return text
    if from_end:
        cut = text[-chars:]
        sp = cut.find(" ")
        return ("…" + cut[sp + 1:]) if sp != -1 else ("…" + cut)
    cut = text[:chars]
    sp = cut.rfind(" ")
    return (cut[:sp] + "…") if sp != -1 else (cut + "…")


def legacy_per_call(d, i, text):
    """The per-call part as /translate_simple built it before 7ea32ed (kept here only to compare against)."""
    P_memory = [m for m in d["memory"] if m[0] < i][-4:]
    lines = []
    for _, s, f in P_memory:
        s, f = segtypes.strip_for_context(s or ""), segtypes.strip_for_context(f or "")
        if s and f:
            lines.append(s[:80] + " => " + f[:80])
    before = segtypes.strip_for_context(d["before"] or "")
    after = segtypes.strip_for_context(d["after"] or "")
    parts = []
    if lines:
        parts.append("EARLIER APPROVED TRANSLATIONS (match these):\n" + "\n".join(lines))
    if before:
        parts.append(f"PRECEDING TEXT (context only, do NOT translate):\n{_edge(before, 220, True)}")
    if after:
        parts.append(f"FOLLOWING TEXT (context only, do NOT translate):\n{_edge(after, 220, False)}")
    parts.append(f"Translate ONLY the SEGMENT below into {d['target_lang']}. "
                 f"Follow the brief, term sheet, rules, and style. "
                 f"Output ONLY the translation.\n\nSEGMENT:\n{text}")
    return "\n\n".join(parts)


def build(P, i, mode, model, effort):
    d = payload(P, i, model, effort)
    raw = d["text"].strip()
    src_type = segtypes.seg_type(raw)
    text, refs = segtypes.to_prompt(raw)
    text = text.strip()
    system_text, standing, per_call = server.build_translation_call(d, text, src_type)
    if mode == "eski":
        per_call = legacy_per_call(d, i, text)
    return system_text, standing, per_call, text, refs, src_type


def sample(P, n, seed):
    pool = [i for i in range(len(P["segments"]))
            if approved(P, i) and seg_kind(P, i) == "para" and len(P["finals"][i].strip()) >= 40]
    rng = random.Random(seed)
    return sorted(rng.sample(pool, min(n, len(pool)))), len(pool)


# ---------------------------------------------------------------- estimate, run

def tok(s):
    return max(1, len(s) // 4)        # rough: about 4 characters a token


def estimate(P, idx, modes, provider, model, effort):
    total = 0.0
    for mode in modes:
        for k, i in enumerate(idx):
            system_text, standing, per_call, *_ = build(P, i, mode, f"{provider}::{model}", effort)
            cached = tok(system_text) + tok(standing)
            tokens = {"input": tok(per_call), "output": int(tok(P["finals"][i]) * 1.6) + 250,  # Turkish + thinking
                      "cache_read": cached if k else 0, "cache_write": 0 if k else cached}
            total += providers.compute_cost(provider, model, tokens)
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--mode", choices=("eski", "yeni", "both"), default="both")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--model", default="")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--out", default=os.path.join(tempfile.gettempdir(), "palimpsest-compare"))
    ap.add_argument("--yes", action="store_true", help="make the paid calls")
    a = ap.parse_args()

    with open(a.project, encoding="utf-8") as f:
        P = json.load(f)
    provider, model = server.parse_model_key(a.model or P.get("model", ""))
    modes = ["eski", "yeni"] if a.mode == "both" else [a.mode]
    idx, pool = sample(P, a.n, a.seed)
    est = estimate(P, idx, modes, provider, model, a.effort)
    print(f"{P.get('name', '')}: {len(idx)} of {pool} approved paragraphs (seed {a.seed}), "
          f"{provider}::{model} effort {a.effort}, modes {'+'.join(modes)}")
    print(f"estimated cost: ${est:.3f} ({len(idx) * len(modes)} calls)")
    if not a.yes:
        print("no calls made; add --yes to run")
        return

    os.makedirs(a.out, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    log = open(os.path.join(a.out, f"calls-{stamp}.jsonl"), "a", encoding="utf-8")
    results, spent = {m: [] for m in modes}, 0.0
    for mode in modes:
        for i in idx:
            system_text, standing, per_call, text, refs, src_type = build(P, i, mode, f"{provider}::{model}", a.effort)
            out, cost, tokens = providers.call(provider, model, system_text, standing, per_call, effort=a.effort)
            final, _ = segtypes.from_model(out, text, refs, src_type)
            if P.get("typography", True) and P.get("target_lang", "Turkish").lower().startswith(("turk", "türk")):
                final = server.turkish_typography(final)
            ref = P["finals"][i]
            r = {"seg": i, "chrf": round(chrf(final, ref), 2), "edit": round(edit_ratio(final, ref), 4),
                 "cost": cost, "tokens": tokens, "translation": final}
            results[mode].append(r)
            spent += cost
            log.write(json.dumps({"mode": mode, **r}, ensure_ascii=False) + "\n")
            log.flush()
            print(f"  {mode} ¶{i}: chrF {r['chrf']:.1f}  edit {r['edit']:.3f}  ${cost:.4f}")

    summary = {m: {"n": len(rs), "chrf": sum(r["chrf"] for r in rs) / len(rs),
                   "edit": sum(r["edit"] for r in rs) / len(rs), "cost": sum(r["cost"] for r in rs)}
               for m, rs in results.items() if rs}
    if len(modes) == 2:
        pairs = list(zip(results["eski"], results["yeni"]))
        summary["yeni_closer"] = sum(y["chrf"] > e["chrf"] for e, y in pairs)
        summary["eski_closer"] = sum(e["chrf"] > y["chrf"] for e, y in pairs)
    with open(os.path.join(a.out, f"summary-{stamp}.json"), "w", encoding="utf-8") as f:
        json.dump({"project": P.get("name", ""), "model": f"{provider}::{model}", "effort": a.effort,
                   "seed": a.seed, "segments": idx, "summary": summary}, f, ensure_ascii=False, indent=1)
    for m in modes:
        s = summary[m]
        print(f"{m}: chrF {s['chrf']:.1f}  edit {s['edit']:.3f}  ${s['cost']:.3f}")
    if len(modes) == 2:
        print(f"closer to the approved text: yeni {summary['yeni_closer']}, eski {summary['eski_closer']}"
              f" (of {len(idx)})")
    print(f"spent ${spent:.3f}; details in {a.out}")


if __name__ == "__main__":
    main()
