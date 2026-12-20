# -*- coding: utf-8 -*-
"""Build r4/Makany_R4_explain_sheet.docx (+ .pdf): a study sheet for the team, NOT printed for the hand-in.
For each report: what it does in three sentences, and the questions the TA may ask with short answers.
Text comes from r4/build/reports_def.py (fields say and qa).   Run:  .venv/bin/python r4/build/build_explain.py"""
import os, subprocess, sys
from docx import Document
from docx.shared import Pt, Mm, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
R4 = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from reports_def import REPORTS

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Mm(210), Mm(297)
sec.left_margin = sec.right_margin = Mm(18)
sec.top_margin = sec.bottom_margin = Mm(16)
doc.styles["Normal"].font.name = "Arial"
doc.styles["Normal"].font.size = Pt(10)
for n_, sz in (("Heading 1", 14), ("Heading 2", 11.5)):
    doc.styles[n_].font.name = "Arial"
    doc.styles[n_].font.size = Pt(sz)
    doc.styles[n_].font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)


def qa(q, a):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.keep_with_next = True
    p.add_run("Q. " + q).bold = True
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Mm(5)
    p.paragraph_format.space_after = Pt(5)
    p.add_run(a)


doc.add_heading("Makany PLMS: R4 explain sheet", 0)
doc.add_paragraph("For the team only. Not part of the hand-in. For every report: what it does in a few sentences, and the questions the TA may ask, with short answers. "
                  "The reports, the SQL and the algebra are in Makany_R4_reports.pdf.")
doc.add_heading("Questions about the algebra in general", 1)
for q, a in [
    ("What does the arrow ← mean?", "It gives a name to the result of an expression, so the next step can use it. A query can be one long expression or a sequence of named steps. We used steps because they are easier to read and to explain."),
    ("What is a natural join (*)?", "A join on all the columns that have the same name in both tables, and the shared column is kept once. Where the names differ, we rename first with ρ."),
    ("What does the ℱ symbol do?", "It groups and aggregates. The grouping columns are written before the ℱ and the functions after it, for example ℱ with COUNT or SUM. It is the algebra form of GROUP BY with an aggregate."),
    ("Why does the algebra have no ORDER BY?", "Relational algebra works on sets, and a set has no order. ORDER BY only arranges the output, so it is not part of the algebra."),
    ("Where is HAVING in the algebra?", "It is a selection (σ) done after the grouping (ℱ). See report 3b."),
    ("Where is the outer join from? It is not in the lecture slides.", "It comes from the relational algebra lab (⟕ left, ⟖ right, ⟗ full). We use only the left outer join, and we say so in the document."),
    ("How do you know the algebra is right?", "One script redoes the algebra of the 18 queries by hand in Python, from the raw tables, and compares it with the rows the SQL returns. A second script checks that every natural join uses only the columns we mean. We also read each printed formula against its SQL by hand. The scripts do not read the printed algebra text itself."),
]:
    qa(q, a)

for rp in REPORTS:
    doc.add_heading(f"Report {rp['n']}: {rp['title']}", 1)
    p = doc.add_paragraph()
    p.add_run("In a few sentences. ").bold = True
    p.add_run(rp["say"])
    p = doc.add_paragraph()
    p.add_run("Features. ").bold = True
    p.add_run(rp["features"])
    doc.add_heading("Questions the TA may ask", 2)
    for q, a in rp["qa"]:
        qa(q, a)

out = os.path.join(R4, "Makany_R4_explain_sheet.docx")
doc.save(out)
print("wrote", out)
try:
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", R4, out], check=True, capture_output=True, timeout=300)
    print("pdf written")
except Exception as ex:
    print("pdf conversion failed:", ex)
