"""R3 data dictionary generator.  Reads r2/model.json, er_conceptual.json, review/counts.json and checks the live database,
then writes r3/Makany_R3_data_dictionary.docx (and .pdf with LibreOffice).
Run:  .venv/bin/python r3/build/dictionary.py
"""
import json, os, re, subprocess, sys
import oracledb
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Mm, RGBColor

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
PLMS = os.path.join(ROOT, "DB_project_handoff", "plms")
M = json.load(open(os.path.join(PLMS, "r2", "model.json")))
ER = json.load(open(os.path.join(PLMS, "r2", "data", "er_conceptual.json")))
C = json.load(open(os.path.join(ROOT, "review", "counts.json")))
T = {e["name"]: e for e in M["entities"]}
OUT = os.path.join(PLMS, "r3", "Makany_R3_data_dictionary.docx")

# ---------------------------------------------------------------- live database check (the dictionary must equal what Oracle holds)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
cur = con.cursor()
cur.execute("select table_name, column_name, data_type, data_length, char_length, data_precision, data_scale, nullable, column_id from user_tab_cols where hidden_column='NO' order by table_name, column_id")
DB = {}
for t, c, dt_, dl, cl, pr, sc, nl, cid in cur.fetchall():
    DB.setdefault(t, []).append((c, dt_, cl, pr, sc, nl))
bad = []
for e in M["entities"]:
    cols = [a["name"].upper() for a in e["attributes"]]
    live = [x[0] for x in DB.get(e["name"], [])]
    if cols != live:
        bad.append((e["name"], cols, live))
if bad:
    print("dictionary and database differ:", bad[:3]); sys.exit(1)
print("dictionary == database column lists for all", len(T), "tables")
chk = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_db.py")], capture_output=True, text=True)
if chk.returncode != 0:
    print(chk.stdout[-800:]); sys.exit("the database differs from the model: the dictionary is not built")
print("check_db.py: types, NULL flags, foreign keys and all counts equal the model")


def dbn(sql):
    cur.execute(sql)
    return cur.fetchone()[0]


DBC = dict(tables=dbn("select count(*) from user_tables"), columns=dbn("select count(*) from user_tab_cols c where c.hidden_column='NO' and c.virtual_column='NO' and c.table_name in (select table_name from user_tables)"),
           fks=dbn("select count(*) from user_constraints where constraint_type='R'"), uq=dbn("select count(*) from user_constraints where constraint_type='U'"),
           ck=dbn("select count(*) from user_constraints where constraint_type='C' and generated='USER NAME'"), fbi=dbn("select count(*) from user_indexes where index_type like 'FUNCTION-BASED%' and uniqueness='UNIQUE'"))
assert DBC["tables"] == C["tables"] and DBC["columns"] == C["columns"] and DBC["fks"] == C["foreign_keys"] and DBC["uq"] == C["unique_constraints"] and DBC["ck"] == C["check_constraints"] and DBC["fbi"] == C["function_based_indexes"]

from describe import SNAP, CACHE, SPECIAL, human, parse_in, col_checks, describe as _describe, source, dtype, constraint_text


ROLE = {
    ("GATE_OVERRIDE", "employee_id"): "Employee who authorized the override (FR-22).",
    ("GATE_OVERRIDE", "reason"): "Reason for the override.",
    ("MAINTENANCE_LOG", "employee_id"): "Technician (employee) who did the visit (FR-19).",
    ("BLACKLIST", "employee_id"): "Employee who added the entry (FR-27).",
    ("BLACKLIST", "reason"): "Reason the vehicle or customer was blacklisted.",
    ("LOST_TICKET_REPORT", "employee_id"): "Employee who verified the driver (FR-43).",
    ("VALET_REQUEST", "employee_id"): "Valet attendant (employee) who handles the request.",
    ("REFUND", "employee_id"): "Employee who approved the refund (FR-56).",
    ("REFUND", "reason"): "Reason for the refund.",
    ("CASH_COLLECTION", "employee_id"): "Employee who collected the cash (FR-58).",
    ("CASH_COLLECTION", "device_id"): "Kiosk the cash was collected from.",
    ("VIOLATION", "employee_id"): "Employee who issued the violation (FR-59).",
    ("INCIDENT", "employee_id"): "Employee who reported the incident (FR-61).",
    ("CHARGING_SESSION", "device_id"): "EV charger that served the session.",
    ("PLATE_RECOGNITION_EVENT", "device_id"): "Camera that read the plate.",
    ("EXCHANGE_RATE", "rate_date"): "First day of the month the rate is for.",
    ("TAX", "valid_from"): "First date the tax rate is valid.",
    ("TAX", "valid_to"): "Last date the tax rate is valid.",
    ("TARIFF", "valid_from"): "First date the tariff is valid.",
    ("TARIFF", "valid_to"): "Last date the tariff is valid.",
    ("DISCOUNT", "valid_from"): "First date the discount can be used.",
    ("DISCOUNT", "valid_to"): "Last date the discount can be used.",
    ("AUDIT_LOG", "oracle_user"): "Oracle login that made the change (default USER).",
    ("EMPLOYEE", "phone"): "Work phone number (one per employee by design).",
}


def describe(e, a):
    "describe.py also writes the Oracle column comments, so it stays as it is; the printed text is shortened here."
    if (e["name"], a["name"]) in ROLE:        # columns whose generated text is only the column name: say what the column is (SRS and model notes)
        return ROLE[(e["name"], a["name"])]
    d = re.sub(r"\bIso\b", "ISO", _describe(e, a))
    m = re.match(r"^([^:]+): refers to \w+( \(part of the primary key\)\.|\.|; optional\.)$", d)
    if m:                                     # the Constraints column already shows FK -> TABLE
        return m.group(1) + m.group(2)
    return re.sub(r" \(date\)\.$", ".", d)


def candidate_keys(e):
    "UNIQUE keys of a table as written in model.json: single columns, and column groups in brackets."
    ks = [a["name"] for a in e["attributes"] if a["unique"] and not a["pk"]]
    ks += ["(" + ", ".join(u) + ")" for u in e["unique"] if len(u) > 1]
    return ks


RULES_OF = {}
for _r in M["rules"]:
    for _t in _r["tables"]:
        RULES_OF.setdefault(_t, []).append(_r["id"])

# ---------------------------------------------------------------- document
doc = Document()
import sys as _s, os as _o; _s.path.insert(0, _o.path.join(_o.path.dirname(_o.path.abspath(__file__))))
from pagenum import add_page_numbers
add_page_numbers(doc, 'Makany R3 data dictionary')
sec = doc.sections[0]
sec.orientation = WD_ORIENT.LANDSCAPE
sec.page_width, sec.page_height = Mm(297), Mm(210)
sec.left_margin = sec.right_margin = Mm(12)
sec.top_margin = Mm(12)
sec.bottom_margin = Mm(12)
st = doc.styles["Normal"]
st.font.name = "Arial"
st.font.size = Pt(8.5)
for n, sz in (("Heading 1", 15), ("Heading 2", 11), ("Heading 3", 9.5)):
    doc.styles[n].font.name = "Arial"
    doc.styles[n].font.size = Pt(sz)
    doc.styles[n].font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), hexcolor)
    tcPr.append(sh)


def table(rows, widths, header=True, size=7.5):
    t = doc.add_table(rows=len(rows), cols=len(widths))
    t.style = "Table Grid"
    t.autofit = False
    for j, w_ in enumerate(widths):
        t.columns[j].width = Mm(w_)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = t.cell(i, j)
            c.width = Mm(widths[j])
            c.text = ""
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(str(v))
            run.font.size = Pt(size)
            if header and i == 0:
                run.bold = True
                shade(c, "DFE8F3")
    if header:
        trPr = t.rows[0]._tr.get_or_add_trPr()
        h = OxmlElement("w:tblHeader")
        h.set(qn("w:val"), "true")
        trPr.append(h)
    for r in t.rows:
        trPr = r._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        cs.set(qn("w:val"), "true")
        trPr.append(cs)
    return t


doc.add_heading("Makany Parking Lot Management System (PLMS): Data Dictionary (R3)", 0)
doc.add_paragraph("Database Systems (CNC 314), E-JUST, Fall 2026. Oracle Database Free, schema PARKING. Generated from the relational model (r2/model.json) and compared "
                  "with the Oracle catalog when this file is built (r3/build/check_db.py); the build stops if a table, column, type or NULL flag differs.")
doc.add_heading("1. How to read this dictionary", 1)
for line in [
    f"The schema has {DBC['tables']} tables, {DBC['columns']} columns, {DBC['fks']} foreign keys, {DBC['uq']} UNIQUE constraints, {DBC['ck']} CHECK constraints, "
    f"{DBC['fbi']} function-based unique indexes and {C['rules']} cross-row rules (R01 to R{C['rules']:02d}). These counts were read from the live database.",
    "Key column of the tables below: Type is the Oracle data type; Null shows NOT NULL or NULL; Default is the DEFAULT clause; Constraints lists PK, UNIQUE, FK (with ON DELETE CASCADE where used) and the CHECK "
    "that mentions the column. Exclusive-arc CHECKs span several columns and are listed in section 5.",
    "Source says where a value comes from: key (identifier), FK (link to another table), input (entered by a person, a device or the application), snapshot (a value copied at the time of an event, "
    "so later price or layout changes never rewrite history; 8 columns, BR-04) or cache (a stored copy of a derived value kept right by a trigger or a data check; 4 columns, BR-05).",
    "Derived values (for example a session's duration, an invoice total, a lot's capacity) are NOT stored; section 6 lists the 16 of them and how each is computed.",
    "Times of day are stored as minutes after midnight (0 to 1440) and displayed in 12-hour format. Every identifier is at most 30 characters and no Oracle reserved word is used.",
    "Surrogate keys are identity columns (GENERATED BY DEFAULT AS IDENTITY) on 63 tables; the 11 weak, M:N and multivalued tables use composite primary keys; the 4 subclass tables of DEVICE use the device id as key and foreign key."]:
    doc.add_paragraph(line, style="List Bullet")
doc.add_paragraph("Section 2 also lists, for each table, the cross-row rules of section 5.2 that read or check it (R01 to R27); section 3 adds the table's candidate keys.", style="List Bullet")

doc.add_heading("2. Tables at a glance", 1)
rows = [["#", "Table", "Group", "Columns", "Primary key", "Foreign keys", "Rules", "Purpose / notes"]]
for i, e in enumerate(M["entities"], 1):
    pk = ", ".join(a["name"] for a in e["attributes"] if a["pk"])
    nfk = sum(1 for a in e["attributes"] if a["fk"])
    note = (e["notes"] or "").strip().replace("\n", " ")
    if len(note) > 430:
        cut = note.rfind(". ", 0, 430)
        note = note[:cut + 1] if cut > 80 else note[:430].rsplit(" ", 1)[0] + " (continued in section 3)"
    rows.append([i, e["name"], e["group"][0], len(e["attributes"]), pk, nfk, ", ".join(RULES_OF.get(e["name"], [])), note])
table(rows, [8, 42, 13, 17, 44, 15, 24, 114], size=7)

doc.add_page_break()
doc.add_heading("3. Table by table", 1)
prev_group = None
for e in M["entities"]:
    if e["group"] != prev_group:
        doc.add_heading(e["group"], 2)
        prev_group = e["group"]
    doc.add_heading(f"{e['name']}", 3)
    pk = ", ".join(a["name"] for a in e["attributes"] if a["pk"])
    note = (e["notes"] or "").strip().replace("\n", " ")
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    ck = candidate_keys(e)
    rl = RULES_OF.get(e["name"], [])
    r = p.add_run(f"Primary key: {pk}.  Other candidate keys: {'; '.join(ck) if ck else 'none'}.  Rules: {', '.join(rl) if rl else 'none'}.  Requirements: {e['trace']}.  ")
    r.font.size = Pt(8)
    if note:
        r2_ = p.add_run(note)
        r2_.font.size = Pt(8)
        r2_.italic = True
    rows = [["Column", "Type", "Null", "Default", "Constraints", "Source", "Description"]]
    for a in e["attributes"]:
        rows.append([a["name"], dtype(a), "NOT NULL" if (a["not_null"] or a["pk"]) else "NULL",
                     a["default"] if a["default"] is not None else ("identity" if (len([x for x in e["attributes"] if x["pk"]]) == 1 and a["pk"] and not a["fk"] and a["type"].startswith("NUMBER")) else ""),
                     constraint_text(e, a), source(e, a), describe(e, a)])
    table(rows, [38, 30, 17, 18, 62, 17, 85], size=7)
    extra = [c for c in e["checks"] if "CASE WHEN" in c]
    if extra:
        q = doc.add_paragraph()
        r = q.add_run("Exclusive-arc CHECK on this table: " + " ; ".join(extra))
        r.font.size = Pt(7)
        q.paragraph_format.space_after = Pt(2)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

doc.add_page_break()
doc.add_heading("4. Foreign keys and delete behaviour", 1)
doc.add_paragraph(f"{C['foreign_keys']} foreign keys: {C['fk_on_delete']['CASCADE']} use ON DELETE CASCADE (the owner is deleted, so its weak, multivalued or subclass rows go with it); "
                  f"{C['fk_on_delete']['NO ACTION']} restrict the delete (\"restrict\" in the table below is Oracle's NO ACTION, its default, so a row that is still referred to cannot be removed). SET NULL is not used. "
                  "Oracle has no ON UPDATE CASCADE; surrogate keys never change.")
rows = [["Child table", "Column", "Parent table", "On delete"]]
for e in M["entities"]:
    for a in e["attributes"]:
        if a["fk"]:
            rows.append([e["name"], a["name"], a["fk"], "CASCADE" if a["on_delete"] == "CASCADE" else "restrict"])
table(rows, [62, 62, 62, 30], size=7)

doc.add_page_break()
doc.add_heading("5. Rules and constraints beyond keys", 1)
doc.add_heading("5.1 Exclusive-arc CHECK constraints", 2)
rows = [["Table", "Kind", "Columns", "CHECK (as created in Oracle)"]]
nar = 0
for e in M["entities"]:
    for ar in e["arcs"]:
        nar += 1
        kindtxt = {"exactly_one": "exactly one", "at_most_one": "at most one", "at_least_one": "at least one"}[ar["kind"]]
        chk = next((c for c in e["checks"] if all(col in c for col in ar["columns"]) and ("CASE" in c or "IS NOT NULL" in c or "IS NULL" in c)), "")
        rows.append([e["name"], kindtxt, ", ".join(ar["columns"]), chk])
assert nar == C["arcs_total"], nar
table(rows, [40, 22, 70, 144], size=7)
doc.add_heading("5.2 Cross-row rules (triggers)", 2)
doc.add_paragraph("These rules compare rows of different tables or rows of the same table, which a CHECK cannot do. Each is a trigger in 04_triggers.sql that raises the error -20000 minus the rule number "
                  "(R01 raises ORA-20001, R25 ORA-20025). Rules that read their own table are compound triggers; rules that touch several tables have one trigger per table with the same name plus a suffix. "
                  "R23 cannot be a trigger (a parent row is inserted before its first child) and is checked by the view V_MISSING_CHILDREN and by the application.")
rows = [["ID", "Rule", "Source", "Enforced by", "Object"]]
for r in M["rules"]:
    rows.append([r["id"], r["rule"], r["source"], r["enforcement"], r["object"] or "V_MISSING_CHILDREN"])
table(rows, [10, 140, 28, 45, 55], size=7)
doc.add_heading("5.3 Function-based unique indexes", 2)
rows = [["Index", "Table", "Expression", "Rule"]]
for i in M["indexes"]:
    rows.append([i["name"], i["table"], i["expression"], i["rule"]])
table(rows, [48, 40, 110, 80], size=7)
doc.add_heading("5.4 Query-optimization indexes", 2)
doc.add_paragraph("These 12 ordinary (non-unique) indexes are not needed by any rule. They give the optimizer a cheaper access path for the busiest queries (kiosk plate lookup, open stays, date ranges, tariff and reservation checks); "
                  "03_indexes.sql creates them, and 14_optimizer_stats.sql gathers the statistics the optimizer uses to choose them. The execution plans that use them are in bonus/optimizer/plans.txt (Elmasri chapters 18 and 19). "
                  "In the Why column, S6, S7b and S9 are the selection-method codes of Elmasri section 18.3: S6 is a B+-tree secondary index used for a range, S7b a functional index, S9 a composite index.")
rows = [["Index", "Table", "Columns or expression", "Why"]]
_txt = open(os.path.join(PLMS, "r3", "sql", "03_indexes.sql"), encoding="utf-8").read()
_txt = _txt[_txt.index("Query-optimization indexes"):]
for why, name, tbl, expr in re.findall(r"-- ([^\n]*)\nCREATE INDEX (\w+) ON (\w+) \((.*)\);", _txt):
    rows.append([name, tbl, expr, why])
assert len(rows) == 13, len(rows)
table(rows, [44, 38, 90, 106], size=7)
doc.add_page_break()
doc.add_heading("5.5 Other objects", 2)
doc.add_paragraph("The object lists below are read from the live database. The scripts are in r3/sql (01 to 05, 90) and bonus/sql (06 to 14).")
objs = []
for typ, label in (("FUNCTION", "Functions"), ("PROCEDURE", "Procedures"), ("PACKAGE", "Packages")):
    cur.execute("select object_name from user_objects where object_type=:t order by 1", t=typ)
    names = [r[0] for r in cur.fetchall()]
    if names:
        objs.append([label, ", ".join(names)])
        if typ == "PACKAGE":
            objs[-1][1] += ". PKG_KIOSK serves the pay-on-foot kiosk: quote and pay by plate, register a driver, and enter or quote with a QR pass; PKG_PLMS signs a user in and sets PLMS_CTX."
cur.execute("select count(*) from user_triggers")
n_trg = cur.fetchone()[0]
cur.execute("select count(*) from user_triggers where trigger_name like 'TRG\\_AUDIT\\_%' escape '\\'")
n_aud = cur.fetchone()[0]
n_rule_trg = sum(1 for r in M["rules"] if (r["object"] or "").startswith("TRG_"))
objs.append(["Triggers", f"{n_trg}: {n_aud} audit triggers (TRG_AUDIT_*, one per audited table) and {n_trg - n_aud} others. The others are the {n_rule_trg} rule triggers named in section 5.2, "
                         "their per-table companions, the space-status triggers and a few helper triggers."])
cur.execute("select distinct table_name from user_triggers where trigger_name like 'TRG\\_AUDIT\\_%' escape '\\' order by 1")
aud = [r[0] for r in cur.fetchall()]
objs.append(["Audited tables", f"{len(aud)}: " + ", ".join(aud)])
cur.execute("select synonym_name from all_synonyms where owner='PUBLIC' and table_owner='PARKING' order by 1")
syn = [r[0] for r in cur.fetchall()]
if syn:
    objs.append(["Public synonyms", f"{len(syn)}: " + ", ".join(syn)])
cur.execute("select job_name, repeat_interval from user_scheduler_jobs")
objs += [["Scheduler job", f"{r[0]}: {r[1]} (refreshes PARKING_SPACE.space_status as time passes, R19)"] for r in cur.fetchall()]
cur.execute("select view_name from user_views order by 1")
vn = [r[0] for r in cur.fetchall()]
objs.append(["Views", f"{len(vn)}: " + ", ".join(vn)])
cur.execute("select count(*) from user_tab_privs_made where grantee like 'ROLE\\_%' escape '\\'")
objs.append(["Roles", "ROLE_ADMIN, ROLE_MANAGER, ROLE_CASHIER, ROLE_ENFORCEMENT, ROLE_MAINTENANCE, ROLE_FINANCE, ROLE_ANALYST, ROLE_FLOOR (privileges in the bonus report)"])
objs.append(["Secure context", "PLMS_CTX, set only by PKG_PLMS.LOGIN after the password is checked; read by the secured views and the audit trigger"])
table([["Kind", "Objects"]] + objs, [35, 235], size=7)

doc.add_heading("6. Derived attributes (not stored)", 1)
doc.add_paragraph("These 16 values appear as dashed ovals in the ERD. They are computed by queries or views, never stored, so they cannot disagree with the data they come from.")
how = {"duration_min": "minutes between entry_time and exit_time (or now if still inside)", "session_state": "Open if exit_time IS NULL, else Closed", "reservation_state": "Cancelled if cancelled_at is set; otherwise Booked, Used (has a session) or No-show",
       "is_expired": "end_date < today", "total_amount": "base_amount - discount_value + tax_amount", "uses_count": "COUNT of payments with this coupon", "quota_used": "COUNT of the account's active permits in the lot",
       "waitlist_position": "rank by requested_at among WAITING rows of the plan", "is_lost": "a LOST_TICKET_REPORT exists for the ticket", "invoice_total": "SUM(line_amount) of the invoice's lines",
       "capacity": "COUNT of spaces in the lot, level or zone", "last_service_date": "latest MAINTENANCE_LOG visit of the device", "payment_status": "Paid if a payment points to the violation, else Unpaid",
       "expected_balance": "opening_balance + cash payments - cash refunds of the drawer session (BR-18)", "previous_status": "LAG(new_status) over the occupancy log"}
rows = [["Entity", "Derived attribute", "How it is computed"]]
for ent, attrs in ER["derived"].items():
    for at in attrs:
        rows.append([ent, at, how.get(at, "computed by a query or view")])
table(rows, [55, 55, 160], size=7)
doc.save(OUT)
print("wrote", OUT, "derived rows", len(rows) - 1)
try:
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", os.path.dirname(OUT), OUT], check=True, capture_output=True, timeout=240)
    print("pdf written")
except Exception as ex:
    print("pdf conversion failed:", ex)
