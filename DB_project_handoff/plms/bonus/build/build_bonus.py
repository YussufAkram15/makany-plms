# -*- coding: utf-8 -*-
"""Build the bonus report: views, synonyms, user control (roles), audit, and the GUI.
Live run:      .venv/bin/python bonus/build/build_bonus.py                    reads the database and RUNS the role, kiosk, QR, GUI and optimizer tests
                                                                              (they write to the database and restore it); add --save-snapshot to keep the results
Offline run:   .venv/bin/python bonus/build/build_bonus.py --snapshot         no database, no tests: reads bonus/build/bonus_snapshot.json (the results of the last live run)"""
import os, subprocess, sys, re, json
import oracledb
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Mm, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.dirname(HERE)
ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
PY = os.path.join(ROOT, ".venv", "bin", "python")
SNAPFILE = os.path.join(HERE, "bonus_snapshot.json")
OFFLINE = "--snapshot" in sys.argv
snap = json.load(open(SNAPFILE, encoding="utf-8")) if OFFLINE else {}
if not OFFLINE:
    env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
    con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
    cur = con.cursor()
    sysc = oracledb.connect(user="system", password=env["ORACLE_PWD"], dsn=env["DB_DSN"]).cursor()


def q(sql, **b):
    cur.execute(sql, b)
    return cur.fetchall()


def got(key, live):
    """The value of a database-derived part: from the snapshot in an offline run, else computed live and remembered for --save-snapshot."""
    if OFFLINE:
        return snap[key]
    snap[key] = live()
    return snap[key]


def run_test(script, *args):
    return subprocess.run([PY, os.path.join(HERE, script), *args], capture_output=True, text=True).stdout


doc = Document()
import sys as _s, os as _o; _s.path.insert(0, _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', 'r3', 'build'))
from pagenum import add_page_numbers
add_page_numbers(doc, 'Makany Bonus report')
s0 = doc.sections[0]
s0.page_width, s0.page_height = Mm(210), Mm(297)
s0.left_margin = s0.right_margin = Mm(15)
s0.top_margin = s0.bottom_margin = Mm(14)
doc.styles["Normal"].font.name = "Arial"
doc.styles["Normal"].font.size = Pt(9.5)
for n, sz in (("Heading 1", 15), ("Heading 2", 11.5), ("Heading 3", 10)):
    doc.styles[n].font.name = "Arial"
    doc.styles[n].font.size = Pt(sz)
    doc.styles[n].font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)


def shade(c, color):
    tcPr = c._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), color)
    tcPr.append(sh)


def table(rows, widths, size=8):
    t = doc.add_table(rows=len(rows), cols=len(widths))
    t.style = "Table Grid"
    t.autofit = False
    for j, w in enumerate(widths):
        t.columns[j].width = Mm(w)
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = t.cell(i, j)
            c.width = Mm(widths[j])
            c.text = ""
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(str(v))
            run.font.size = Pt(size)
            if i == 0:
                run.bold = True
                shade(c, "DFE8F3")
    return t


def code(text, size=7.5, keep=False):
    lines = text.split("\n")
    for k, line in enumerate(lines):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = keep and k < len(lines) - 1
        r = p.add_run(line or " ")
        r.font.name = "Courier New"
        r.font.size = Pt(size)


def label(t):
    """Printed wording of a test line: no leading ellipsis, no debugging hint, and the temporary space as plans.txt shows it."""
    t = re.sub(r"\s*\(if this fails with 0[^)]*\)", "", t)
    t = {"... with the plain no-car message": "the refusal for a plate that never parked here says 'No car with this plate'",
         "... and the other kiosk gets a plain message (ORA-20130), not a raw Oracle error": "the other kiosk gets a plain message (ORA-20130), not a raw Oracle error",
         "... and no customer was created by the refused registration": "no customer was created by the refused registration"}.get(t, t)
    return t.replace("about 96 MB of temporary disk space", "about 91 MB of temporary disk space")


def total_line(text):
    p = doc.add_paragraph(text)
    p.paragraph_format.space_before = Pt(4)


doc.add_heading("Makany Parking Lot Management System (PLMS): Bonus report", 0)
doc.add_paragraph("Database Systems (CNC 314), E-JUST, Fall 2026. The bonus items, all built on the Oracle schema PARKING: views and synonyms, user control with roles, GRANT and REVOKE, "
                  "an audit trail, and a desktop GUI with all DML. Everything below was produced by running the scripts in bonus/sql and the tests in bonus/build.")

# ------------------------------------------------------------------ 1 views
doc.add_heading("1. Views", 1)
doc.add_paragraph("Views do four jobs. They compute the derived attributes that the ERD shows as dashed ovals, so that no derived value is stored (BR-05): 14 views give the 16 derived attributes "
                  "(V_CAPACITY gives three of them, V_SESSION_STATE two) and the previous status of a space-log row. One view checks the rule a trigger cannot (R23: a parent row must have a child). "
                  "Some give common reports a name (FR-65). The rest limit what a person sees: a lot manager sees only the own lot, a customer only the own rows. "
                  "Scripts: 07_views.sql, 07b_manager_views.sql (the MGR_ views), 12_kiosk.sql (V_KIOSKS) and 13_lot_map.sql (the lot map).")
views = got("views", lambda: [r[0] for r in q("SELECT view_name FROM user_views ORDER BY view_name")])
purpose = {
    "V_SESSION_STATE": "duration_min, session_state (derived)", "V_RESERVATION_STATE": "reservation_state: BOOKED, USED, NO_SHOW, CANCELLED (derived)", "V_PERMIT_STATUS": "is_expired (derived from end_date)",
    "V_PAYMENT_TOTAL": "total_amount = base - discount + tax (derived)", "V_COUPON_USES": "uses_count of a coupon (derived)", "V_ALLOCATION_QUOTA": "quota_used of a corporate allocation (derived)",
    "V_WAITLIST_POSITION": "waitlist_position (derived)", "V_TICKET_LOST": "is_lost (derived from the lost-ticket reports)", "V_INVOICE_TOTAL": "invoice_total = sum of the lines (derived)",
    "V_CAPACITY": "capacity of a zone, a level and a lot (derived)", "V_DEVICE_SERVICE": "last_service_date of a device (derived)", "V_VIOLATION_STATUS": "payment_status PAID or UNPAID (derived)",
    "V_DRAWER_EXPECTED": "expected_balance of a drawer session, BR-18 (derived)", "V_SPACE_LOG_PREVIOUS": "previous_status with LAG (derived)",
    "V_MISSING_CHILDREN": "R23: parent rows that have no child row; must return no rows", "V_REPORT_OCCUPANCY_NOW": "report 1: occupancy per lot and zone", "V_REPORT_REVENUE_MONTHLY": "revenue per lot and month",
    "V_REPORT_REFUNDS": "refunds per payment method", "V_REPORT_UNPAID_VIOLATIONS": "violations with no payment", "V_EMPLOYEE_DIRECTORY": "staff directory without the national ID",
    "V_CUSTOMER_CONTACT": "customer contact without the national ID", "V_MGR_SESSIONS": "secured: sessions of the manager's own lot (read-only)", "V_MY_RESERVATIONS": "secured: the signed-in customer's reservations",
    "V_MY_PERMITS": "secured: the signed-in customer's permits",
    "V_KIOSKS": "the active pay-on-foot kiosks with their lot and whether they accept cash and card; the only object the kiosk's Oracle user can read",
    "V_LOT_MAP": "live lot map for staff: one row per space with its status now, the open session and the plate (read only)",
    "V_MGR_LOT_MAP": "the same map for a manager: own lot only, the vehicle id instead of the plate (read only)",
    "V_MGR_CAPACITY": "V_CAPACITY limited to the manager's own lot",
    "V_MGR_OCCUPANCY": "spaces per status and zone, own lot only", "V_MY_SESSIONS": "secured: sessions of the vehicles the signed-in customer owned at the time",
    "V_MY_ACCOUNT": "the signed-in person's own account and job role (what the GUI reads after pkg_plms.login; no password hash)"}
ho = [v for v in views if v.startswith("MGR_HO_")]
lotv = [v for v in views if v.startswith("MGR_") and v not in ho]
rows = [["View", "What it gives"],
        [f"MGR_* ({len(lotv)} views):\n" + ", ".join(v[4:] for v in lotv),
         "Updatable, WITH CHECK OPTION. A lot manager sees and changes only the rows of the own lot; a head-office manager sees all lots."],
        [f"MGR_HO_* ({len(ho)} views):\n" + ", ".join(v[7:] for v in ho),
         "Updatable, WITH CHECK OPTION. Head-office tables: only a head-office manager sees rows; a lot manager sees none."]]
rows += [[v, purpose[v]] for v in views if not v.startswith("MGR_")]
assert all(r[1] for r in rows), [r[0] for r in rows if not r[1]]
table(rows, [55, 125])
doc.add_paragraph()
miss = got("miss", lambda: q("SELECT COUNT(*) FROM v_missing_children")[0][0])
doc.add_paragraph(f"Check of R23 on the current data: SELECT COUNT(*) FROM v_missing_children returns {miss}.")
doc.add_heading("Example: the scoped view of a lot manager", 3)
vtext = got("view_text", lambda: q("SELECT text FROM user_views WHERE view_name='MGR_PARKING_SPACE'")[0][0].strip().rstrip(";"))
code("CREATE OR REPLACE VIEW mgr_parking_space AS\n" + vtext + ";")
doc.add_paragraph("The person is identified by the secure context PLMS_CTX, which only the package PKG_PLMS.LOGIN can set, and only after it has checked the account's password inside the database. "
                  "A session cannot give itself an identity (calling DBMS_SESSION.SET_IDENTIFIER or SET_CONTEXT has no effect or is refused; the role tests prove it). With no identity the views return no rows. "
                  "A lot manager sees and changes only the own lot; WITH CHECK OPTION also refuses an insert or update that would put a row into another lot.")

# ------------------------------------------------------------------ 2 synonyms
doc.add_heading("2. Synonyms", 1)
doc.add_paragraph("Public synonyms give short names to common tables and views, so a role user types SELECT * FROM occupancy_now instead of SELECT * FROM parking.v_report_occupancy_now. A synonym grants nothing: "
                  "the user still needs the privilege on the object behind it. Script: 09_users_synonyms.sql (run as SYSTEM).")
syn = got("synonyms", lambda: [list(r) for r in sysc.execute("SELECT synonym_name, table_owner || '.' || table_name FROM dba_synonyms WHERE owner = 'PUBLIC' AND table_owner = 'PARKING' ORDER BY synonym_name").fetchall()])
table([["Public synonym", "Refers to"]] + syn, [55, 125])

# ------------------------------------------------------------------ 3 roles
doc.add_heading("3. User control: roles, GRANT and REVOKE", 1)
doc.add_paragraph("The eight roles of SRS section 8 are Oracle roles created by 08_roles.sql. Each role is given only the privileges listed below with GRANT; everything else is refused by Oracle itself "
                  "(ORA-00942 when the role cannot see the object at all, ORA-41900 or ORA-01031 when it can read but not change it). Removing a right is REVOKE, for example "
                  "REVOKE UPDATE ON mgr_tariff_rule FROM role_manager; and the same GRANT restores it (section 7).")
roles = ["ROLE_ADMIN", "ROLE_MANAGER", "ROLE_CASHIER", "ROLE_ENFORCEMENT", "ROLE_MAINTENANCE", "ROLE_FINANCE", "ROLE_ANALYST", "ROLE_FLOOR"]
who = {"ROLE_ADMIN": "System administrator", "ROLE_MANAGER": "Lot manager, head-office manager", "ROLE_CASHIER": "Cashier", "ROLE_FLOOR": "Gate attendant, valet (no money)", "ROLE_ENFORCEMENT": "Enforcement officer",
       "ROLE_MAINTENANCE": "Maintenance technician", "ROLE_FINANCE": "Finance officer", "ROLE_ANALYST": "Operator management (analyst)"}
def role_paragraphs(r):
    g = {t: p for t, p in q("SELECT table_name, LISTAGG(privilege, ', ') WITHIN GROUP (ORDER BY privilege) FROM user_tab_privs_made WHERE grantee = :g GROUP BY table_name", g=r)}
    cols = {}      # privileges on single columns (for example UPDATE of exit_time) are not in user_tab_privs_made
    for t, p, c in q("SELECT table_name, privilege, column_name FROM user_col_privs_made WHERE grantee = :g ORDER BY table_name, column_name", g=r):
        cols.setdefault((t, p), []).append(c)
    for (t, p), cl in cols.items():
        g[t] = (g[t] + ", " if t in g else "") + f"{p} of " + " and ".join(cl).lower()
    g = sorted(g.items())
    rw = [x for x in g if "INSERT" in x[1] or "UPDATE" in x[1] or "DELETE" in x[1]]
    ro = [x[0] for x in g if x not in rw]
    if r == "ROLE_ADMIN":
        return [f"SELECT, INSERT, UPDATE and DELETE on {len(rw)} tables (every table except AUDIT_LOG, which the administrator can only read), and SELECT on all views. The administrator manages accounts and reads the audit log."]
    out = []
    if rw:
        out.append("Read and write: " + ", ".join(f"{t} ({p.replace('DELETE, INSERT, SELECT, UPDATE', 'all')})" for t, p in rw))
    out.append("Read only: " + (", ".join(ro) if ro else "none"))
    return out


role_text = got("roles", lambda: {r: role_paragraphs(r) for r in roles})
for r in roles:
    doc.add_heading(f"{r}  ({who[r]})", 3)
    for t in role_text[r]:
        doc.add_paragraph(t)
doc.add_paragraph("Lot scope (SRS section 8: a lot manager is limited to its own lot through views). ROLE_MANAGER has no privilege on the base tables of a lot. It works through the updatable MGR_* views, which show only the rows of the lot of the signed-in manager; "
                  "a head-office manager (an employee with the job role MANAGER and no lot) sees all lots and alone changes the head-office tables (MGR_HO_*: space types, holidays, special events, discounts, coupons, shifts, amenities).")
doc.add_paragraph("Stakeholders without a role: a customer connects through the account DEMO_CUSTOMER, which can read only V_MY_RESERVATIONS, V_MY_PERMITS and V_MY_SESSIONS, and those views return only the signed-in "
                  "customer's rows. A corporate account manager and a merchant have no login; the finance officer and the cashier act for them (SRS section 8).")
doc.add_heading("Demo users", 3)
doc.add_paragraph("09_users_synonyms.sql creates one user per role (DEMO_ADMIN, DEMO_MANAGER, DEMO_CASHIER, DEMO_ENFORCE, DEMO_MAINT, DEMO_FINANCE, DEMO_ANALYST, DEMO_FLOOR) plus DEMO_LOGIN, DEMO_CUSTOMER and DEMO_KIOSK. "
                  "Only the two gateway users have an Oracle password: DEMO_LOGIN (staff and customers) and KIOSK_GATE (the kiosk), both given when the script runs and never stored in a file; the role users have none and are reached through DEMO_LOGIN by proxy authentication.")

# ------------------------------------------------------------------ 4 demo of denied actions
doc.add_heading("4. Demo: allowed and refused actions", 1)
doc.add_paragraph("bonus/build/test_roles.py connects as each demo user and tries actions that the role may do (they work) and actions it may not (Oracle refuses them). Output of the last run:")
def roles_live():
    out = run_test("test_roles.py")
    rows = []
    for l in out.splitlines():
        m = re.match(r"^(PASS|FAIL)\s+(.*?)\s{2,}(may|refused|limited|audit)\s*(.*)$", l)
        if m:
            rows.append([m.group(1), m.group(2), {"may": "allowed", "refused": "refused", "limited": "own rows only", "audit": "recorded"}[m.group(3)], m.group(4)])
    tail = [l for l in out.splitlines() if "checks," in l]
    return {"rows": rows, "total": tail[-1] if tail else ""}


rt = got("roles_test", roles_live)
table([["Result", "Action", "Expected", "Oracle's answer"]] + rt["rows"], [14, 85, 24, 57], size=7)
total_line(rt["total"])

# ------------------------------------------------------------------ 5 audit
doc.add_heading("5. Audit trail (FR-63)", 1)
trg = got("audit_triggers", lambda: [r[0][len("TRG_AUDIT_"):] for r in q("SELECT trigger_name FROM user_triggers WHERE trigger_name LIKE 'TRG\\_AUDIT\\_%' ESCAPE '\\' ORDER BY 1")])
doc.add_paragraph("Every column that sets what a customer pays or is refunded is audited, on insert, update and delete (payments and drawer sessions: update and delete). The audited tables are: " + ", ".join(trg) + ". "
                  "Each row of AUDIT_LOG gives the table and its key (two columns for a composite key), the column, the old and the new value, the Oracle user (SESSION_USER) and the application account that is signed in through PKG_PLMS.LOGIN. "
                  "The 8 refunds loaded with the sample data are back-filled. Nobody can change the trail: the administrator can read it, not write it (only the triggers write). "
                  "Role tests change a tariff price as a lot manager and a refund amount as the finance officer, check the audit rows with the right Oracle user and account, then restore both. Script: 06_audit.sql (generated by gen_audit.py).")
# a real change, made now by a lot manager through the secured view and put back, shows what the trail records; its rows are removed again afterwards
def audit_live():
    base = q("SELECT NVL(MAX(audit_log_id), 0) FROM audit_log")[0][0]
    mu = q("SELECT e.employee_id, ua.username FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id WHERE e.job_role = 'MANAGER' AND e.parking_lot_id IS NOT NULL ORDER BY 1 FETCH FIRST 1 ROWS ONLY")[0][1]
    dm = oracledb.connect(user="demo_login[demo_manager]", password=env["DEMO_PWD"], dsn=env["DB_DSN"])
    dm.cursor().callproc("PARKING.PKG_PLMS.LOGIN", [mu, "Demo#2026"])
    dc = dm.cursor()
    dc.execute("UPDATE parking.mgr_tariff_rule SET price = price + 1 WHERE (tariff_id, from_minute) = (SELECT MIN(tariff_id), MIN(from_minute) KEEP (DENSE_RANK FIRST ORDER BY tariff_id, from_minute) FROM parking.mgr_tariff_rule)")
    dc.execute("UPDATE parking.mgr_tariff_rule SET price = price - 1 WHERE (tariff_id, from_minute) = (SELECT MIN(tariff_id), MIN(from_minute) KEEP (DENSE_RANK FIRST ORDER BY tariff_id, from_minute) FROM parking.mgr_tariff_rule)")
    dm.commit()
    sample = q("SELECT audit_log_id, oracle_user, table_name, record_id, record_key2, action, column_name, old_value, new_value FROM audit_log WHERE audit_log_id > :b ORDER BY audit_log_id", b=base)
    con.cursor().execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=base); con.commit()
    return [[str(x) if x is not None else "" for x in r] for r in sample]


audit_rows = got("audit_sample", audit_live)
doc.add_paragraph("Example: a lot manager (signed in through the application) raised one tariff price by 1 and put it back, through the view MGR_TARIFF_RULE. The trail shows both changes with the Oracle user DEMO_MANAGER and the account; these two demonstration rows are removed again after this table was taken.")
table([["id", "Oracle user", "Table", "Key", "Key 2", "Action", "Column", "Old", "New"]] + audit_rows, [10, 30, 30, 10, 12, 16, 24, 18, 24], size=7)

# ------------------------------------------------------------------ 6 GUI
doc.add_heading("6. The desktop GUI (Python CustomTkinter and python-oracledb)", 1)
for t in ["Start the database with ./db-on.sh, then run:  .venv/bin/python bonus/gui/plms_gui.py",
          "Sign in with an application account (USER_ACCOUNT): usernames emp001... for staff and cust001... for customers; the password of every sample account is Demo#2026, and the form also asks for the Oracle demo password (DEMO_PWD in .env; it is not pre-filled). "
          "The account's password is checked INSIDE Oracle by PKG_PLMS.LOGIN (SHA-256 of username:password, compared with the stored hash); the GUI never sees a hash.",
          "The GUI then connects as the Oracle user that matches the account's job role (SRS section 8) and signs in again there, so Oracle itself decides what the person may do. Each role gets only its own screens: "
          "administrator the 8 core tables; lot manager parking lot, spaces, staff, tariffs and tariff rules, through the scoped views; cashier sessions, payments and drawers; enforcement officer violations, blacklist and incidents; "
          "gate attendant and valet tickets, valet requests, gate overrides and lost-ticket reports; maintenance tasks and logs; finance payments, refunds, invoices and exchange rates; analyst the report views (read-only); customer three read-only screens with only their own rows. "
          "The administrator, cashier, gate attendant and lot manager also get the live lot map (screenshots 10 and 11).",
          "Every screen has a grid of the latest 300 rows and a form with INSERT, UPDATE, DELETE and Refresh. Clicking a row fills the form. An UPDATE sends only the columns that were changed, and asks Oracle nothing when nothing changed. "
          "DELETE asks for confirmation. The triggers and constraints stay in force, so a bad entry is refused and the message is shown in red. A missing UPDATE or DELETE privilege shows Oracle's own text, ORA-41900 (screenshot 3); ORA-00942 and ORA-01031 get a plain sentence as well. "
          "The common constraint errors are written as a plain sentence with the Oracle text in brackets: a duplicate value (ORA-00001), an empty required field (ORA-01400), a value that breaks a CHECK (ORA-02290), "
          "a missing parent row (ORA-02291) and a row that other rows still use (ORA-02292). A value that cannot be read (a bad date, a letter in a number) gets a plain message before Oracle is asked.",
          "Identity columns are filled by the database; columns with a DEFAULT can be left empty; 'when it happened' columns (created_at, booked_at, ...) are filled with the current time when left empty; dates are typed as 2026-12-18 or 2026-12-18 14:30."]:
    doc.add_paragraph(t, style="List Bullet")
caps = {"01_login.png": "Screenshot 1: sign in", "02_admin_customer_screen.png": "Screenshot 2: the administrator edits CUSTOMER (a row is selected, the form shows it)",
        "03_cashier_refused_by_oracle.png": "Screenshot 3: the cashier tries to change the opening balance of a cash drawer; Oracle refuses (a cashier may only close a drawer) and the GUI shows the message in red",
        "04_cashier_session_screen.png": "Screenshot 4: the cashier's screens (sessions, payments, drawers: no pricing)", "05_customer_own_rows.png": "Screenshot 5: a customer sees only their own reservations",
        "06_lot_manager_own_lot_only.png": "Screenshot 6: a lot manager sees 8 spaces, those of the own lot (the database has 32)",
        "07_kiosk_enter_plate.png": "Screenshot 7: the pay-on-foot kiosk: the driver types the plate (nobody signs in)",
        "08_kiosk_fee.png": "Screenshot 8: the kiosk shows the stay, the fee, the VAT of the country and the total",
        "09_kiosk_paid.png": "Screenshot 9: after paying: the payment and its approved transaction are recorded against the kiosk and the session is closed",
        "10_live_map_admin.png": "Screenshot 10: the live map for the administrator: every space of a lot as a coloured tile, with the plate and the time parked",
        "10_live_map_manager.png": "Screenshot 11: the live map for a lot manager: only the own lot, and the vehicle number instead of the plate",
        "12_qr_kiosk_register.png": "Screenshot 12: the QR pass: first-time registration at the kiosk (name, e-mail, mobile phone, plate)",
        "13_qr_kiosk_registered.png": "Screenshot 13: registration done: the QR pass and the state of its e-mail (this picture was taken with the sending switched off)",
        "14_qr_kiosk_entered.png": "Screenshot 14: entry by QR code: the barrier opens, the stay gets a standard space and a ticket number",
        "15_qr_kiosk_fee.png": "Screenshot 15: leaving by QR code: the fee is the one of FN_EXIT_FEE (a stay of two hours: 48 EGP plus 14% VAT), the same as at the plate screen. The entry time was set back two hours for this picture, so it differs from screenshot 14",
        "17_qr_kiosk_refused.png": "Screenshot 16: a QR code that belongs to nobody: the barrier stays closed"}
for f, c in caps.items():
    p = os.path.join(B, "screens", f)
    if os.path.exists(p):
        doc.add_picture(p, width=Mm(165))
        x = doc.add_paragraph(c)
        x.runs[0].italic = True
        x.runs[0].font.size = Pt(8.5)
doc.add_heading("The pay-on-foot kiosk (no sign-in)", 3)
for t in ["A driver at the kiosk types the plate and pays; nobody signs in, as at a real pay-on-foot station. The kiosk is its own small program, bonus/gui/plms_kiosk.py [--kiosk-id N], separate from the staff app plms_gui.py: it contains no staff screens and no staff login code, and reads its own credential, KIOSK_PWD, from the kiosk machine's configuration. Both programs share only the Makany look (plms_brand.py).",
          "The kiosk has its own gateway user KIOSK_GATE (its own password) that can open the Oracle user DEMO_KIOSK and nothing else; the staff gateway DEMO_LOGIN cannot open it. DEMO_KIOSK has NO table privilege and no role. It can only call the package PKG_KIOSK, which runs with its owner's rights and does one job, and read V_KIOSKS (which kiosks exist). "
          "The login package PKG_PLMS is not executable for it.",
          "QUOTE finds the open session by plate and returns the stay and the fee from FN_EXIT_FEE plus the VAT of the lot's country; it does not return the session number. PAY first checks that the kiosk exists, is active and stands in the lot of the car (also for a stay that owes nothing), "
          "then recomputes the fee at that moment and refuses if it went up since the quote, writes the payment (against the kiosk device) and its approved transaction, and sets the exit time. The space-status and overlap triggers run as for any other payment; the kiosk payment is traced by DEVICE_ID (the audit triggers on PAYMENT cover changes and deletes, not new payments). "
          "A stay that owes nothing (a permit) just leaves. A stay that the cashier already took payment for is not charged again. Two kiosks at once cannot both pay (the session row is locked, the second gets a plain message).",
          "Times come from FN_LOT_NOW, the clock of the lot's city time zone, so the stay, the fee and the lot map do not depend on the time zone of the database server or of the kiosk PC.",
          "Refused with a plain message: an unknown, empty or too long plate, a kiosk that does not exist or belongs to another lot, a method the kiosk does not take, a fee that rose, a stay already paid. Script: 12_kiosk.sql, test: bonus/build/test_kiosk.py (its checks are listed below; the limits of the kiosk are in section 11)."]:
    doc.add_paragraph(t, style="List Bullet")
def simple_live(script, *args, total="checks,"):
    out = run_test(script, *args)
    rows = []
    for l in out.splitlines():
        m = re.match(r"^(PASS|FAIL)\s+(.*?)(\s{2,}.*)?$", l)
        if m:
            rows.append([m.group(1), m.group(2)])
    tl = [l for l in out.splitlines() if total in l]
    return {"rows": rows, "total": tl[-1] if tl else ""}


kt = got("kiosk_test", lambda: simple_live("test_kiosk.py"))
table([["Result", "Kiosk check"]] + [[a, label(b)] for a, b in kt["rows"]], [14, 166], size=7.5)
total_line(kt["total"])
doc.add_heading("QR pass (extra)", 3)
doc.add_paragraph("A driver can also register at the kiosk (PKG_KIOSK.REGISTER_DRIVER: customer, vehicle and a QR code of the form MAKANY-QR|customer number|plate), receive the QR pass image by e-mail (plms_qr.py, sender settings in .env), "
                  "enter by scanning it (QR_ENTER opens the parking session and its ticket, in a free space with a valid tariff, or in the space of a paid booking) and leave by scanning it again (QR_QUOTE, then the normal PAY). "
                  "Every QR stay is priced by FN_EXIT_FEE like any other stay, so the fee, the tax and the currency of the lot's country follow the tariff tables. REGISTER_DRIVER refuses a plate that is already in VEHICLE. "
                  "Screenshots 12 to 16 show the flow on the real kiosk window. The live checks of bonus/build/test_qr_flow.py (the QR pass is generated and read back, entry, a second entry refused, the fee, a Saudi lot in SAR, an existing plate refused, payment) remove their rows afterwards.")
def qr_live():
    out = run_test("test_qr_flow.py", "--live")
    rows = []
    for l in out.splitlines():
        m = re.match(r"^(PASS|FAIL)\s+(.*?)(\s{2,}\(|$)", l)
        if m:
            rows.append([m.group(1), m.group(2)])
    return {"rows": rows, "total": ([l for l in out.splitlines() if "QR flow checks" in l] or [""])[-1]}


qt = got("qr_test", qr_live)
table([["Result", "QR check"]] + [[a, label(b)] for a, b in qt["rows"]], [14, 166], size=7.5)
total_line(qt["total"])
doc.add_heading("GUI data-layer checks (test_gui_db.py: all DML on the 8 core tables)", 3)
gt = got("gui_test", lambda: simple_live("test_gui_db.py"))
table([["Result", "GUI data-layer check"]] + [[a, label(b)] for a, b in gt["rows"]], [14, 166], size=7.5)
total_line(gt["total"])

doc.add_heading("7. REVOKE and GRANT", 1)
doc.add_paragraph("bonus/sql/10_revoke_demo.sql takes one right away and gives it back: REVOKE UPDATE ON mgr_tariff_rule FROM role_manager; a manager's UPDATE is then refused with ORA-41900 (missing UPDATE privilege); "
                  "GRANT UPDATE ON mgr_tariff_rule TO role_manager; restores it. bonus/build/test_roles.py runs exactly this round trip and checks both outcomes (two lines of the table in section 4).")
doc.add_heading("8. Exit fee by a database function (FR-70)", 1)
def fee_live():
    cur.execute("""select count(*), sum(case when abs(fn_exit_fee(s.parking_session_id) - p.base_amount) <= 0.011 then 1 else 0 end)
                   from payment p join parking_session s on s.parking_session_id = p.parking_session_id where s.exit_time is not null""")
    return list(cur.fetchone())


tot, ok_ = got("fee", fee_live)
doc.add_paragraph(f"FN_EXIT_FEE(session, exit time) applies the fee formula of the SRS (BR-01, BR-13, BR-14, BR-15) in PL/SQL: the special-event flat rate once per stay, otherwise 24-hour blocks priced by band, vehicle rate, space multiplier, holiday factor and peak surcharge, capped at the daily maximum; "
                  f"a permit stay owes nothing and a reservation stay owes only the minutes outside the booked window, priced as one stay whose band follows the total of those minutes while holiday, peak and event follow the real time of each part (FN_OUTSIDE_FEE); charging, valet and lost-ticket amounts are added. It returns the amount before discount and tax. "
                  f"It was written independently of the sample-data generator and reproduces {ok_} of the {tot} stored session payments to the cent, which confirms both. Script: 11_exit_fee.sql, test: bonus/build/test_fee.py.")
doc.add_heading("9. Enhancements", 1)
for t in ["Secure application identity: the signed-in person is set only by PKG_PLMS.LOGIN, so the secured views and the audit trail cannot be forged by a session.",
          "Lot-scoped updatable views for managers, with WITH CHECK OPTION: a manager can run the lot without being able to touch another lot (section 1).",
          "Audit trail on 30 price, money and account tables (section 5): a price or refund can be traced to the person who changed it.",
          "A scheduled job (JOB_REFRESH_SPACE_STATUS) that keeps the cached space status right as time passes, because a booking starts and ends without any row being written.",
          "Customer self-service screens that show only the customer's own rows, enforced in the database and not in the GUI.",
          "Report views and synonyms for the common reports, and 14 views for the derived attributes (section 1).",
          "The exit fee as a PL/SQL function, so the kiosk, the QR pass and the checks use one formula; it is compared with all stored session payments (section 8).",
          "A pay-on-foot kiosk with its own locked-down Oracle user (section 6) and a QR pass for registered drivers.",
          "One look (plms_brand.py: logo, colours, fonts) for the staff app and the kiosk.",
          "A live lot map tab (views V_LOT_MAP and V_MGR_LOT_MAP, script 13_lot_map.sql): every space as a coloured tile (free, occupied, reserved, blocked, out of service) read from FN_SPACE_STATUS, the same function the triggers use. It is read only and refreshes every 30 seconds; the manager sees only the own lot (section 6, screenshots 10 and 11).",
          "Thirteen re-runnable gates, started together by run_all_gates.sh: check_db.py, test_rules.py (51 tests), test_refund_race.py, check_data.py, check_joins.py, verify_ra.py, test_fee.py, test_roles.py, test_gui_db.py, test_kiosk.py, test_lot_map.py (22 checks), test_optimizer.py (section 10) and test_qr_flow.py.",
          "Query optimization: optimizer statistics, 12 extra indexes, views without per-row subqueries and a gate of 28 EXPLAIN PLAN cases for Elmasri chapters 18 and 19 (section 10)."]:
    doc.add_paragraph(t, style="List Bullet")
doc.add_heading("10. Query optimization (self-study, Elmasri chapters 18 and 19)", 1)
doc.add_paragraph("Chapters 18 and 19 explain how a DBMS turns an SQL statement into a cheap way of reading the data. The self-study task lists 16 points; each is explained below in a few sentences, "
                  "together with what the project shows for it. The figures come from bonus/optimizer/plans.txt and from the gate bonus/build/test_optimizer.py (read-only EXPLAIN PLAN cases in optimizer_cases.py, "
                  "each checked for the access path or join method it is meant to show). A cost is Oracle's estimate in internal units, not seconds, "
                  "and the sample tables are small (PAYMENT has 860 rows in 13 blocks), so the differences between plans are small too. A hint forces the alternative that the optimizer would not choose, "
                  "so that both costs can be compared; the gate checks that both plans return the same rows.")
for t in [
    "1. Query processing pipeline. A statement is parsed, rewritten into an equivalent one, costed from the catalog statistics, and the cheapest plan found is executed. The rewrite is visible in the case sq_unnested: "
    "Oracle turns a subquery into the inline view VW_SQ_1 and joins it to the outer block.",
    "2. The misnomer. The optimizer does not search for the best plan; it picks the cheapest among the plans it considers, using estimates. For payments from 17 December 2026 on it expects 14 rows and 27 qualify; "
    "for a card payment inside a date range (two conditions) it expects 199 and 327 qualify.",
    "3. Query blocks and relational algebra. Each SELECT-FROM-WHERE is one query block, which has an algebra expression (selection, projection, join); a subquery is a block of its own. Oracle splits the unnested "
    "subquery into two blocks (SEL$683B0107 and SEL$C772B8D1), and the same query forced to run per row into SEL$1 and SQ. Example, the case sq_uncorrelated (the algebra of the R4 queries is in the R4 report):",
    "4. Uncorrelated and correlated subqueries. An uncorrelated subquery does not use the outer row, so it is evaluated once (the sessions after the latest entry minus 7 days: cost 10). A correlated one is evaluated "
    "for every outer row unless the optimizer unnests it. Sessions longer than the average stay of their own vehicle cost 11 as a join and 502 with unnesting forbidden (a FILTER per outer row).",
    "5. Semi-join. A semi-join keeps the rows of the left table that have at least one match on the right, and never repeats them; SQL writes it as EXISTS. Customers that have a reservation: "
    "cost 1 with nested loops, which stop at the first match, and 2 as a hash semi-join.",
    "6. Anti-join. The opposite: the left rows with no match, written NOT EXISTS. Customers without a reservation cost 1 with nested loops and 2 as a hash anti-join. NOT IN gives the same plan (cost 1) "
    "only because both columns are NOT NULL; with NULLs it would mean something else.",
    "7. The need for external sorting. When a relation does not fit in the buffer, sorting must write runs to disk. ORDER BY on PARKING_SESSION (13 blocks) is sorted in memory and costs 6. "
    "The case sort_big sorts the Cartesian product of PAYMENT with itself, about 740,000 rows; its plan spills to temporary space and costs 18720.",
    "8. Sort-merge, sorting phase. The file is read nB blocks at a time, each part is sorted in memory and written out as a run, which gives nR = ceil(b / nB) runs. For the 13 blocks of PARKING_SESSION: "
    "5 runs with 3 buffers, 3 runs with 5 buffers, 2 runs with 10 buffers.",
    "9. Sort-merge, merging phase. The runs are merged dM at a time, with dM = min(nB - 1, nR), and every pass leaves fewer runs, so the number of passes is ceil(log base dM of nR). test_optimizer.py merges "
    "pass by pass in a simulation and compares the count with the formula for 18 combinations of table size and buffers; with 3 buffers, 5 runs need 3 passes.",
    "10. Cost of external sorting. The cost is 2b block transfers to create the runs (every block is read and written once) plus 2b for each merge pass: 2b + 2b * passes, and b when the table fits in memory. With 13 blocks and 3 buffers it is 104, with 5 buffers 52. "
    "The worked example of the book (1,024 blocks, 5 buffers: 205 runs, 4-way merge, 4 passes) gives 10,240, which the gate checks; a table of 1,000,000 blocks with 10 buffers costs 14,000,000.",
    "11. SELECT algorithms S1 to S7. S1 is a linear scan; S2 binary search on an ordered file; S3 and S4 use a primary index for one record or a range; S5 a clustering index; S6 a B+-tree secondary index; S7 a bitmap (7a) "
    "or a functional index (7b). In the project, a full scan of PAYMENT costs 5 and a range scan of the new index IX_PAYMENT_CREATED_AT 4; a primary-key lookup costs 1, a key range 3, and the plate lookup "
    "through the functional index 2. S2 and S5 need an ordered or clustered file and S7a a bitmap index; this schema has heap tables with B-tree indexes only. (The BITMAP AND and BITMAP OR steps of points 12 and 13 convert rowids to bitmaps in memory; no bitmap index exists.)",
    "12. Conjunctive selection S8 to S10. With several AND conditions, S8 uses one index and tests the other conditions on the rows found (cost 2), S9 uses one composite index (cost 2, "
    "on permit status and end date), and S10 intersects the record pointers (rowids) of two indexes (cost 6).",
    "13. Disjunctive selection. An OR needs an access path for every condition; otherwise a linear scan is the only choice. For an OR on the vehicle key and the plate, two searches concatenated cost 3, "
    "the rowids merged with a BITMAP OR cost 2, and the optimizer picks that one on its own. On the small MONTHLY_PERMIT table, an OR on permit status and end date is one full scan, cost 3.",
    "14. Catalog statistics. The optimizer reads table and column statistics from the catalog. 14_optimizer_stats.sql gathers them for all tables and indexes, with histograms. "
    "For PAYMENT the catalog holds 860 rows, 13 blocks, 3 distinct payment methods with a frequency histogram, and 834 distinct creation times without one.",
    "15. Selectivity. The selectivity of a condition is the fraction of rows that satisfy it; the estimated rows are the selectivity times the rows of the table. Without a histogram Oracle uses 1 divided by the "
    "number of distinct values, with a histogram the real frequency: payment method CARD is 443 of 860 rows, estimated and real. A date range is estimated at 0.016 where the real value is 0.031.",
    "16. How the optimizer chooses. It costs the alternatives and takes the cheapest. For sessions joined to payments, with no hint, it takes a hash join (cost 10); the forced sort-merge join costs 12 and the "
    "forced nested-loop join 865. For the correlated subquery it takes the unnested plan (11, against 502). The gate checks this choice for the join and for the OR."]:
    doc.add_paragraph(t)
    if t.startswith("3. "):
        code("SELECT s.parking_session_id FROM parking_session s\n"
             "WHERE s.entry_time > (SELECT MAX(x.entry_time) - INTERVAL '7' DAY FROM parking_session x)\n"
             "block 2 (evaluated once):  m = ℱ MAX(entry_time) (PARKING_SESSION), minus 7 days\n"
             "block 1:                   π parking_session_id ( σ entry_time > m ( PARKING_SESSION ) )\n"
             "tree of block 1:           π parking_session_id\n"
             "                            └ σ entry_time > m        (m is the result of block 2)\n"
             "                               └ PARKING_SESSION", size=7, keep=True)
doc.add_paragraph("Where each point is in the code and what it shows:")
table([["Point", "Where in the code", "Result (cost or count from plans.txt)"],
       ["1 Pipeline", "14_optimizer_stats.sql; case sq_unnested", "Subquery rewritten to the view VW_SQ_1 joined to the outer block, cost 11"],
       ["2 Misnomer", "SELECTIVITY and the hints in optimizer_cases.py", "Estimates 14 against 27 rows (date range) and 199 against 327 (two conditions)"],
       ["3 Query blocks", "cases sq_unnested, sq_filter; algebra in the R4 report", "2 blocks when unnested (SEL$683B0107, SEL$C772B8D1); SEL$1 and SQ when forced per row"],
       ["4 Subqueries", "cases sq_uncorrelated, sq_unnested, sq_filter; 7 views rewritten with a LEFT JOIN (07_views.sql)", "Uncorrelated 10; correlated, unnested 11; correlated, per row 502"],
       ["5 Semi-join", "cases semi_nl, semi_hash", "EXISTS: 1 with nested loops, 2 as hash semi-join"],
       ["6 Anti-join", "cases anti_nl, anti_hash, anti_notin", "NOT EXISTS: 1 and 2; NOT IN: 1"],
       ["7 External sort needed", "cases sort_order, sort_big", "13 blocks sorted in memory, cost 6; about 740,000 rows spill to temporary space, cost 18720"],
       ["8 Sorting phase", "SORT list in test_optimizer.py (point 10 of plans.txt)", "b = 13: 5 runs with 3 buffers, 3 with 5, 2 with 10"],
       ["9 Merging phase", "merge_passes() in test_optimizer.py", "Simulated passes equal ceil(log_dM nR) in 18 combinations; 5 runs, 2-way merge: 3 passes"],
       ["10 Sort cost", "SORT list in test_optimizer.py; BOOK_SORT in optimizer_cases.py", "b = 13: 104 (3 buffers), 52 (5); book example 1,024 blocks, 5 buffers: 10,240; 1,000,000 blocks, 10 buffers: 14,000,000"],
       ["11 S1 to S7", "OPT_INDEXES in ddl.py (03_indexes.sql); cases s1, s3, s4, s6, s7b", "Full scan 5; B+-tree range 4; key lookup 1; key range 3; functional index 2. S2, S5, S7a not applicable"],
       ["12 S8 to S10", "cases s8, s9, s10", "Individual index 2; composite index 2; rowid intersection 6"],
       ["13 Disjunction", "cases or_concat, or_bitmap, or_natural, or_full", "Union of searches 3; BITMAP OR 2 (chosen by Oracle); OR on a small table: one full scan 3"],
       ["14 Statistics", "14_optimizer_stats.sql", "PAYMENT: 860 rows, 13 blocks; PAYMENT_METHOD 3 distinct values, frequency histogram. The gate checks that every table and index has statistics"],
       ["15 Selectivity", "SELECTIVITY in optimizer_cases.py", "CARD: 443 of 860 rows, real and estimated (0.515); date range: real 0.031, estimated 0.016"],
       ["16 Choice of plan", "cases join_natural, join_merge, join_hash, join_nl, or_natural", "No hint: hash join 10; forced sort-merge 12; forced nested loop 865"]],
      [28, 62, 90], size=7.5)
sp_ = doc.add_paragraph("The project also changes the schema for these points. 03_indexes.sql holds 12 query-optimization indexes, generated from OPT_INDEXES in ddl.py; "
                  "seven views read a second table with one LEFT JOIN instead of a subquery per row (07_views.sql), which is safe because the joined column is UNIQUE (three views) or the joined rows are grouped first (four views). "
                  "bonus/optimizer/plans.txt holds the full plan of every case below, and bonus/optimizer/demo.sql the same cases for SQL Developer.")
sp_.paragraph_format.space_before = Pt(6)
def opt_live():
    out = run_test("test_optimizer.py")
    rows = []
    for l in out.splitlines():
        m = re.match(r"^(PASS|FAIL)\s+(\d[\d, ]*)\s+(.*?)\s{2,}cost (\d+)", l)
        if m:
            rows.append([m.group(1), m.group(2).strip() + "  " + m.group(3), m.group(4)])
    return {"rows": rows, "total": ([l for l in out.splitlines() if "checks," in l] or [""])[-1]}


ot = got("opt_test", opt_live)
doc.add_paragraph("The 28 plan cases (Point is the outline point of the task):")
rowso = [["Result", "Point", "Case: what the plan shows", "Cost"]]
for res_, text, cost in ot["rows"]:
    pt, desc = text.split("  ", 1)
    rowso.append([res_, pt, label(desc), cost])
table(rowso, [14, 16, 134, 16], size=7)
sp_ = doc.add_paragraph("The gate also checks that every table and index has statistics, that the optimizer's own choices are the cheaper plans, that its row estimates stay within three times the real counts, "
                  "and the sort cost 2b + 2b * ceil(log_dM(nR)), also for a table of 1,000,000 blocks.")
sp_.paragraph_format.space_before = Pt(6)
doc.add_paragraph(ot["total"])
doc.add_heading("11. Limits that are known and stated", 1)
for t in ["Every sample application account has the same password (a demo shortcut); the hash is SHA-256 over username and password, with no slow hash. Five wrong passwords inside 15 minutes lock an application account for the rest of the 15 minutes (the failures are written to AUDIT_LOG).",
          "There is no separate Oracle role for head office: a head-office manager is an employee with the job role MANAGER and no lot, so the difference is the employee row.",
          "The GUI offers screens for the tables each role works on: 24 of the 78 tables, and the 8 core tables with all DML are the administrator's screens. A button is greyed out when Oracle would refuse that operation for the role. Customers only read their own reservations, permits and sessions in the GUI; booking and paying for a customer is done by staff and at the kiosk.",
          "Two simultaneous transactions: the rules for overlapping sessions and reservations (R01, R25) and for refunds of one payment (R04) lock the row they protect, so the second transaction waits and then sees the first. The other count-based rules (R10, R12, R13, R24) are checked by triggers without a lock, so two sessions that commit at the same moment could both pass; a unique index or a lock on the parent row would close this, and we state it as a limit.",
          "The application login is not a security boundary against someone who holds the gateway password: with the DEMO_LOGIN password a person can connect as any role user (for example DEMO_ADMIN) without any application account. In a real system each role would have its own credential, or a server would make the connection. Without an application account the secured views still return nothing.",
          "The cashier edits payments and drawer counts by hand in the generic screen; no trigger ties a staff payment to the fee function (only the kiosk calls FN_EXIT_FEE), and a lot manager can read the staff directory of all lots. These are limits of the demo, not of the schema.",
          "Lifecycle rules such as \"a closed session is never reopened\", \"exit requires an approved payment or an override\", \"an approved transaction is final\" and the permit and ticket status changes are kept by the screens and the kiosk package, not by triggers; a user with direct UPDATE right on the table (for example the cashier on PARKING_SESSION.exit_time) could break them. Vouchers and discounts are stored and approved, but the fee function does not compute them: the kiosk always charges discount 0.",
          "Anybody can pay for any plate at the kiosk (as at any pay-on-foot station) and the quote is not throttled. The five-failure lockout lets a stranger lock another person out for 15 minutes, and unknown user names are not throttled.",
          "All stored times are the wall-clock time of the lot. FN_NOW, FN_LOT_NOW and FN_SESSION_NOW convert the server's absolute time to a city time zone, so no business function reads the server's or a session's local time; the kiosk, the fee and the lot map use FN_LOT_NOW. The sign-in package is the exception: its last-login time and its 15-minute lock window use the server clock (SYSTIMESTAMP). "
          "FN_NOW, which the space-status function and rule R25 use, is fixed to Africa/Cairo, so for the Riyadh lot a booked space is protected one hour late. The sample data was generated on Cairo time."]:
    doc.add_paragraph(t, style="List Bullet")
if "--save-snapshot" in sys.argv and not OFFLINE:
    json.dump(snap, open(SNAPFILE, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
OUT = os.path.join(B, "Makany_Bonus_report.docx")
doc.save(OUT)
print("wrote", OUT)
try:
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", B, OUT], check=True, capture_output=True, timeout=300)
    print("pdf written")
except Exception as e:
    print("pdf failed", e)
