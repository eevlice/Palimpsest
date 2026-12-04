"""Run: python3 -I tests/test_context.py   (synthetic text only; a temporary HOME; no model calls)

What goes to the model with each paragraph: the earlier approved translations most related to it (shared glossary
terms, names, content words), whole and within a budget; the paragraphs before and after it whole; the translation
of the one before."""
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


terms = "lantern keeper = fener bekçisi\n`tidewater` = gelgit suyu"
pairs = [
    [1, "The weather turned grey over the quiet harbour that morning.", "O sabah sessiz limanın üstünde hava griye döndü."],
    [2, "Marlow climbed the stairs of the lighthouse with the lantern keeper.", "Marlow fener bekçisiyle deniz fenerinin merdivenlerini çıktı."],
    [3, "Nobody spoke about the tidewater that season.", "O mevsim kimse gelgit suyundan söz etmedi."],
    [4, "A short line.", "Kısa bir satır."],
    [5, "Bread and butter were laid on the table for supper.", "Akşam yemeği için masaya ekmek ve tereyağı kondu."],
    [6, "Marlow wrote a letter to his sister in the evening.", "Marlow akşam kız kardeşine bir mektup yazdı."],
]
text = "Later Marlow asked the lantern keeper whether the tidewater would rise again."
got = server.pick_memory(text, pairs, terms)
srcs = [s for s, _ in got]
check("memory: the pairs sharing glossary terms and the name are chosen, the nearest other fills up, book order kept",
      srcs == [pairs[1][1], pairs[2][1], pairs[4][1], pairs[5][1]], srcs)
check("memory: pairs go whole, not cut", all(any(s == p[1] and f == p[2] for p in pairs) for s, f in got))
long_pairs = [[k, "Marlow " + "word " * 100, "Marlow " + "sözcük " * 100] for k in range(6)]
got = server.pick_memory("Marlow came back.", long_pairs)
check("memory: the budget holds (about 600 tokens); a pair too long is left out, never cut",
      sum(len(s) + len(f) for s, f in got) <= server.MEMORY_CHARS and len(got) == 1, [len(s) + len(f) for s, f in got])
got = server.pick_memory("Nothing in common here at all.", pairs[:2])
check("memory: with nothing shared, the nearest approved ones still go (the voice goes on)", len(got) == 2)
check("memory: the old [source, final] pairs still work", server.pick_memory(text, [[p[1], p[2]] for p in pairs], terms))

before = "The first paragraph is long enough to have been cut before. " * 8
after = "The next paragraph is also long and used to lose its end. " * 8
per = server.build_per_call("English", "Turkish", text, before, after, pairs, "Önceki paragrafın çevirisi.", terms)
check("per call: the paragraphs before and after go whole", before in per and after in per)
check("per call: the translation of the paragraph before goes, marked as not to repeat",
      "ITS TRANSLATION SO FAR" in per and "Önceki paragrafın çevirisi." in per)
check("per call: the memory pairs are labelled by language", "English: Marlow climbed" in per and "Turkish: Marlow fener" in per)
check("per call: the segment comes last, then only the line asking for the translation alone",
      per.rstrip().endswith("SEGMENT:\n" + text + "\n\nWrite only the translation of the SEGMENT: no explanations, no notes, "
                                                   "no comments on markers or quotes."), per[-300:])
check("per call: each context section says context only, no comments",
      per.count("DO NOT COMMENT") == 4, per.count("DO NOT COMMENT"))
check("per call: no translation before, no section", "ITS TRANSLATION" not in server.build_per_call("English", "Turkish", text, before, after, []))

# mechanical Turkish typography
T = server.turkish_typography
check("typography: straight double quotes open and close as “ ”", T('O "evet" dedi.') == "O “evet” dedi.", T('O "evet" dedi.'))
check("typography: single quotes inside as ‘ ’, an apostrophe between letters as ’",
      T("“Bana 'git' dedi,” İstanbul'da.") == "“Bana ‘git’ dedi,” İstanbul’da.", T("“Bana 'git' dedi,” İstanbul'da."))
check("typography: three dots one character; a quote after a dash or a bracket opens",
      T('Bekle... —"Hayır" (\'belki\')') == "Bekle… —“Hayır” (‘belki’)", T('Bekle... —"Hayır" (\'belki\')'))
check("typography: footnote labels and plain text untouched", T("Bir not[^b1-2] burada.") == "Bir not[^b1-2] burada.")

# the context mode: "eski" unless the project asks for "yeni"
d = {"text": text, "before": before, "after": after, "memory": pairs, "before_tr": "Önceki paragrafın çevirisi.",
     "terms": terms, "index": 4}
_, _, eski = server.build_translation_call(d, text, {"type": "para"})
_, _, yeni = server.build_translation_call({**d, "context": "yeni"}, text, {"type": "para"})
check("context: the default is the old one (edges of 220 characters, no translation before)",
      "ITS TRANSLATION" not in eski and before not in eski and "…" in eski and "ITS TRANSLATION" in yeni)
check("context, old: the last 4 approved pairs BEFORE the paragraph, cut to 80 characters",
      "Marlow climbed the stairs of the lighthouse with the lantern keeper. => Marlow fener" in eski
      and "Bread and butter" not in eski, eski[:600])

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
