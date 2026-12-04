"""
Segment types, derived from the source markdown every time - never stored.

    "![Görsel · s.94](gorsel-94-1)" -> image (a placeholder; never translated)
    '::: {custom-style="Caption"}' / text / ':::' -> caption (translated; Pandoc gives it the Word style "Caption")
    the same fence with Epigraph / Verse / Attribution / Box -> epigraph, verse, attribution, box (Word styles of
                                    the same names); a verse keeps its lines, each but the last ending in "\"
    "> text"                      -> blockquote (Word style "Block Text")
    "| a | b |" / "|---|---|" ...    -> table (a markdown table; translated cell by cell)
    "# Title", "## Sub" ...        -> heading (with level; a class at the end, "{.kisim}"/"{.bolum}", is no text)
    "[^label]: text"              -> footnote (with label)
    anything else                 -> paragraph

The source text is kept exactly as written. The markers only come off on the
way to the model (to_prompt / strip_for_context), and the translation box
never shows them. index.html's segType() mirrors seg_type() - keep the two
regexes identical (tests/segtypes_fixture.json checks both).
"""

import re
from collections import Counter

# [^\]\r\n\t ] instead of [^\]\s]: Python's \s and JS's \s disagree on a few
# exotic characters, and the frontend must classify exactly like this does.
HEADING = re.compile(r"^(#{1,6})[ \t]+")
# a heading's class at its end: "# Part One {.kisim}", "# Chapter {.bolum}" (parts kept apart from chapters); never
# shown or translated, put back on export
HEAD_ATTR = re.compile(r"[ \t]*\{\.[A-Za-z-]+\}[ \t]*\Z")
FOOTNOTE = re.compile(r"^\[\^([^\]\r\n\t ]+)\]:[ \t]*")
REF = re.compile(r"\[\^([^\]\r\n\t ]+)\](?!:)")
PLACEHOLDER = re.compile(r"⟦(\d+)⟧")
# whole-segment forms. Python's \Z and JS's $ (no m flag) both mean "end of the text".
IMAGE = re.compile(r"^!\[[^\]\r\n]*\]\([^)\s]+\)\Z")
CAPTION_OPEN, CAPTION_CLOSE = '::: {custom-style="Caption"}\n', "\n:::"
CAPTION = re.compile(r'^::: \{custom-style="Caption"\}\n([\s\S]*)\n:::\Z')
# the named blocks share the caption's fence; FENCED covers all of them, CAPTION stays for the caption alone
FENCED = re.compile(r'^::: \{custom-style="(Caption|Epigraph|Verse|Attribution|Box)"\}\n([\s\S]*)\n:::\Z')
FENCE_TYPE = {"Caption": "caption", "Epigraph": "epigraph", "Verse": "verse", "Attribution": "attribution", "Box": "box"}
FENCE_STYLE = {v: k for k, v in FENCE_TYPE.items()}
BLOCKQUOTE = re.compile(r"^>[ \t]?")
HARD_BREAK = re.compile(r"\\\n")             # a Pandoc hard line break: backslash at the end of a line
TABLE = re.compile(r"^\|[^\n]*\|[ \t]*\n\|(?:[ \t]*:?-{3,}:?[ \t]*\|)+[ \t]*(?:\n\|[^\n]*\|[ \t]*)*\Z")


def seg_type(s):
    if IMAGE.match(s):
        return {"type": "image"}
    m = FENCED.match(s)
    if m:
        return {"type": FENCE_TYPE[m.group(1)]}
    if TABLE.match(s):
        return {"type": "table"}
    m = HEADING.match(s)
    if m:
        return {"type": "heading", "level": len(m.group(1))}
    if BLOCKQUOTE.match(s):
        return {"type": "blockquote"}
    m = FOOTNOTE.match(s)
    if m:
        return {"type": "footnote", "label": m.group(1)}
    return {"type": "para"}


def strip_marker(s):
    """Drop the leading '## ' (and a heading's closing class) or '[^label]: ', a fence's lines (and a verse's
    line-end backslashes: the lines stay lines), or a block quote's '> ' - nothing else."""
    m = FENCED.match(s)
    if m:
        return HARD_BREAK.sub("\n", m.group(2))
    if BLOCKQUOTE.match(s):
        return re.sub(r"(?m)^>[ \t]?", "", s)
    m = HEADING.match(s)
    if m:
        return HEAD_ATTR.sub("", s[m.end():])
    m = FOOTNOTE.match(s)
    return s[m.end():] if m else s


def wrap(text, t):
    """the inverse of strip_marker for the types whose translation is kept without its marker"""
    if t in ("epigraph", "verse", "attribution", "box", "caption"):
        body = "\\\n".join(text.split("\n")) if t in ("verse", "epigraph") else text
        return '::: {custom-style="%s"}\n%s\n:::' % (FENCE_STYLE[t], body)
    if t == "blockquote":
        return "\n".join("> " + x for x in text.split("\n"))
    return text


def table_shape(s):
    """(rows, columns per row) of a markdown table text; an escaped \\| is not a column border"""
    rows = [r for r in s.strip().split("\n") if r.strip()]
    return len(rows), [len(re.findall(r"(?<!\\)\|", r)) - 1 for r in rows]


def to_prompt(s):
    """The text of ONE segment as the model should see it: marker gone, each
    footnote reference a neutral ⟦n⟧ (n = order of first appearance in this
    segment; a repeated label reuses its number). Returns (text, labels)
    where labels[n-1] is the original label."""
    labels = []

    def swap(m):
        label = m.group(1)
        if label not in labels:
            labels.append(label)
        return "⟦%d⟧" % (labels.index(label) + 1)

    return REF.sub(swap, strip_marker(s)), labels


def from_model(out, prompt_text, labels, src_type):
    """Undo to_prompt on the model's answer. Returns (text, warnings). The model
    sometimes echoes the marker back; it comes off again here."""
    warnings = []
    if src_type["type"] == "heading":
        out = HEAD_ATTR.sub("", HEADING.sub("", out, count=1))
    elif src_type["type"] == "footnote":
        out = FOOTNOTE.sub("", out, count=1)
    elif src_type["type"] in FENCE_STYLE:
        m = FENCED.match(out.strip())
        out = HARD_BREAK.sub("\n", m.group(2)) if m else out.strip()
        if src_type["type"] in ("verse", "epigraph"):
            out = re.sub(r"\\$", "", out, flags=re.M)        # a hard break echoed back
            n_src, n_out = prompt_text.count("\n") + 1, out.strip().count("\n") + 1
            if n_src > 1 and n_out == 1:
                warnings.append("Şiir satırları tek satıra indi: kaynakta %d satır, çeviride 1" % n_src)
    elif src_type["type"] == "blockquote":
        out = re.sub(r"(?m)^>[ \t]?", "", out.strip())
    elif src_type["type"] == "table":
        out = out.strip()
        (rs, cs), (ro, co) = table_shape(prompt_text), table_shape(out)
        if rs != ro or cs != co:
            warnings.append("Tablo yapısı uyuşmuyor: kaynakta %d satır × %s sütun, çeviride %d satır × %s sütun" % (
                rs, "/".join(map(str, sorted(set(cs)))), ro, "/".join(map(str, sorted(set(co))))))
    # a model sometimes sets a space before the marker ("dinlenmek ⟦2⟧"): only horizontal space goes, a line break
    # (a verse line's hard break) stays
    out = re.sub(r"[ \t\u00A0\u202F]+(⟦\d+⟧)", r"\1", out)
    want = Counter(int(k) for k in PLACEHOLDER.findall(prompt_text))
    got = Counter(int(k) for k in PLACEHOLDER.findall(out))
    if want != got:
        warnings.append("Referanslar uyuşmuyor: kaynakta %s, çeviride %s" % (
            _fmt(want), _fmt(got)))

    def swap(m):
        k = int(m.group(1))
        return "[^%s]" % labels[k - 1] if 1 <= k <= len(labels) else m.group(0)

    return PLACEHOLDER.sub(swap, out), warnings


def _fmt(counter):
    return ", ".join("⟦%d⟧×%d" % (k, n) if n > 1 else "⟦%d⟧" % k
                     for k, n in sorted(counter.items())) or "yok"


def strip_for_context(s):
    """For context only (neighbours, approved pairs, brief, style sample): marker
    off and every reference removed outright - no placeholders."""
    return REF.sub("", strip_marker(s))


def strip_block(text):
    """strip_for_context over every blank-line-separated paragraph of a block."""
    parts = re.split(r"\n\s*\n", text)
    return "\n\n".join(strip_for_context(p.strip()) for p in parts if p.strip())


def reorder_footnotes(segs):
    """Put each footnote right behind the first segment that cites it. Run once,
    at import. Segment text is untouched; only positions change. Returns
    (segments, warnings) - warnings are dicts {kind, label, message}:
    duplicate (same label defined twice; every definition is kept, placed
    together), orphan (defined, never cited; stays at the end), undefined
    (cited, never defined)."""
    types = [seg_type(s) for s in segs]
    notes, warnings = {}, []
    for s, t in zip(segs, types):
        if t["type"] == "footnote":
            notes.setdefault(t["label"], []).append(s)
    for label, defs in notes.items():
        if len(defs) > 1:
            warnings.append({"kind": "duplicate", "label": label,
                             "message": "Yinelenen dipnot etiketi: [^%s] %d kez tanımlı" % (label, len(defs))})
    body = [s for s, t in zip(segs, types) if t["type"] != "footnote"]
    out, placed, undefined = [], set(), set()
    for s in body:
        out.append(s)
        for label in dict.fromkeys(REF.findall(s)):
            if label in notes:
                if label not in placed:
                    out.extend(notes[label])
                    placed.add(label)
            elif label not in undefined:
                undefined.add(label)
                warnings.append({"kind": "undefined", "label": label,
                                 "message": "Tanımsız dipnot atfı: [^%s]" % label})
    for label, defs in notes.items():
        if label not in placed:
            out.extend(defs)
            warnings.append({"kind": "orphan", "label": label,
                             "message": "Atıf yapılmayan dipnot: [^%s]" % label})
    return out, warnings


# ---- the model's own notes in a translation (index.html's metaLeak() mirrors this; tests/leak_fixture.json checks both)
META_START = re.compile(r"^[\s>*_\-–—•]*(?:no markers?|notes?|quotes?|markers?|translation|translator'?s note|explanation"
                        r"|comment)\b\s*[:.]", re.I)
EN_META_WORDS = {"the", "a", "an", "is", "are", "was", "here", "there", "this", "that", "these", "it", "its", "of",
                 "to", "in", "for", "with", "and", "or", "no", "not", "keep", "kept", "uses", "use", "so", "as", "be",
                 "translation", "marker", "markers", "quote", "quotes", "segment", "preceding", "following"}
LETTERS = re.compile(r"[^\W\d_]+")


def meta_leak(source, translation, target_lang="Turkish"):
    """A line of the translation that is the model talking, not translating: a ⟦⟧ marker the source does not have,
    a line opening "Note:", "Quotes:", "No markers" and the like, or (target not English) an English sentence made
    mostly of function words. A line that is in the source too is the book's, never a note. Returns the line or ''."""
    src_letters = " ".join(LETTERS.findall(source.lower()))
    for line in translation.split("\n"):
        s = line.strip()
        if not s:
            continue
        words = LETTERS.findall(s.lower())
        if words and " ".join(words) in src_letters:
            continue
        if ("⟦" in s or "⟧" in s) and "⟦" not in source:
            return s
        if META_START.match(s):
            return s
        if (len(words) >= 5 and not target_lang.lower().startswith("eng")
                and sum(w in EN_META_WORDS for w in words) / len(words) >= 0.35):
            return s
    return ""
