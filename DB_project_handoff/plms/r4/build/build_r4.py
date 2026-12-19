# -*- coding: utf-8 -*-
"""Build R4: run every report on the live database, render each output as an image, write r4/sql/R4_reports.sql and
r4/Makany_R4_reports.docx (+ .pdf).  The output images are renderings of the real query results (a result grid), not SQL Developer screenshots.
Run:  .venv/bin/python r4/build/build_r4.py"""
import datetime as dt, os, re, subprocess, sys, json, time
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
from reports_def import REPORTS, SHARED_RA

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
out = ["-- PLMS R4: the 16 DQL reports (Oracle). Run as PARKING after r3/sql/01-05. Each report is a SELECT; nothing is changed.\n",
       "-- Reports 3a and 3b are the daily and monthly halves of report 3. Generated from r4/build/reports_def.py.\n", "SET PAGESIZE 100 LINESIZE 220\n"]
for rp in REPORTS:
    out.append(f"\n-- ===== Report {rp['n']}: {rp['title']} =====\n-- {rp['purpose']}\n-- SQL features: {rp['features']}\n{rp['sql']};\n")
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
st = doc.styles["Normal"]
st.font.name = "Arial"
st.font.size = Pt(9.5)
for n_, sz in (("Heading 1", 15), ("Heading 2", 12), ("Heading 3", 10.5)):
    doc.styles[n_].font.name = "Arial"
    doc.styles[n_].font.size = Pt(sz)
    doc.styles[n_].font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
SYM = "DejaVu Sans"


def shade(p, color):
    pPr = p._p.get_or_add_pPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), color)
    pPr.append(sh)


def code(text, size=7.6, color="F2F4F7"):
    for line in text.split("\n"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.left_indent = Mm(2)
        shade(p, color)
        r = p.add_run(line if line else " ")
        r.font.name = "Courier New"
        r.font.size = Pt(size)


def ra(text, size=9):
    """Render RA text: _{...} becomes a subscript."""
    for line in text.split("\n"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.left_indent = Mm(2)
        shade(p, "F7F3E8")
        pos = 0
        for m in re.finditer(r"_\{([^{}]*)\}", line):
            if m.start() > pos:
                r = p.add_run(line[pos:m.start()])
                r.font.name = SYM
                r.font.size = Pt(size)
            r = p.add_run(m.group(1))
            r.font.name = SYM
            r.font.size = Pt(size - 1.5)
            r.font.subscript = True
            pos = m.end()
        r = p.add_run(line[pos:] if line[pos:] else " ")
        r.font.name = SYM
        r.font.size = Pt(size)


doc.add_heading("Makany Parking Lot Management System (PLMS): R4 Reports", 0)
doc.add_paragraph("Database Systems (CNC 314), E-JUST, Fall 2026. Sixteen DQL reports on the Oracle database (schema PARKING). Each report gives its purpose, the SQL, the relational algebra and the output "
                  "produced by running the query on the sample data (dates around 18 Dec 2026).")
doc.add_heading("How to read this document", 1)
for t in ["Relational algebra follows Lecture 10 and the RA lab: σ select, π project, ρ rename, ∪ union, ∩ intersection, − difference, × product, ⋈ join (* natural join), ÷ division, ℱ aggregate with the grouping "
          "attributes written on the left, ⟕ left outer join (from the RA lab), ← assignment. A subscript holds a condition, an attribute list or a function.",
          "Relational algebra has no sorting or top-N operator, so ORDER BY in the SQL only arranges the output and is not part of the algebra. Computed columns (a percentage, a difference, a string joined "
          "with ∘) are marked next to the expression.",
          ("The output of each report is a SQL Developer screenshot of the query run on the database. Reports 1, 2, 3a, 11, 12, 13 and 16 depend on today's date or on the current state, so a live run on another day gives different rows." if all(os.path.exists(os.path.join(R4, "sqldeveloper", f"report_{r['n']}.png")) for r in REPORTS) else
           "The output images are renderings of the real result of each query on the database (a result grid, with the number of rows; long results show the first 40 rows). They are NOT SQL Developer screenshots: the same queries are in R4_reports.sql, ready to run in SQL Developer for the screenshots the TA may expect. A report whose file r4/sqldeveloper/report_<n>.png exists uses that screenshot instead."),
          "How the algebra was checked: r4/build/check_joins.py confirms that every natural join (*) in the algebra shares exactly the attribute names it means to share; r4/build/verify_ra.py re-implements the algebra of 17 of the 18 report variants by hand in Python from the raw tables and compares the result with the rows the SQL returns (report 2 is not covered). "
          "Neither script parses the printed algebra text, so the text itself was also read against the SQL by an independent reviewer.",
          "Report 3 has two parts (daily and monthly). Reports 3, 4 and 5 use the shared definitions below. Money is in each lot's own currency (EGP in Egypt, SAR in Saudi Arabia) except where the report says EGP."]:
    doc.add_paragraph(t, style="List Bullet")
doc.add_heading("Coverage of the required features", 1)
cov = [["Required by the spec", "Where"], ["Aggregates (SUM, COUNT, AVG, MAX) and GROUP BY", "1, 2, 3a, 3b, 4, 5, 6, 7, 11, 14, 15, 16"], ["HAVING", "3b, 16"],
       ["Joins of 3 or more tables", "1, 3a, 3b, 4, 5, 6, 7, 9, 11, 12, 13, 14, 16"], ["Outer join (LEFT JOIN)", "2, 4, 5, 10, 11, 12, 14, 15"], ["UNION", "10 (UNION); UNION ALL inside the CTE of 3a, 3b, 4"],
       ["INTERSECT", "8"], ["MINUS", "9"], ["NOT EXISTS", "13"], ["Subqueries", "4 and 5 (scalar subquery for the EGP currency), 6 (MAX in a subquery), 7 (correlated AVG), 8 and 9 (IN with INTERSECT / MINUS), 16 (derived tables)"],
       ["LIKE / BETWEEN / IN / IS NULL", "10 (LIKE), 12 (BETWEEN, IN), 8 (IN, IS NOT NULL), 11 (IS NULL, in the CASE counters)"], ["Date conditions", "3a, 12, 13, 16"], ["ORDER BY", "most reports (presentation only)"],
       ["Division (÷)", "9b (vehicles that parked in every lot of Egypt: double NOT EXISTS in SQL, ÷ in the algebra)"]]
t = doc.add_table(rows=len(cov), cols=2)
t.style = "Table Grid"
for i, r in enumerate(cov):
    for j, v in enumerate(r):
        c = t.cell(i, j)
        c.text = ""
        run = c.paragraphs[0].add_run(v)
        run.font.size = Pt(8.5)
        run.bold = i == 0
doc.add_heading("Shared definitions (relational algebra)", 1)
for name, expr, note in SHARED_RA:
    doc.add_paragraph(f"{name}: {note}.").paragraph_format.space_after = Pt(1)
    ra(f"{name} ←\n  " + expr if "\n" in expr else f"{name} ← {expr}")
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

for rp in REPORTS:
    doc.add_page_break()
    doc.add_heading(f"Report {rp['n']}: {rp['title']}", 1)
    p = doc.add_paragraph()
    p.add_run("Purpose. ").bold = True
    p.add_run(rp["purpose"])
    p = doc.add_paragraph()
    p.add_run("SQL features. ").bold = True
    p.add_run(rp["features"])
    doc.add_heading("SQL", 3)
    code(rp["sql"] + ";")
    doc.add_heading("Relational algebra", 3)
    ra(rp["ra"])
    if rp.get("note"):
        q = doc.add_paragraph()
        q.paragraph_format.space_before = Pt(3)
        r = q.add_run("Note. " + rp["note"])
        r.italic = True
        r.font.size = Pt(8.5)
    doc.add_heading("Output", 3)
    res = results[str(rp["n"])]
    shot = os.path.join(R4, "sqldeveloper", f"report_{rp['n']}.png")        # a real SQL Developer screenshot, when the team has put one here
    pic = shot if os.path.exists(shot) else res["img"]
    doc.add_picture(pic, width=Mm(min(180, max(110, Image.open(pic).width * 0.2))))
    cap = doc.add_paragraph(f"Report {rp['n']}: {res['rows']} row(s) returned." + (f" The screenshot shows only the first rows that fit in the SQL Developer grid; the query returns all {res['rows']}." if res["rows"] > 15 else ""))
    cap.runs[0].font.size = Pt(8)
    cap.runs[0].italic = True

OUT = os.path.join(R4, "Makany_R4_reports.docx")
doc.save(OUT)
print("wrote", OUT)
try:
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", R4, OUT], check=True, capture_output=True, timeout=300)
    print("pdf written")
except Exception as ex:
    print("pdf conversion failed:", ex)
