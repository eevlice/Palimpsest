"""Marker (marker-pdf) as the layout reader of a PDF import: blocks, their types and boxes, reading order.

Only the layout is taken from Marker; the text of every block is rebuilt from pdfium's glyphs in pdf_import
(marker_blocks). Marker runs with OCR and LLM off, always in a process of its own (the app's own Python, or the one
PALIMPSEST_MARKER_PY names): a crash or its memory never stays with the server. Its layout is cached per PDF
(sha256), so a second import of the same book, or the review screen, does not run it again.

    layout(pdf_bytes) -> dict(version, pages=[dict(W, H, blocks=[dict(t, bbox, id)])])

    python marker_reader.py <pdf> <out.json>     the layout of one PDF (what layout() runs)
    python marker_reader.py --models             download Marker's models once (the launchers, at first start)

Models: ~/.palimpsest/models (HF_HOME and MODEL_CACHE_DIR, unless set). Cache: PALIMPSEST_MARKER_CACHE, else
~/.palimpsest/cache/marker.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile

# block types that hold other blocks: their children are read instead (in their order)
GROUPS = {"ListGroup", "PictureGroup", "FigureGroup", "TableGroup"}
# parts of a block, never a block of their own
PARTS = {"Line", "Span", "Char", "TableCell"}
CACHE_VERSION = "1"
HOME = os.path.join(os.path.expanduser("~"), ".palimpsest")
MODELS = os.path.join(HOME, "models")
READY = os.path.join(MODELS, ".ready")              # written after the models were downloaded once
TIMEOUT = 30 * 60                                   # seconds for one book (about 300 pages take a minute)


class MarkerError(Exception):
    pass


def _flatten(blocks):
    out = []
    for b in blocks or ():
        t = b.get("block_type")
        if t in PARTS:
            continue
        if t in GROUPS:
            out.extend(_flatten(b.get("children")))
            continue
        out.append(dict(t=t, bbox=[round(v, 2) for v in b["bbox"]], id=b.get("id", "")))
    return out


def _compact(js):
    """Marker's JSON document -> per page: its size and its blocks in reading order"""
    pages = []
    for pg in js.get("children") or ():
        x0, y0, x1, y1 = pg["bbox"]
        pages.append(dict(W=x1 - x0, H=y1 - y0, blocks=_flatten(pg.get("children"))))
    return pages


def _model_env():
    os.environ.setdefault("HF_HOME", MODELS)
    os.environ.setdefault("MODEL_CACHE_DIR", os.path.join(MODELS, "datalab"))


def _models():
    _model_env()
    from marker.models import create_model_dict
    return create_model_dict()


def _run_here(pdf_path):
    from marker.config.parser import ConfigParser
    from marker.converters.pdf import PdfConverter
    from marker.renderers.json import JSONRenderer
    cp = ConfigParser({"output_format": "json", "disable_ocr": True})
    conv = PdfConverter(config=cp.generate_config_dict(), artifact_dict=_models(),
                        processor_list=cp.get_processors(), renderer=cp.get_renderer())
    doc = conv.build_document(pdf_path)
    js = conv.resolve_dependencies(JSONRenderer)(doc)
    return _compact(json.loads(js.model_dump_json(exclude=["metadata"])))


def _marker_version():
    try:
        from importlib.metadata import version
        return version("marker-pdf")
    except Exception:
        return None


def _run_alone(cmd, timeout=None):
    """Run cmd in a process group of its own and end the whole group afterwards: Marker starts model servers of its
    own (surya) that would otherwise outlive it and keep their memory. -> (exit code, stderr text)"""
    import signal
    win = os.name == "nt"
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                         **({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if win else {"start_new_session": True}))
    try:
        try:
            _, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            err = "timeout"
    finally:
        if win:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        else:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
        _stop_model_servers()
    return ("timeout" if err == "timeout" else p.returncode), (err or "").strip()


def _stop_model_servers():
    """Marker's surya starts its model servers detached and keeps them for later runs (a sentinel file each in
    ~/.cache/datalab/surya); Palimpsest reads a book now and then, so they are ended after each run and their
    memory goes back"""
    import glob
    import signal
    for f in glob.glob(os.path.join(os.path.expanduser("~"), ".cache", "datalab", "surya", "*_server.json")):
        try:
            with open(f, encoding="utf-8") as fp:
                s = json.load(fp)
            if s.get("cleanup_kind") == "process" and s.get("pid"):
                if os.name == "nt":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(s["pid"])], capture_output=True)
                else:
                    os.kill(int(s["pid"]), signal.SIGTERM)
        except (OSError, ValueError, ProcessLookupError):
            pass
        try:
            os.remove(f)
        except OSError:
            pass


def layout(pdf_bytes):
    key = hashlib.sha256(pdf_bytes).hexdigest()
    cache = os.environ.get("PALIMPSEST_MARKER_CACHE") or os.path.join(HOME, "cache", "marker")
    path = os.path.join(cache, f"{key}.v{CACHE_VERSION}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    py = os.environ.get("PALIMPSEST_MARKER_PY")
    if not py and not os.path.exists(READY):
        # (without its models Marker would wait for a download that cannot come)
        raise MarkerError("PDF okuyucusunun modelleri henüz inmedi: internete bağlıyken Palimpsest'i yeniden aç "
                          "(ilk açılışta bir kez iner, yaklaşık 150 MB).")
    py = py or sys.executable
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "kitap.pdf")
        with open(pdf, "wb") as f:
            f.write(pdf_bytes)
        out = os.path.join(tmp, "layout.json")
        code, err = _run_alone([py, os.path.abspath(__file__), pdf, out], timeout=TIMEOUT)
        if code or not os.path.exists(out):
            if "No module named 'marker'" in err:
                raise MarkerError("PDF okuyucusu (Marker) kurulu değil: Palimpsest'i start.command / start.bat ile yeniden aç.")
            if code == "timeout":
                raise MarkerError(f"PDF okuyucusu (Marker) {TIMEOUT // 60} dakikada bitiremedi; PDF'i daha küçük sayfa aralıklarıyla içe aktar.")
            raise MarkerError("PDF okuyucusu (Marker) çalışmadı: " + err[-400:])
        with open(out, encoding="utf-8") as f:
            res = json.load(f)
    os.makedirs(cache, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(res, f)
    os.replace(path + ".tmp", path)
    return res


def _sample_pdf(path):
    """a one-page PDF with a few lines of text: what --models reads, so that Marker fetches every model it uses (its
    predictors are thin clients that download on first use)"""
    import ctypes
    import pypdfium2 as pdfium
    import pypdfium2.raw as raw
    doc = pdfium.PdfDocument.new()
    page = doc.new_page(420, 600)
    for k, t in enumerate(["A Heading", "A paragraph of plain text set on a page,", "going on over a second line."]):
        obj = raw.FPDFPageObj_NewTextObj(doc.raw, b"Helvetica", 18.0 if k == 0 else 11.0)
        w = (t + "\0").encode("utf-16-le")
        raw.FPDFText_SetText(obj, ctypes.cast(ctypes.c_char_p(w), ctypes.POINTER(raw.FPDF_WCHAR)))
        raw.FPDFPageObj_Transform(obj, 1, 0, 0, 1, 60, 520 - 24 * k)
        raw.FPDFPage_InsertObject(page.raw, obj)
    raw.FPDFPage_GenerateContent(page.raw)
    doc.save(path)


if __name__ == "__main__":
    if sys.argv[1:] == ["--models"] and os.environ.get("PALIMPSEST_MARKER_CHILD") != "1":
        # the launcher's call: run the download in a group of its own too, so Marker's model servers end with it
        os.environ["PALIMPSEST_MARKER_CHILD"] = "1"
        code, err = _run_alone([sys.executable, os.path.abspath(__file__), "--models"])
        if err and code:
            print(err[-2000:], file=sys.stderr)
        sys.exit(code)
    if sys.argv[1:] == ["--models"]:
        with tempfile.TemporaryDirectory() as tmp:
            _sample_pdf(os.path.join(tmp, "ornek.pdf"))
            _run_here(os.path.join(tmp, "ornek.pdf"))
        os.makedirs(MODELS, exist_ok=True)
        open(READY, "w").write(_marker_version() or "")
        sys.exit(0)
    pdf_path, out_path = sys.argv[1], sys.argv[2]
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(dict(version=_marker_version(), pages=_run_here(pdf_path)), f)
