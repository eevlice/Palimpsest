# Run: .venv/bin/python tests/test_night.py
# Night mode (server /night/*): waves sent as Message Batches one after another, answers checked and kept until the
# editor acknowledges them, a failed paragraph sent once more on its own, DURDUR cancelling, the state on disk so a
# restarted app goes on. The Message Batches API is faked; synthetic text only; no API call.
import os
import sys
import json
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = tempfile.mkdtemp(prefix="palimpsest-test-")
os.environ["HOME"] = HOME
sys.path.insert(0, os.path.dirname(HERE))
import server
import providers
import spending

failed = 0


def check(name, cond, extra=""):
    global failed
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + repr(extra)))
    if not cond:
        failed += 1


# the batch price: half of everything
tok = {"input": 1000, "output": 500, "cache_read": 1300, "cache_write": 0}
check("price: a batch request costs half", abs(providers.compute_cost("anthropic", "claude-opus-5-5", tok, batch=True)
                                               - providers.compute_cost("anthropic", "claude-opus-5-5", tok) / 2) < 1e-6)

# the fake Message Batches API
B = {"batches": {}, "status": {}, "answers": {}, "cancelled": [], "n": 0}
def fake_submit(model, requests, max_tokens=8192):
    B["n"] += 1
    bid = "b%d" % B["n"]
    B["batches"][bid] = requests
    B["status"][bid] = "in_progress"
    return bid
def fake_status(bid):
    return B["status"][bid]
def fake_results(bid, model):
    out = []
    for cid, system, standing, per_call, effort in B["batches"][bid]:
        a = B["answers"].get(cid)
        if a is None:
            out.append((cid, None, None, 0.0, "canceled"))
        else:
            out.append((cid, a, {"input": 10, "output": 10}, 0.002, ""))
    return out
def fake_cancel(bid):
    B["cancelled"].append(bid)
providers.batch_submit, providers.batch_status, providers.batch_results, providers.batch_cancel = \
    fake_submit, fake_status, fake_results, fake_cancel
server.keys.get_key = lambda p: "k"
client = server.app.test_client()

ctx = {"model": "anthropic::claude-opus-5-5", "id": "p_n", "name": "Gece deneme", "target_lang": "Turkish",
       "synopsis": "A synthetic test book.", "terms": "", "rules": ""}
short = ["The lamp went out.", "Nobody came.", "She waited."]
long1 = "The harbour was quiet that morning and " + "the boats lay still " * 8
long2 = "Later the wind rose over the grey water and " + "the gulls cried " * 8
waves = [[{"items": [{"i": 1, "src": short[0]}, {"i": 2, "src": short[1]}, {"i": 3, "src": short[2]}],
           "before": "", "after": long1, "memory": [], "effort": "low"},
          {"items": [{"i": 4, "src": long1}], "before": short[2], "after": "", "memory": [], "effort": "low"}],
         [{"items": [{"i": 9, "src": long2}], "before": "", "after": "", "memory": [], "effort": "low",
           "prev": [{"i": 3, "src": short[2], "tgt": ""}, {"i": 4, "src": long1, "tgt": ""}]}]]
r = client.post("/night/start", json={**ctx, "model": "openai::gpt-6.1-sol", "waves": waves})
check("start: Anthropic only", r.status_code == 400)
st = client.post("/night/start", json={**ctx, "waves": waves}).get_json()
check("start: the first wave as one batch, a group and a paragraph", B["n"] == 1 and len(B["batches"]["b1"]) == 2
      and "[[3]]\nShe waited." in B["batches"]["b1"][0][3] and st["status"] == "running" and st["wave"] == 1
      and st["waves_total"] == 2 and st["total"] == 5, st)
check("start: a second run on the same book is refused", client.post("/night/start", json={**ctx, "waves": waves}).status_code == 409)
st = client.get("/night/status?id=p_n").get_json()
check("status: in progress, nothing yet", st["done"] == 0 and not st["results"] and B["n"] == 1)

# the first wave ends: the group's second answer runs on (length), the rest checks out
B["answers"]["j1"] = "[[1]]\nLamba söndü.\n\n[[2]]\nKimse gelmedi ve sonra da kimse gelmedi, uzun uzun hiç kimse gelmedi; akşama dek de kimse gelmedi.\n\n[[3]]\nBekledi."
B["answers"]["j2"] = "Liman o sabah sessizdi."
B["status"]["b1"] = "ended"
st = client.get("/night/status?id=p_n").get_json()
check("wave 1: what checks out waits for the editor", [r_["i"] for r_ in st["results"]] == [1, 3, 4]
      and st["results"][0]["final"] == "Lamba söndü." and st["done"] == 3, st)
sent = [x[0] for x in B["batches"]["b2"]]
check("wave 2: the failed paragraph again on its own, first, then the next part", B["n"] == 2 and len(sent) == 2
      and "SEGMENT:\nNobody came." in B["batches"]["b2"][0][3] and "SEGMENT:\nLater the wind" in B["batches"]["b2"][1][3]
      and st["wave"] == 2, sent)
log = [json.loads(l) for l in open(spending.LOG_FILE)]
check("wave 2: a job sees the paragraphs before it with the translation the wave before brought",
      "She waited.\n=> Bekledi." in B["batches"]["b2"][1][3] and "=> Liman o sabah sessizdi." in B["batches"]["b2"][1][3]
      and "CONTEXT ONLY" in B["batches"]["b2"][1][3], B["batches"]["b2"][1][3])
check("log: each request once, marked batch, a group with its paragraph count", len(log) == 2 and all(e["batch"] for e in log)
      and log[0]["paras"] == 3 and "ms" not in log[0] and abs(st["cost"] - 0.004) < 1e-9, log)
rows = spending.summary()["by_model"]
check("summary: night calls in a row of their own, marked", any(r_["batch"] and r_["calls"] == 2 for r_ in rows), rows)
st = client.post("/night/ack", json={"id": "p_n", "results": 3}).get_json()
check("ack: the answers put into the project leave the state", st["results"] == [])

# a restarted app: everything comes from the file
saved = server.night_load("p_n")
check("restart: the state is on disk", saved["batch_id"] == "b2" and saved["wave"] == 2 and not saved["waves"])
B["answers"][sent[0]] = "Note: no markers.\nKimse gelmedi."            # the second try leaks again: kept, warned on screen
B["answers"][sent[1]] = None                                           # no answer: once more, in a wave of its own
B["status"]["b2"] = "ended"
st = client.get("/night/status?id=p_n").get_json()
check("wave 2: a second try is kept; a request with no answer goes once more", st["status"] == "running"
      and [r_["i"] for r_ in st["results"]] == [2] and st["wave"] == 3 and B["n"] == 3
      and "SEGMENT:\nLater the wind" in B["batches"]["b3"][0][3], st)
B["status"]["b3"] = "ended"
st = client.get("/night/status?id=p_n").get_json()
check("wave 3: no answer a second time: given up, the run done", st["status"] == "done"
      and [f["i"] for f in st["failed"]] == [9] and st["done"] == 5 and B["n"] == 3, st)
st = client.post("/night/ack", json={"id": "p_n", "results": 1, "failed": 1}).get_json()
check("ack: a finished run's state goes with its last answer", st["status"] == "none" and server.night_load("p_n") is None)

# DURDUR: the waves not sent are dropped, the batch cancelled; what it had answered still comes in
st = client.post("/night/start", json={**ctx, "waves": waves}).get_json()
bid = "b%d" % B["n"]
st = client.post("/night/stop", json={"id": "p_n"}).get_json()
check("stop: the running batch cancelled", B["cancelled"] == [bid] and st["status"] == "stopping")
B["answers"] = {"j2": "Liman o sabah sessizdi."}
B["status"][bid] = "ended"
n_before = B["n"]
st = client.get("/night/status?id=p_n").get_json()
check("stop: the answered paragraph comes in, the rest is given up, no new wave", st["status"] == "stopped"
      and [r_["i"] for r_ in st["results"]] == [4] and len(st["failed"]) == 3 and B["n"] == n_before, st)
client.post("/night/ack", json={"id": "p_n", "results": 1, "failed": 3})
check("stop: then the state is gone", client.get("/night/status?id=p_n").get_json()["status"] == "none")

import shutil
shutil.rmtree(HOME, ignore_errors=True)
print("FAILED %d" % failed if failed else "ALL PASS")
sys.exit(1 if failed else 0)
