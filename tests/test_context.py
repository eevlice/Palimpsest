"""Run: python3 -I tests/test_context.py   (synthetic text only; a temporary HOME; no model calls)

What goes to the model with each paragraph (the nearest approved pairs before it, cut short; edges of the paragraphs
before and after); Turkish typography; a note of the model's in its answer asked away once."""
import os
import sys
import tempfile

HOME = tempfile.mkdtemp(prefix="palimpsest-test-")
os.environ["HOME"] = HOME
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import server

failed = 0


def check(name, cond, extra=""):
    global failed
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(extra)))
    if not cond:
        failed += 1


pairs = [
    ["The weather turned grey over the quiet harbour that morning, and nobody went out to the boats at all.", "O sabah sessiz limanın üstünde hava griye döndü."],
    ["Marlow climbed the stairs of the lighthouse.", "Marlow deniz fenerinin merdivenlerini çıktı."],
    ["Nobody spoke about the tide that season.", "O mevsim kimse gelgitten söz etmedi."],
    ["A short line.", "Kısa bir satır."],
    ["Bread and butter were laid on the table.", "Masaya ekmek ve tereyağı kondu."],
]
text = "Later Marlow asked whether the tide would rise again."
before = "The first paragraph is long enough to be cut at its edge. " * 8
after = "The next paragraph is also long and loses its end here. " * 8
per = server.build_per_call("Turkish", text, before, after, pairs)
check("per call: the last 4 pairs, each side cut to 80 characters",
      "The weather" not in per and "Marlow climbed the stairs of the lighthouse. => Marlow deniz" in per
      and "Bread and butter" in per, per[:500])
check("per call: neighbours as 220-character edges", before not in per and after not in per and "…" in per)
check("per call: the segment comes last", per.rstrip().endswith(text))
d = {"text": text, "before": before, "after": after, "memory": pairs, "target_lang": "Turkish"}
_, _, from_payload = server.build_translation_call(d, text, {"type": "para"})
check("the payload builds the same per-call part", from_payload == per)

# mechanical Turkish typography
T = server.turkish_typography
check("typography: straight double quotes open and close as “ ”", T('O "evet" dedi.') == "O “evet” dedi.", T('O "evet" dedi.'))
check("typography: single quotes inside as ‘ ’, an apostrophe between letters as ’",
      T("“Bana 'git' dedi,” İstanbul'da.") == "“Bana ‘git’ dedi,” İstanbul’da.", T("“Bana 'git' dedi,” İstanbul'da."))
check("typography: three dots one character; a quote after a dash or a bracket opens",
      T('Bekle... —"Hayır" (\'belki\')') == "Bekle… —“Hayır” (‘belki’)", T('Bekle... —"Hayır" (\'belki\')'))
check("typography: footnote labels and plain text untouched", T("Bir not[^b1-2] burada.") == "Bir not[^b1-2] burada.")


# style examples: in the cached block, whole; an approved pair of the book replaces the nearest approved pairs
free = {"src": "", "tgt": "Rüzgâr dindi; köy uykuya daldı, yalnız köpekler havladı."}
book = {"src": "The wind dropped and the [^n1-1]village slept.", "tgt": "Rüzgâr dindi, köy uyudu."}
_, st, per_free = server.build_translation_call({**d, "style_examples": [free]}, text, {"type": "para"})
check("style: one example written by hand goes as the single style sample always went",
      "STYLE TO MATCH:\n" + free["tgt"] in st and "Example" not in st and "EARLIER APPROVED" in per_free)
_, st_old, _ = server.build_translation_call({**d, "style_sample": free["tgt"]}, text, {"type": "para"})
check("style: an old client's style_sample gives the same block", st_old == st)
_, st, per_book = server.build_translation_call({**d, "style_examples": [free, book]}, text, {"type": "para"})
check("style: a book pair goes whole, source and translation, references stripped",
      "English: The wind dropped and the village slept.\nTurkish: Rüzgâr dindi, köy uyudu." in st and "Example 1:\n" in st, st)
check("style: with a book pair the nearest approved pairs stay out", "EARLIER APPROVED" not in per_book)
_, st, _ = server.build_translation_call({**d, "style_examples": [free] * 6}, text, {"type": "para"})
check("style: at most 4 examples", st.count("Example ") == 4)

# a note of the model's in the answer: asked once more; a second note stays with a warning
answers, logged = [], []
def fake_call(provider, model, system_text, standing, per_call, effort="off", max_tokens=8192):
    return answers.pop(0), 0.01, {"input": 1, "output": 1}
server.providers.call = fake_call
req = {"text": "The dog slept by the fire.", "target_lang": "Turkish"}
answers[:] = ["⟦⟧ No markers here.\n\nKöpek ateşin yanında uyudu.", "Köpek ateşin yanında uyudu."]
final, cost, _, warns = server.translate_request(req, lambda t, c, ms: logged.append(c))
check("model note: asked once more, the clean answer kept, both calls paid and logged",
      final == "Köpek ateşin yanında uyudu." and abs(cost - 0.02) < 1e-9 and len(logged) == 2 and not warns, (final, warns))
answers[:] = ["Note: kept the quotes.\nKöpek uyudu.", "Note: kept the quotes again.\nKöpek uyudu."]
final, cost, _, warns = server.translate_request(req)
check("model note: twice, then left in with a warning (no third call)",
      not answers and any("notu" in w for w in warns), warns)
answers[:] = ["Köpek ateşin yanında uyudu."]
check("model note: a clean answer is one call", server.translate_request(req)[1] == 0.01)

# the note check itself: the fixture the editor's metaLeak() is tested on too
import json as _json
import segtypes
for c in _json.load(open(os.path.join(HERE, "leak_fixture.json"), encoding="utf-8")):
    check("model note: %s %r" % ("caught" if c["leak"] else "not a note", c["translation"][:40]),
          bool(segtypes.meta_leak(c["source"], c["translation"])) == c["leak"])

# the batch translation's estimate: translation calls since the cost fix, by model; setup and glossary calls and
# only marked translation calls: unmarked ones (setup, glossary, a server from before the fix) are left out; cost
# from the input fix on, duration from 6df81e9 on (median); fewer than 10 -> a typical paragraph, 10 s a call
import json as _j
import spending
def write_log(rows):
    with open(spending.LOG_FILE, "w", encoding="utf-8") as f:
        for ts, kind, cost, ms in rows:
            e = {"ts": ts, "project_id": "p1", "provider": "anthropic", "model": "claude-opus-5-5", "effort": "low",
                 "tokens": {}, "cost": cost}
            if kind: e["kind"] = kind
            if ms: e["ms"] = ms
            f.write(_j.dumps(e) + "\n")
rows = [("2026-12-07T11:00:00", None, 0.005, None),                  # an old server after the fix: input left out
        ("2026-12-01T10:00:00", "translate", 0.001, 3000)]           # before the fix (not possible, but guarded)
rows += [("2026-12-05T10:%02d:00" % k, "translate", 0.010, 4000) for k in range(4)]     # timed three at a time
rows += [("2026-12-08T10:%02d:00" % k, "translate", 0.010, 9000 + 1000 * k) for k in range(9)]
write_log(rows)
avg = spending.translation_average("anthropic", "claude-opus-5-5")
check("estimate: 13 costs counted, 9 timed calls are too few", avg["n"] == 13 and abs(avg["cost"] - 0.010) < 1e-12
      and avg["ms_n"] == 9 and avg["ms"] is None, avg)
write_log(rows + [("2026-12-08T11:00:00", "translate", 0.023, 60000)])
avg = spending.translation_average("anthropic", "claude-opus-5-5")
check("estimate: median of the calls since 6df81e9, a slow outlier does not pull it", avg["ms"] == 13500, avg)
client = server.app.test_client()
est = client.get("/spending/estimate?model=anthropic::claude-opus-5-5").get_json()
check("estimate endpoint: from the log", est["from_log"] and abs(est["cost"] - 0.153 / 14) < 1e-12 and est["ms"] == 13500, est)
write_log(rows[:5])
est = client.get("/spending/estimate?model=anthropic::claude-opus-5-5").get_json()
check("estimate endpoint: too few calls, about $0.010 a paragraph and 10 s a call with Opus 5.5",
      not est["from_log"] and abs(est["cost"] - 0.010) < 0.0005 and est["ms"] == 10000, est)
spending.log_call("p1", "t", "anthropic", "claude-opus-5-5", "low", {}, 0.01, kind="translate", ms=1234.5)
last = _j.loads(open(spending.LOG_FILE).read().strip().split("\n")[-1])
check("log: a translation call is marked and timed", last["kind"] == "translate" and last["ms"] == 1234)

import shutil
shutil.rmtree(HOME, ignore_errors=True)
print("FAILED %d" % failed if failed else "ALL PASS")
sys.exit(1 if failed else 0)
