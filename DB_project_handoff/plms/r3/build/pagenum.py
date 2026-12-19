"""Adds 'page n of N' to the footer of a python-docx document (PAGE and NUMPAGES fields), so every printed page can be put back in order."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def _field(run, code):
    for kind, text in (("begin", None), (None, code), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)


def add_page_numbers(doc, label):
    p = doc.sections[0].footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(f"{label}   |   page ")
    _field(p.add_run(), "PAGE")
    p.add_run(" of ")
    _field(p.add_run(), "NUMPAGES")
    for r in p.runs:
        r.font.size = r.font.size or __import__("docx").shared.Pt(8)
