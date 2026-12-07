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

# a note of the model's in the answer: asked once more; a second note stays with a warning
answers, logged = [], []
def fake_call(provider, model, system_text, standing, per_call, effort="off", max_tokens=8192):
    return answers.pop(0), 0.01, {"input": 1, "output": 1}
server.providers.call = fake_call
req = {"text": "The dog slept by the fire.", "target_lang": "Turkish"}
answers[:] = ["⟦⟧ No markers here.\n\nKöpek ateşin yanında uyudu.", "Köpek ateşin yanında uyudu."]
final, cost, _, warns = server.translate_request(req, lambda t, c: logged.append(c))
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

import shutil
shutil.rmtree(HOME, ignore_errors=True)
print("FAILED %d" % failed if failed else "ALL PASS")
sys.exit(1 if failed else 0)
