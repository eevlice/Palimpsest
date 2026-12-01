"""Tests read PDFs with the Marker reader without Marker: marker_reader.layout is replaced by a layout that holds
each page in one text block, so the paragraph and role rules (pdf_import) decide everything, and no model is
needed. Import this before reading a PDF."""
import io
import pypdfium2 as pdfium
import marker_reader


def _layout(pdf_bytes):
    doc = pdfium.PdfDocument(io.BytesIO(pdf_bytes))
    pages = []
    for i in range(len(doc)):
        W, H = doc[i].get_width(), doc[i].get_height()
        pages.append(dict(W=W, H=H, blocks=[dict(t="Text", bbox=[0, 0, W, H], id=f"/page/{i}/Text/0")]))
    return dict(version="stub", pages=pages)


marker_reader.layout = _layout
