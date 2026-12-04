"""Run: python3 -I tests/test_compare.py   (synthetic text only; a temporary HOME; no model calls)

The comparison script (scripts/compare_context.py): its similarity measures, and that a paragraph's own approved
translation never reaches the context it is translated with again."""
import os
import sys
import tempfile

HOME = tempfile.mkdtemp(prefix="palimpsest-test-")
os.environ["HOME"] = HOME
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import compare_context as cc

failed = 0


def check(name, cond, extra=""):
    global failed
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(extra)))
    if not cond:
        failed += 1


check("chrF: identical is 100, nothing shared is 0", cc.chrf("Kedi uyudu.", "Kedi uyudu.") == 100 and cc.chrf("abc", "xyz") == 0)
near, far = cc.chrf("Kedi pencerede uyudu.", "Kedi pencerenin önünde uyudu."), cc.chrf("Köpek bahçede koştu.", "Kedi pencerenin önünde uyudu.")
check("chrF: a near translation scores above a far one", 0 < far < near < 100, (near, far))
check("chrF: spaces do not count", cc.chrf("Kedi uyudu.", "Kediuyudu.") == 100)
check("edit ratio: one letter in five is 0.2", abs(cc.edit_ratio("kitap", "katap") - 0.2) < 1e-9)

own = "Kendi onaylı çevirisi burada, gizli kalmalı."
P = {
    "name": "t", "source_lang": "English", "target_lang": "Turkish", "terms": "", "rules": "", "style": "", "synopsis": "",
    "segments": ["# A Synthetic Chapter", "The first paragraph of the made-up chapter, long enough.",
                 "The second paragraph of the made-up chapter, the one to translate.",
                 "The third paragraph comes after it and closes the made-up chapter."],
    "finals": ["# Sentetik Bölüm", "Uydurma bölümün ilk paragrafı, yeterince uzun.", own,
               "Üçüncü paragraf ondan sonra gelir ve uydurma bölümü kapatır."],
    "approved": [True, True, True, True],
}
for mode in ("eski", "yeni"):
    system_text, standing, per_call, text, *_ = cc.build(P, 2, mode, "anthropic::claude-opus-5-5", "low")
    check(f"{mode}: the paragraph's own approved translation stays out", own not in system_text + standing + per_call)
    check(f"{mode}: the segment is in the call", text in per_call)
_, _, yeni, *_ = cc.build(P, 2, "yeni", "anthropic::claude-opus-5-5", "low")
_, _, eski, *_ = cc.build(P, 2, "eski", "anthropic::claude-opus-5-5", "low")
check("yeni: the translation of the paragraph before goes; eski: not",
      "ITS TRANSLATION SO FAR" in yeni and "ITS TRANSLATION" not in eski)
check("eski: only approved pairs before it, cut at 80 characters", "Üçüncü paragraf" not in eski and " => " in eski)
idx, pool = cc.sample(P, 20, 1)
check("sample: approved body paragraphs only (not headings)", idx == [1, 2, 3] and pool == 3, idx)
check("estimate: a cost above zero, no call made",
      cc.estimate(P, idx, ["eski", "yeni"], "anthropic", "claude-opus-5-5", "low") > 0)

import shutil
shutil.rmtree(HOME, ignore_errors=True)
print("FAILED %d" % failed if failed else "ALL PASS")
sys.exit(1 if failed else 0)
