"""Run: python3 -I tests/test_marker_reader.py   (a temporary HOME; Marker itself is not run)

The Marker runner's guards: a clear error, at once, when its models were never downloaded; the model servers surya
leaves running (one sentinel file each) are ended after a run and their sentinels removed."""
import json
import os
import subprocess
import sys
import tempfile
import time

HOME = tempfile.mkdtemp(prefix="palimpsest-test-")
os.environ["HOME"] = HOME
os.environ.pop("PALIMPSEST_MARKER_PY", None)
os.environ.pop("PALIMPSEST_MARKER_CACHE", None)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import marker_reader as M

failed = 0


def check(name, cond, extra=""):
    global failed
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(extra)))
    if not cond:
        failed += 1


t = time.time()
try:
    M.layout(b"%PDF-1.4 synthetic")
    err = None
except M.MarkerError as e:
    err = str(e)
check("no models yet: a clear error at once, no Marker run", err and "modelleri henüz inmedi" in err and time.time() - t < 2, err)

# a stand-in for a model server surya left running, with its sentinel
d = os.path.join(HOME, ".cache", "datalab", "surya")
os.makedirs(d)
p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
json.dump(dict(port=1, pid=p.pid, backend="fast_layout", cleanup_kind="process"), open(os.path.join(d, "fast_layout_server.json"), "w"))
M._stop_model_servers()
try:
    p.wait(timeout=5)
    ended = True
except subprocess.TimeoutExpired:
    p.kill()
    ended = False
check("model servers are ended after a run and their sentinels removed", ended and not os.listdir(d) == ["fast_layout_server.json"]
      and not os.path.exists(os.path.join(d, "fast_layout_server.json")), os.listdir(d))

import shutil
shutil.rmtree(HOME, ignore_errors=True)
print("FAILED %d" % failed if failed else "ALL PASS")
sys.exit(1 if failed else 0)
