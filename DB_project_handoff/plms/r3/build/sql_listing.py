"""Builds r3/Makany_R3_SQL_code.pdf: the SQL coding (spec: 'Schemas, SQL coding, Screenshots from the database state').
Prints the DDL, constraints, indexes, triggers and the bonus scripts from the real .sql files, then the
database-state screenshots in r3/screens/ if they exist.  Run: .venv/bin/python -I r3/build/sql_listing.py"""
import os, glob, textwrap
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(P, "r3", "Makany_R3_SQL_code.pdf")
FILES = [
 ("r3/sql/00_create_user.sql", "Schema owner PARKING"),
 ("r3/sql/01_create_tables.sql", "R3: all 78 tables (columns, data types, NOT NULL, DEFAULT, PRIMARY KEY)"),
 ("r3/sql/02_constraints.sql", "R3: foreign keys, UNIQUE, CHECK (including the exclusive-arc rules)"),
 ("r3/sql/03_indexes.sql", "R3: indexes (foreign keys, function-based unique indexes, 12 query-optimization indexes)"),
 ("r3/sql/04_triggers.sql", "R3: business rules R01 to R27 as triggers, time functions, space status"),
 ("bonus/sql/06_audit.sql", "Bonus: audit triggers on 30 tables and the secure login package PKG_PLMS"),
 ("bonus/sql/07_views.sql", "Bonus: views and public synonyms"),
 ("bonus/sql/07b_manager_views.sql", "Bonus: manager views, one lot only (generated)"),
 ("bonus/sql/08_roles.sql", "Bonus: 8 roles, GRANT and REVOKE"),
 ("bonus/sql/09_users_synonyms.sql", "Bonus: demo users, proxy login, kiosk gateway (passwords come from the environment)"),
 ("bonus/sql/10_revoke_demo.sql", "Bonus: REVOKE demonstration"),
 ("bonus/sql/11_exit_fee.sql", "Bonus: FN_EXIT_FEE (the exit fee in PL/SQL)"),
 ("bonus/sql/12_kiosk.sql", "Bonus: kiosk package PKG_KIOSK (pay by plate, and the QR pass flow: register, enter, quote)"),
 ("bonus/sql/13_lot_map.sql", "Bonus: live lot map views V_LOT_MAP and V_MGR_LOT_MAP (read only)"),
 ("bonus/sql/14_optimizer_stats.sql", "Bonus: optimizer statistics (DBMS_STATS) for query optimization"),
]
W, H = A4
FS, LH, LM, TM, BM = 6.6, 7.5, 34, 40, 34
CW = 0.6 * FS
COLS = int((W - 2 * LM) / CW)
c = canvas.Canvas(OUT, pagesize=A4)
c.setTitle("PLMS R3 SQL coding (Makany Parking Lot Management System)")
page = [0]
def footer(label):
    page[0] += 1
    c.setFont("Helvetica", 7); c.setFillGray(0.35)
    c.drawString(LM, 20, "Makany PLMS - SQL coding - " + label); c.drawRightString(W - LM, 20, "page %d" % page[0]); c.setFillGray(0)
def new(label):
    footer(label); c.showPage()
# cover / index
c.setFont("Helvetica-Bold", 16); c.drawString(LM, H - 60, "Makany Parking Lot Management System (PLMS) - SQL coding")
c.setFont("Helvetica", 9.5)
y = H - 84
for t in ["Database Systems (CNC 314), E-JUST. Oracle Database Free. Schema owner PARKING.",
          "This printout is the SQL coding of R3 and of the Bonus, taken from the .sql files that built the database.",
          "Run order on an empty database: 00, 01, 02, 03, 04, 05 (sample data, not printed: " + str(sum(1 for l in open(os.path.join(P, "r3/sql/05_sample_data.sql"), encoding="utf-8") if l.startswith("INSERT"))) + " INSERT lines), then 11, 06, 07, 07b, 08, 13, 12, 14, 09 (as SYSTEM), 10. rebuild.sh runs exactly this order.",
          "The same files are in the folders r3/sql and bonus/sql. Section 'Database state' at the end shows SQL Developer screenshots of the built database."]:
    for part in textwrap.wrap(t, 108):
        c.drawString(LM, y, part); y -= 12
    y -= 3
y -= 8; c.setFont("Helvetica-Bold", 9.5); c.drawString(LM, y, "File"); c.drawString(LM + 190, y, "Lines"); c.drawString(LM + 230, y, "Content"); y -= 4
c.setFont("Helvetica", 8.5)
for f, d in FILES:
    y -= 13
    n = len(open(os.path.join(P, f), encoding="utf-8").read().splitlines())
    c.drawString(LM, y, f); c.drawRightString(LM + 218, y, str(n))
    for k, part in enumerate(textwrap.wrap(d, 70)):         # the description wraps inside the page instead of running off its edge
        if k:
            y -= 10
        c.drawString(LM + 230, y, part)
new("index")
for f, d in FILES:
    lines = open(os.path.join(P, f), encoding="utf-8").read().replace("\t", "    ").splitlines()
    out = []
    for ln in lines:
        w = textwrap.wrap(ln, COLS, subsequent_indent="      ", drop_whitespace=False, replace_whitespace=False) or [""]
        out += w
    per = int((H - TM - BM) / LH) - 3
    n = 0
    for i in range(0, len(out), per):
        c.setFont("Helvetica-Bold", 8); c.drawString(LM, H - 28, f + "  -  " + d)
        c.setLineWidth(0.4); c.line(LM, H - 32, W - LM, H - 32)
        c.setFont("Courier", FS)
        yy = H - TM - 4
        for ln in out[i:i + per]:
            c.drawString(LM, yy, ln); yy -= LH
        new(f)
# database-state screenshots
shots = sorted(glob.glob(os.path.join(P, "r3", "screens", "state_*.png")))
CAP = {}
cap_file = os.path.join(P, "r3", "screens", "captions.txt")
if os.path.exists(cap_file):
    for ln in open(cap_file, encoding="utf-8"):
        if "|" in ln: k, v = ln.rstrip("\n").split("|", 1); CAP[k.strip()] = v.strip()
for s in shots:
    key = os.path.basename(s)
    c.setFont("Helvetica-Bold", 8.5); c.drawString(LM, H - 50, "Database state " + CAP.get(key, key))
    img = ImageReader(s); iw, ih = img.getSize()
    wmax = W - 2 * LM; sc = wmax / iw
    c.drawImage(img, LM, H - 70 - ih * sc, wmax, ih * sc)
    c.setLineWidth(0.5); c.rect(LM, H - 70 - ih * sc, wmax, ih * sc)
    new("database state")
c.save(); print("wrote", OUT, page[0], "pages")
