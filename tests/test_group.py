# Run: .venv/bin/python tests/test_group.py
# Short paragraphs translated together (server.translate_group): the numbered prompt, the answer split by its
# numbers and checked without a model, the cost shared and logged once. Synthetic text only; no API call.
import os
import sys
import json
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = tempfile.mkdtemp(prefix="palimpsest-test-")
os.environ["HOME"] = HOME
sys.path.insert(0, os.path.dirname(HERE))
import server
import spending

failed = 0


def check(name, cond, extra=""):
    global failed
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(extra)))
    if not cond:
        failed += 1


raws = ["# Chapter Two", "The lamp went out.", "She waited by the door[^3] until dawn.", "Nobody came."]
check("groupable: paragraphs of any length, headings and footnotes",
      all(server.groupable(r) for r in raws) and server.groupable("[^3]: A short note.") and server.groupable("word " * 400))
check("groupable: not a table, a verse or an image",
      not server.groupable("| a | b |\n|---|---|\n| c | d |")
      and not server.groupable('::: {custom-style="Verse"}\nOne line\\\nTwo line\n:::')
      and not server.groupable("![Görsel](fig.png)"))

d = {"target_lang": "Turkish", "synopsis": "A synthetic test book.", "terms": "lamp = lamba",
     "before": "The evening before was quiet.", "after": "Morning came slowly.", "memory": []}
system, standing, per_call = server.group_call(d, raws)
_, standing_one, _ = server.build_translation_call(d, "The lamp went out.", {"type": "para"})
check("prompt: the same system text and cached block as one paragraph", standing == standing_one and "⟦1⟧" in system)
check("prompt: numbered, markers stripped, the reference a neutral ⟦1⟧",
      "[[1]]\nChapter Two\n\n[[2]]\nThe lamp went out.\n\n[[3]]\nShe waited by the door⟦1⟧ until dawn.\n\n[[4]]\nNobody came."
      in per_call and "PRECEDING TEXT" in per_call and "FOLLOWING TEXT" in per_call, per_call)

good = "[[1]]\nİkinci Bölüm\n\n[[2]]\nLamba söndü.\n\n[[3]]\nSabaha dek kapının yanında⟦1⟧ bekledi.\n\n[[4]]\nKimse gelmedi."
res = server.group_answers(d, raws, good)
check("answer: split by number, the reference label back, typography",
      [r.get("final") for r in res] == ["İkinci Bölüm", "Lamba söndü.", "Sabaha dek kapının yanında[^3] bekledi.",
                                        "Kimse gelmedi."], res)
res = server.group_answers(d, raws, good.replace("[[4]]\nKimse gelmedi.", "").replace("[[2]]", "[[3]]"))
check("answer: a missing number and a doubled one fail only those paragraphs",
      "final" in res[0] and res[1]["error"] == "numara yok" and res[2]["error"] == "numara birden çok"
      and res[3]["error"] == "numara yok", res)
res = server.group_answers(d, raws, "Here are the translations:\n" + good)
check("answer: text outside the numbers fails the whole group", all("error" in r for r in res), res)
res = server.group_answers(d, raws, good.replace("yanında⟦1⟧", "yanında"))
check("answer: a footnote marker lost fails that paragraph", res[2].get("error") == "dipnot işaretleri uymuyor"
      and "final" in res[1], res)
res = server.group_answers(d, raws, good.replace("Lamba söndü.", "Lamba söndü. Kimse gelmedi. Sabaha dek kapının "
                                                                 "yanında bekledi, sonra yine bekledi, yine."))
check("answer: two answers run together (length) fail that paragraph", res[1].get("error") == "uzunluk oranı", res)
res = server.group_answers(d, raws, good.replace("Kimse gelmedi.", "Kimse gelmedi.\nNote: kept the full stop."))
check("answer: a note of the model's fails that paragraph", res[3].get("error") == "model notu", res)
check("cost: shared by source length", server.group_shares(["ab", "abcdef"], 0.008) == [0.002, 0.006])

# the route: one call, logged once with its paragraph count; a request that is not a group is refused
calls = []
def fake_call(provider, model, system_text, standing, per_call, effort="off", max_tokens=8192):
    calls.append(per_call)
    return good, 0.012, {"input": 10, "output": 10}
server.providers.call = fake_call
server.keys.get_key = lambda p: "k"
client = server.app.test_client()
body = {**d, "model": "anthropic::claude-opus-5-5", "effort": "low", "id": "p1", "name": "t", "texts": raws}
out = client.post("/translate_group", json=body).get_json()
check("route: one call, every paragraph back with its share", len(calls) == 1 and len(out["results"]) == 4
      and abs(sum(r["cost"] for r in out["results"]) - 0.012) < 1e-6 and out["results"][1]["final"] == "Lamba söndü.", out)
last = json.loads(open(spending.LOG_FILE).read().strip().split("\n")[-1])
check("route: logged once, as a translation of 4 paragraphs", last["kind"] == "translate" and last["paras"] == 4
      and last["cost"] == 0.012 and "ms" in last, last)
r = client.post("/translate_group", json={**body, "texts": raws[:1]})
check("route: one paragraph is not a group", r.status_code == 400)
long_one = "She said " + "word " * 80 + "and left."
r = client.post("/translate_group", json={**body, "texts": raws + [long_one]})
check("route: a long paragraph goes too", r.status_code == 200, r.get_json())
r = client.post("/translate_group", json={**body, "texts": ["Line %d." % k for k in range(13)]})
check("route: at most 12 paragraphs", r.status_code == 400)
r = client.post("/translate_group", json={**body, "texts": raws + ["| a | b |\n|---|---|\n| c | d |"]})
check("route: never a table or a verse", r.status_code == 400)

# the consistency rule in the cached block; the paragraphs before a group with their translation in the per-call part
check("standing: the repeat rule, after the book's own rules, the same block every call",
      standing.rstrip().endswith(server.REPEAT_RULE.format(tgt="Turkish")) and "RULES" in standing)
_, st_r, _ = server.build_translation_call({**d, "rules": "Keep names."}, "x", {"type": "para"})
check("standing: the book's rules first", "Keep names.\n" + server.REPEAT_RULE.format(tgt="Turkish") in st_r)
prev = [{"src": "Old para one.", "tgt": "Eski bir."}, {"src": "She had to make provisions.", "tgt": "Hazırlık yapmalıydı."}]
_, _, pc = server.build_translation_call({**d, "prev": prev}, "", {"type": "para"}, ["Make provisions?", "Yes."])
check("per call: the last 2 paragraphs before, whole, with their translation; no preceding edge then",
      "CONTEXT ONLY" in pc and "She had to make provisions.\n=> Hazırlık yapmalıydı." in pc and "Old para one" in pc
      and "PRECEDING TEXT" not in pc and pc.index("CONTEXT ONLY") < pc.index("SEGMENTS:"), pc)
_, _, pc1 = server.build_translation_call({**d, "prev": [{"src": "Lost one.", "tgt": ""}]}, "", {"type": "para"}, ["Yes."])
check("per call: a paragraph before without a translation is left out", "Lost one" not in pc1 and "PRECEDING TEXT" in pc1)
check("per call: no translation before, the edge as before", "CONTEXT ONLY" not in per_call and "PRECEDING TEXT" in per_call)

# the estimate: a group call counts as its paragraphs for the cost, and stays out of the duration
open(spending.LOG_FILE, "w").close()
for k in range(10):
    spending.log_call("p1", "t", "anthropic", "claude-opus-5-5", "low", {}, 0.010, kind="translate", ms=8000)
spending.log_call("p1", "t", "anthropic", "claude-opus-5-5", "low", {}, 0.020, kind="translate", ms=30000, paras=5)
spending.log_call("p1", "t", "anthropic", "claude-opus-5-5", "low", {}, 0.005, kind="translate", batch=True)
avg = spending.translation_average("anthropic", "claude-opus-5-5")
check("estimate: per paragraph, a group shared out (cost and time), night calls left out",
      avg["n"] == 15 and abs(avg["cost"] - 0.12 / 15) < 1e-12 and avg["ms"] == 8000 and avg["ms_n"] == 15, avg)
spending.log_call("p1", "t", "anthropic", "claude-opus-5-5", "low", {}, 0.040, kind="translate", ms=36000, paras=8)
check("estimate: the duration per paragraph, a group's shared by its paragraphs",
      spending.translation_average("anthropic", "claude-opus-5-5")["ms"] == 6000)

import shutil
shutil.rmtree(HOME, ignore_errors=True)
print("FAILED %d" % failed if failed else "ALL PASS")
sys.exit(1 if failed else 0)
