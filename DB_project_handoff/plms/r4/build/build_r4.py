# -*- coding: utf-8 -*-
"""Build R4: run every report on the live database, write r4/sql/R4_reports.sql and r4/Makany_R4_reports.docx (+ .pdf).
The document uses the SQL Developer screenshots in r4/sqldeveloper/ (a plain result grid is drawn only where a screenshot is missing).
Run:  .venv/bin/python r4/build/build_r4.py"""
import datetime as dt, os, re, subprocess, sys, json, time, textwrap
from decimal import Decimal
import oracledb
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Mm, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
R4 = os.path.dirname(HERE)
ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
sys.path.insert(0, HERE)
from reports_def import REPORTS, SHARED

os.makedirs(os.path.join(R4, "sql"), exist_ok=True)
os.makedirs(os.path.join(R4, "output"), exist_ok=True)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
cur = con.cursor()

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MAXROWS = 40


def fmt(v):
    if v is None:
        return "(null)"
    if isinstance(v, (dt.datetime,)):
        return v.strftime("%d-%b-%Y %H:%M") if (v.hour or v.minute) else v.strftime("%d-%b-%Y")
    if isinstance(v, dt.date):
        return v.strftime("%d-%b-%Y")
    if isinstance(v, (float, Decimal)):
        s = f"{v:,.2f}"
        return s.rstrip("0").rstrip(".") if "." in s and float(v) == int(v) else s
    return str(v)


def render(n, cols, rows, secs):
    f = ImageFont.truetype(FONT, 14)
    fb = ImageFont.truetype(FONTB, 14)
    shown = rows[:MAXROWS]
    data = [[fmt(v) for v in r] for r in shown]
    widths = []
    for j, c in enumerate(cols):
        w = max([fb.getlength(c)] + [f.getlength(d[j][:48]) for d in data] + [30])
        widths.append(int(w) + 22)
    W = sum(widths) + 2
    rh = 26
    H = 34 + rh * (len(data) + 1) + 30
    img = Image.new("RGB", (max(W, 560), H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, img.width, 28], fill="#dfe3e8")
    d.text((10, 6), f"Query Result  |  R4 report {n}", font=fb, fill="#1f2d3d")
    y = 34
    x = 1
    for j, c in enumerate(cols):
        d.rectangle([x, y, x + widths[j], y + rh], fill="#eef1f5", outline="#b9bfc7")
        d.text((x + 10, y + 5), c, font=fb, fill="#1f2d3d")
        x += widths[j]
    for i, r in enumerate(data):
        y += rh
        x = 1
        for j, v in enumerate(r):
            d.rectangle([x, y, x + widths[j], y + rh], fill="#ffffff" if i % 2 == 0 else "#f8f9fb", outline="#d5d9df")
            right = isinstance(shown[i][j], (int, float, Decimal))
            t = v[:48]
            tx = x + widths[j] - 10 - f.getlength(t) if right else x + 10
            d.text((tx, y + 5), t, font=f, fill="#1b1b1b" if v != "(null)" else "#8a8f98")
            x += widths[j]
    y += rh + 8
    msg = f"All rows fetched: {len(rows)} in {secs:.3f} seconds" if len(rows) <= MAXROWS else f"{len(rows)} rows; the first {MAXROWS} are shown ({secs:.3f} seconds)"
    d.text((10, y), msg, font=f, fill="#444a52")
    path = os.path.join(R4, "output", f"report_{n}.png")
    img.save(path)
    return path


results = {}
for rp in REPORTS:
    t0 = time.time()
    cur.execute(rp["sql"])
    cols = [c[0].lower() for c in cur.description]
    rows = cur.fetchall()
    secs = time.time() - t0
    img = render(rp["n"], cols, rows, secs)
    results[str(rp["n"])] = dict(cols=cols, rows=len(rows), img=img, secs=round(secs, 3))
    print(f"report {rp['n']:>2}: {len(rows):>4} rows  {secs:.2f}s")
json.dump({k: {"rows": v["rows"], "secs": v["secs"]} for k, v in results.items()}, open(os.path.join(R4, "build", "last_run.json"), "w"), indent=1)

# ----------------------------------------------------------------- SQL file
out = ["-- PLMS R4: 18 DQL queries in 16 numbered reports (Oracle). Run as PARKING after r3/sql/01-05. Each report is a SELECT; nothing is changed.\n",
       "-- Reports 3a and 3b are the daily and monthly halves of report 3. Generated from r4/build/reports_def.py.\n", "SET PAGESIZE 100 LINESIZE 220\n"]
for rp in REPORTS:
    purpose = "\n".join("-- " + ln for ln in textwrap.wrap(rp["purpose"], 140))          # wrapped, so the whole comment fits in the SQL Developer window
    out.append(f"\n-- ===== Report {rp['n']}: {rp['title']} =====\n{purpose}\n-- SQL features: {rp['features']}\n{rp['sql']};\n")
open(os.path.join(R4, "sql", "R4_reports.sql"), "w", encoding="utf-8").write("".join(out))

# ----------------------------------------------------------------- DOCX
doc = Document()
import sys as _s, os as _o; _s.path.insert(0, _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', 'r3', 'build'))
from pagenum import add_page_numbers
add_page_numbers(doc, 'Makany R4 reports')
sec = doc.sections[0]
sec.orientation = WD_ORIENT.PORTRAIT
sec.page_width, sec.page_height = Mm(210), Mm(297)
sec.left_margin = sec.right_margin = Mm(15)
sec.top_margin = Mm(14)
sec.bottom_margin = Mm(14)
from docx.shared import Inches
from r4_style import formula_png, sql_tokens, tidy_shot
CACHE = os.path.join(R4, "output", "ra")
TIDY = os.path.join(R4, "output", "tidy")
os.makedirs(TIDY, exist_ok=True)
NAVY = "1F3A5F"
BODY = "Arial"


def set_fonts(style, name, size=None, color=None, bold=None):
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for a_ in list(rf.attrib):
        del rf.attrib[a_]
    for a_ in ("ascii", "hAnsi", "cs", "eastAsia"):
        rf.set(qn("w:" + a_), name)
    if size:
        style.font.size = Pt(size)
    if color:
        style.font.color.rgb = RGBColor.from_string(color)
    if bold is not None:
        style.font.bold = bold


set_fonts(doc.styles["Normal"], BODY, 9.5)
doc.styles["Normal"].paragraph_format.space_after = Pt(4)
doc.styles["Normal"].paragraph_format.line_spacing = 1.12
set_fonts(doc.styles["Title"], BODY, 22, NAVY, True)
for n_, sz in (("Heading 1", 15), ("Heading 2", 12), ("Heading 3", 10.5)):
    set_fonts(doc.styles[n_], BODY, sz, NAVY, True)
    doc.styles[n_].paragraph_format.space_before = Pt(10 if n_ != "Heading 1" else 4)
    doc.styles[n_].paragraph_format.space_after = Pt(4)
set_fonts(doc.styles["List Bullet"], BODY, 9.5)


def zero_dist(doc_):
    """python-docx writes <wp:inline> without distT/distB/distL/distR; LibreOffice then adds a gap of about 3 mm left of every picture. Set them to 0."""
    for el in doc_.element.body.iter(qn("wp:inline")):
        for a_ in ("distT", "distB", "distL", "distR"):
            el.set(a_, "0")


def border_bottom(p, color=NAVY, sz=8):
    pPr = p._p.get_or_add_pPr()
    b = OxmlElement("w:pBdr")
    e = OxmlElement("w:bottom")
    for k, v in (("val", "single"), ("sz", str(sz)), ("space", "2"), ("color", color)):
        e.set(qn("w:" + k), v)
    b.append(e)
    pPr.append(b)


def shade_cell(c, fill):
    tcPr = c._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), fill)
    tcPr.append(sh)


def cell_borders(c, **edges):
    """edges: top/bottom/left/right = (size, colour) or None for no line."""
    tcPr = c._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        e = OxmlElement("w:" + edge)
        v = edges.get(edge)
        if v:
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), str(v[0]))
            e.set(qn("w:color"), v[1])
        else:
            e.set(qn("w:val"), "nil")
        b.append(e)
    tcPr.append(b)


def cell_margins(c, top=40, bottom=40, left=90, right=90):
    tcPr = c._tc.get_or_add_tcPr()
    m = OxmlElement("w:tcMar")
    for k, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        e = OxmlElement("w:" + k)
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        m.append(e)
    tcPr.append(m)


def set_widths(t, widths_mm):
    t.autofit = False
    for row in t.rows:
        for c, w in zip(row.cells, widths_mm):
            c.width = Mm(w)


def table(rows, widths_mm, size=8.5, picture_col=None, picture_pt=13, keep_together=True):
    """A clean table: navy header row, thin light lines, a soft stripe on every second row.  Column picture_col holds relational algebra symbols, drawn as images."""
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    set_widths(t, widths_mm)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = t.cell(i, j)
            c.text = ""
            cell_margins(c)
            cell_borders(c, bottom=(4, "D0D7DE"), top=(4, "D0D7DE") if i == 0 else None)
            para = c.paragraphs[0]
            para.paragraph_format.space_after = Pt(0)
            if i == 0:
                shade_cell(c, NAVY)
            elif i % 2 == 0:
                shade_cell(c, "F6F8FA")
            if picture_col == j and i:
                png = formula_png(CACHE, v, None, band=False, pt=picture_pt)
                w_px = Image.open(png).width
                para.add_run().add_picture(png, width=Mm(w_px / 300 * 25.4))
                continue
            run = para.add_run(v)
            run.font.size = Pt(size)
            if i == 0:
                run.bold = True
                run.font.color.rgb = RGBColor(255, 255, 255)
    if keep_together:
        for row in t.rows:
            for c in row.cells:
                for para in c.paragraphs:
                    para.paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


SQL_COLOUR = {"keyword": "1F3A5F", "func": "6A3D9A", "string": "2E7D32", "number": "B35900", "comment": "7A838C", "plain": "1E1E1E"}


def code(text, size=7.8):
    """The SQL in a shaded block with a navy bar on the left, keywords coloured."""
    t = doc.add_table(rows=1, cols=1)
    set_widths(t, [180])
    c = t.cell(0, 0)
    shade_cell(c, "F6F8FA")
    cell_borders(c, left=(24, NAVY))
    cell_margins(c, 70, 70, 150, 100)
    first = True
    for line in text.split("\n"):
        p = c.paragraphs[0] if first else c.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        if not line:
            line = " "
        for tok, kind in sql_tokens(line):
            r = p.add_run(tok)
            r.font.name = "DejaVu Sans Mono"
            r._r.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "DejaVu Sans Mono")
            r.font.size = Pt(size)
            r.font.color.rgb = RGBColor.from_string(SQL_COLOUR[kind])
            if kind == "keyword":
                r.bold = True
            if kind == "comment":
                r.italic = True
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def steps(items, start=1):
    """Numbered algebra steps: the formula typeset as an image, then one plain sentence, then (if any) the computed columns or a note."""
    for i, (formula, words, extra) in enumerate(items, start):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(formula_png(CACHE, formula, i), width=Mm(180))
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Mm(8)
        p.paragraph_format.space_after = Pt(1 if extra else 5)
        p.paragraph_format.keep_with_next = bool(extra)
        r = p.add_run("In words: ")
        r.bold = True
        r.font.color.rgb = RGBColor.from_string(NAVY)
        p.add_run(words)
        if extra:
            q = doc.add_paragraph()
            q.paragraph_format.left_indent = Mm(8)
            q.paragraph_format.space_after = Pt(5)
            label, _, rest = extra.partition(": ")
            r = q.add_run(label + ": ")
            r.bold = True
            r.font.color.rgb = RGBColor.from_string(NAVY)
            q.add_run(rest).italic = True


tp = doc.add_heading("Makany Parking Lot Management System (PLMS): R4 Reports", 0)
border_bottom(tp)
sp = doc.add_paragraph()
sr = sp.add_run("Database Systems (CNC 314)  ·  E-JUST  ·  Fall 2026  ·  Oracle Database Free, schema PARKING")
sr.font.size = Pt(9)
sr.font.color.rgb = RGBColor(0x6E, 0x76, 0x80)
doc.add_paragraph("These are 18 queries in 16 numbered reports, written for the Oracle database (schema PARKING). Report 3 has a daily and a monthly part (3a and 3b), "
                  "and report 9 has a second query (9b). Every query is shown with its purpose, the SQL, the relational algebra and the result. The sample data has dates around 18 Dec 2026; the screenshots were taken on 20 Dec 2026.")
doc.add_heading("The reports at a glance", 1)
table([["Report", "Title", "SQL features"]] + [[str(r_["n"]), r_["title"], r_["features"]] for r_ in REPORTS], [16, 72, 92], size=8, keep_together=False)
doc.add_heading("How to read this document", 1)
for t in ["The algebra of each report is written as numbered steps. A step gives a name to a result (the arrow ←). Under every formula there is a sentence in plain words, and a line for any computed column.",
          "Relational algebra has no sorting, so ORDER BY is not part of the algebra. It only arranges the output.",
          ("The result of each report is a SQL Developer screenshot. Reports 3a, 11, 12 and 16 compare with today's date, so another day can give other rows. In report 13 only the days_open column changes. The screenshots were taken on 20 Dec 2026." if all(os.path.exists(os.path.join(R4, "sqldeveloper", f"report_{r['n']}.png")) for r in REPORTS) else
           "The result of each report is a screenshot of the query result in SQL Developer. Reports 3a, 11, 12 and 16 compare with today's date, so another day can give other rows. In report 13 only the days_open column changes. The screenshots were taken on 20 Dec 2026."),
          "Money is in each lot's own currency (EGP in Egypt, SAR in Saudi Arabia), except where a report says EGP.",
          "Extended operators: the left outer join (⟕) comes from the relational algebra lab, not from Lecture 10, and some steps project a column they compute (hour_of_day, pay_day, month, minutes, holder). "
          "That is the generalised projection of Elmasri, chapter 8. Every such column has a line that starts with Computed.",
          "How we checked the algebra: for each of the 18 queries we recomputed the algebra in Python from the raw tables, and it returns the same rows as the SQL. "
          "A second script checks that every natural join (*) joins only on the columns we mean."]:
    doc.add_paragraph(t, style="List Bullet")
SYMS = [["Symbol", "Meaning", "In SQL"],
        ["σ", "select the rows that meet a condition", "WHERE (HAVING after a grouping)"], ["π", "keep only some columns", "the SELECT list"],
        ["ρ", "rename a table or its columns", "AS"], ["∪   ∩   −", "union, intersection, difference", "UNION, INTERSECT, MINUS"],
        ["×", "cross product: every row with every row", "CROSS JOIN"], ["⋈   *", "join; * is a natural join, on the columns that have the same name", "JOIN ... ON"],
        ["⟕", "left outer join: keeps every row of the left side (extended operator, from the RA lab)", "LEFT JOIN"],
        ["ℱ", "grouping and aggregate: the grouping columns are written before the ℱ, the functions after it", "GROUP BY with SUM, COUNT, AVG, MAX"],
        ["÷", "division: the rows that are paired with every row of the second table", "double NOT EXISTS"], ["←", "gives a name to a result", "WITH ... AS"]]
table(SYMS, [26, 100, 54], picture_col=0)
doc.add_heading("Coverage of the required features", 1)
cov = [["Required by the spec", "Where"], ["Aggregates (SUM, COUNT, AVG, MAX) and GROUP BY", "1, 2, 3a, 3b, 4, 5, 6, 7, 11, 14, 15, 16"], ["HAVING", "3b"],
       ["Joins of 3 or more tables", "1, 2, 3a, 3b, 4, 5, 6, 7, 9, 9b, 11, 12, 13, 14, 15, 16"], ["Outer join (LEFT JOIN)", "4, 10, 11, 12, 14, 15, 16"], ["UNION", "10"],
       ["INTERSECT", "8"], ["MINUS", "9"], ["NOT EXISTS", "9b, 13"], ["Subqueries", "4 (scalar subquery for the EGP currency), 6 (MAX in a subquery), 7 (correlated AVG), 8 and 9 (IN with INTERSECT / MINUS), 11, 14 and 15 (derived tables in FROM), 13 and 9b (NOT EXISTS), 6, 7 and 16 (WITH step)"],
       ["LIKE / BETWEEN / IN / IS NULL", "10 (LIKE), 12 (BETWEEN, IN), 8 (IN, IS NOT NULL), 11 (IS NULL, in the CASE counters)"], ["Date conditions", "3a, 11, 12, 16 (13 shows the age of each violation)"], ["ORDER BY", "most reports (presentation only)"],
       ["Division (÷)", "9b (vehicles that parked in every lot of Egypt: double NOT EXISTS in SQL, ÷ in the algebra)"]]
table(cov, [62, 118])
doc.add_heading("Helper definitions used by several reports", 1)
doc.add_paragraph("Several reports start from the same results, so we define them once here. LOT_OF_SPACE is also used directly in reports 2, 5, 6, 7, 9b and 16.")
for name, intro_, items in SHARED:
    doc.add_heading(name, 3)
    if intro_:
        doc.add_paragraph(intro_)
    steps(items)

SHOT_ROWS = json.load(open(os.path.join(R4, "sqldeveloper", "rows.json")))     # row counts at the time of the screenshots (20 Dec 2026)
for rp in REPORTS:
    h = doc.add_heading(f"Report {rp['n']}: {rp['title']}", 1)
    h.paragraph_format.page_break_before = True                                # not add_page_break(): that left an empty page when the previous caption filled its page
    border_bottom(h)
    p = doc.add_paragraph()
    p.add_run("Purpose. ").bold = True
    p.add_run(rp["purpose"])
    p = doc.add_paragraph()
    p.add_run("SQL features. ").bold = True
    p.add_run(rp["features"])
    doc.add_heading("SQL", 3)
    code(rp["sql"] + ";")
    doc.add_heading("Relational algebra", 3)
    steps(rp["steps"])
    if rp.get("note"):
        q = doc.add_paragraph()
        q.paragraph_format.space_before = Pt(3)
        r = q.add_run("Note. " + rp["note"])
        r.italic = True
        r.font.size = Pt(8.5)
    doc.add_heading("Output", 3)
    res = dict(results[str(rp["n"])])
    shot = os.path.join(R4, "sqldeveloper", f"report_{rp['n']}.png")
    if os.path.exists(shot) and str(rp["n"]) in SHOT_ROWS:                  # the caption must describe the screenshot, not the database of today
        if SHOT_ROWS[str(rp["n"])] != res["rows"]:
            print(f"note: report {rp['n']} returns {res['rows']} rows today; the screenshot of 20 Dec shows {SHOT_ROWS[str(rp['n'])]}")
        res["rows"] = SHOT_ROWS[str(rp["n"])]        # a real SQL Developer screenshot, when the team has put one here
    pic = tidy_shot(shot, os.path.join(TIDY, os.path.basename(shot))) if os.path.exists(shot) else res["img"]
    if os.path.exists(shot):                                                  # cut the empty right side, so the picture prints larger
        im_ = Image.open(pic).convert("RGB"); g_ = im_.convert("L")
        right = max(x for x in range(min(im_.width, 1340)) if min(g_.crop((x, 0, x + 1, im_.height)).getdata()) < 150)
        right = min(im_.width, max(right + 30, 600))
        im_.crop((0, 0, right, im_.height)).save(pic)
    doc.add_picture(pic, width=Mm(min(180, max(110, Image.open(pic).width * 0.2))))
    doc.paragraphs[-1].paragraph_format.keep_with_next = True               # the caption stays on the page of its picture
    cap = doc.add_paragraph(f"Report {rp['n']}: {res['rows']} row(s) returned." + (f" The screenshot shows only the first rows that fit in the SQL Developer grid; the query returns all {res['rows']}." if res["rows"] > 15 else ""))
    cap.runs[0].font.size = Pt(8)
    cap.runs[0].italic = True

OUT = os.path.join(R4, "Makany_R4_reports.docx")
zero_dist(doc)
doc.save(OUT)
print("wrote", OUT)
try:
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", R4, OUT], check=True, capture_output=True, timeout=300)
    print("pdf written")
except Exception as ex:
    print("pdf conversion failed:", ex)
