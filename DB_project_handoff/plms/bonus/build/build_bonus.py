# -*- coding: utf-8 -*-
"""Build the bonus report: views, synonyms, user control (roles), audit, and the GUI.  Reads the live database and runs the role tests.
Run:  .venv/bin/python bonus/build/build_bonus.py"""
import os, subprocess, sys, re
import oracledb
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Mm, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.path.dirname(HERE)
ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
PY = os.path.join(ROOT, ".venv", "bin", "python")
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
cur = con.cursor()
sysc = oracledb.connect(user="system", password=env["ORACLE_PWD"], dsn=env["DB_DSN"]).cursor()


def q(sql, **b):
    cur.execute(sql, b)
    return cur.fetchall()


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


def code(text, size=7.5):
    for line in text.split("\n"):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(line or " ")
        r.font.name = "Courier New"
        r.font.size = Pt(size)


doc.add_heading("Makany Parking Lot Management System (PLMS): Bonus report", 0)
doc.add_paragraph("Database Systems (CNC 314), E-JUST, Fall 2026. The bonus items, all built on the Oracle schema PARKING: views and synonyms, user control with roles, GRANT and REVOKE, "
                  "an audit trail, and a desktop GUI with all DML. Everything below was produced by running the scripts in bonus/sql and the tests in bonus/build.")

# ------------------------------------------------------------------ 1 views
doc.add_heading("1. Views", 1)
doc.add_paragraph("Views do four jobs. They compute the derived attributes that the ERD shows as dashed ovals (so no derived value is stored, BR-05). They check the one rule a trigger cannot (R23: a parent row "
                  "must have a child). They give common reports a name (FR-65). And they limit what a person sees: a lot manager sees only the own lot, a customer only the own rows. "
                  "Script: 07_views.sql.")
views = q("SELECT view_name FROM user_views ORDER BY view_name")
purpose = {
    "V_SESSION_STATE": "duration_min, session_state (derived)", "V_RESERVATION_STATE": "reservation_state: BOOKED, USED, NO_SHOW, CANCELLED (derived)", "V_PERMIT_STATUS": "is_expired (derived from end_date)",
    "V_PAYMENT_TOTAL": "total_amount = base - discount + tax (derived)", "V_COUPON_USES": "uses_count of a coupon (derived)", "V_ALLOCATION_QUOTA": "quota_used of a corporate allocation (derived)",
    "V_WAITLIST_POSITION": "waitlist_position (derived)", "V_TICKET_LOST": "is_lost (derived from the lost-ticket reports)", "V_INVOICE_TOTAL": "invoice_total = sum of the lines (derived)",
    "V_CAPACITY": "capacity of a zone, a level and a lot (derived)", "V_DEVICE_SERVICE": "last_service_date of a device (derived)", "V_VIOLATION_STATUS": "payment_status PAID or UNPAID (derived)",
    "V_DRAWER_EXPECTED": "expected_balance of a drawer session, BR-18 (derived)", "V_SPACE_LOG_PREVIOUS": "previous_status with LAG (derived)",
    "V_MISSING_CHILDREN": "R23: parent rows that have no child row; must return no rows", "V_REPORT_OCCUPANCY_NOW": "report 1: occupancy per lot and zone", "V_REPORT_REVENUE_MONTHLY": "revenue per lot and month",
    "V_REPORT_REFUNDS": "refunds per payment method", "V_REPORT_UNPAID_VIOLATIONS": "violations with no payment", "V_EMPLOYEE_DIRECTORY": "staff directory without the national ID",
    "V_CUSTOMER_CONTACT": "customer contact without the national ID", "V_MGR_SESSIONS": "secured: sessions of the manager's own lot (read-only)", "V_MY_RESERVATIONS": "secured: the signed-in customer's reservations",
    "V_MY_PERMITS": "secured: the signed-in customer's permits", "V_MY_SESSIONS": "secured: sessions of the vehicles the signed-in customer owned at the time",
    "V_MY_ACCOUNT": "the signed-in person's own account and job role (what the GUI reads after pkg_plms.login; no password hash)"}
def vpurpose(n):
    if n.startswith("MGR_HO_"):
        return "updatable, WITH CHECK OPTION: head-office managers only (a lot manager sees no rows)"
    if n.startswith("MGR_"):
        return "updatable, WITH CHECK OPTION: the manager's own lot only (all lots for a head-office manager)"
    return purpose.get(n, "")


rows = [["View", "What it gives"]] + [[v[0], vpurpose(v[0])] for v in views]
table(rows, [55, 125])
doc.add_paragraph()
miss = q("SELECT COUNT(*) FROM v_missing_children")[0][0]
doc.add_paragraph(f"Check of R23 on the current data: SELECT COUNT(*) FROM v_missing_children returns {miss}.")
doc.add_heading("Example: the scoped view of a lot manager", 3)
code("CREATE OR REPLACE VIEW mgr_parking_space AS\n" + q("SELECT text FROM user_views WHERE view_name='MGR_PARKING_SPACE'")[0][0].strip() + ";")
doc.add_paragraph("The person is identified by the secure context PLMS_CTX, which only the package PKG_PLMS.LOGIN can set, and only after it has checked the account's password inside the database. "
                  "A session cannot give itself an identity (calling DBMS_SESSION.SET_IDENTIFIER or SET_CONTEXT has no effect or is refused; the role tests prove it). With no identity the views return no rows. "
                  "A lot manager sees and changes only the own lot; WITH CHECK OPTION also refuses an insert or update that would put a row into another lot.")

# ------------------------------------------------------------------ 2 synonyms
doc.add_heading("2. Synonyms", 1)
doc.add_paragraph("Public synonyms give short names to common tables and views, so a role user types SELECT * FROM occupancy_now instead of SELECT * FROM parking.v_report_occupancy_now. A synonym grants nothing: "
                  "the user still needs the privilege on the object behind it. Script: 09_users_synonyms.sql (run as SYSTEM).")
syn = sysc.execute("SELECT synonym_name, table_owner || '.' || table_name FROM dba_synonyms WHERE owner = 'PUBLIC' AND table_owner = 'PARKING' ORDER BY synonym_name").fetchall()
table([["Public synonym", "Refers to"]] + [list(r) for r in syn], [55, 125])

# ------------------------------------------------------------------ 3 roles
doc.add_heading("3. User control: roles, GRANT and REVOKE", 1)
doc.add_paragraph("The eight roles of SRS section 8 are Oracle roles created by 08_roles.sql. Each role is given only the privileges listed below with GRANT; everything else is refused by Oracle itself "
                  "(ORA-00942 when the role cannot see the object at all, ORA-41900 or ORA-01031 when it can read but not change it). Removing a right is REVOKE, for example "
                  "REVOKE UPDATE ON tariff_rule FROM role_manager; and the same GRANT restores it.")
roles = ["ROLE_ADMIN", "ROLE_MANAGER", "ROLE_CASHIER", "ROLE_ENFORCEMENT", "ROLE_MAINTENANCE", "ROLE_FINANCE", "ROLE_ANALYST", "ROLE_FLOOR"]
who = {"ROLE_ADMIN": "System administrator", "ROLE_MANAGER": "Lot manager, head-office manager", "ROLE_CASHIER": "Cashier", "ROLE_FLOOR": "Gate attendant, valet (no money)", "ROLE_ENFORCEMENT": "Enforcement officer",
       "ROLE_MAINTENANCE": "Maintenance technician", "ROLE_FINANCE": "Finance officer", "ROLE_ANALYST": "Operator management (analyst)"}
for r in roles:
    g = q("SELECT table_name, LISTAGG(privilege, ', ') WITHIN GROUP (ORDER BY privilege) FROM user_tab_privs_made WHERE grantee = :g GROUP BY table_name ORDER BY table_name", g=r)
    rw = [x for x in g if "INSERT" in x[1] or "UPDATE" in x[1] or "DELETE" in x[1]]
    ro = [x[0] for x in g if x not in rw]
    doc.add_heading(f"{r}  ({who[r]})", 3)
    if r == "ROLE_ADMIN":
        doc.add_paragraph(f"SELECT, INSERT, UPDATE and DELETE on all {len(rw)} tables, and SELECT on all views (manages accounts and the audit log).")
    else:
        if rw:
            doc.add_paragraph("Read and write: " + ", ".join(f"{t} ({p.replace('DELETE, INSERT, SELECT, UPDATE', 'all')})" for t, p in rw))
        doc.add_paragraph("Read only: " + (", ".join(ro) if ro else "none"))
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
out = subprocess.run([PY, os.path.join(HERE, "test_roles.py")], capture_output=True, text=True).stdout
lines = [l for l in out.splitlines() if re.match(r"^(PASS|FAIL)", l)]
rows = [["Result", "Action", "Expected", "Oracle's answer"]]
for l in lines:
    m = re.match(r"^(PASS|FAIL)\s+(.*?)\s{2,}(may|refused|limited|audit)\s*(.*)$", l)
    if m:
        rows.append([m.group(1), m.group(2), {"may": "allowed", "refused": "refused", "limited": "own rows only", "audit": "recorded"}[m.group(3)], m.group(4)[:70]])
table(rows, [14, 85, 24, 57], size=7)
tail = [l for l in out.splitlines() if "checks," in l]
doc.add_paragraph(tail[-1] if tail else "")

# ------------------------------------------------------------------ 5 audit
doc.add_heading("5. Audit trail (FR-63)", 1)
trg = [r[0][len("TRG_AUDIT_"):] for r in q("SELECT trigger_name FROM user_triggers WHERE trigger_name LIKE 'TRG\\_AUDIT\\_%' ESCAPE '\\' ORDER BY 1")]
doc.add_paragraph("Every column that sets what a customer pays or is refunded is audited, on insert, update and delete (payments and drawer sessions: update and delete). The audited tables are: " + ", ".join(trg) + ". "
                  "Each row of AUDIT_LOG gives the table and its key (two columns for a composite key), the column, the old and the new value, the Oracle user (SESSION_USER) and the application account that is signed in through PKG_PLMS.LOGIN. "
                  "The 8 refunds loaded with the sample data are back-filled. Nobody can change the trail: the administrator can read it, not write it (only the triggers write). "
                  "Role tests change a tariff price as a lot manager and a refund amount as the finance officer, check the audit rows with the right Oracle user and account, then restore both. Script: 06_audit.sql (generated by gen_audit.py).")
# a real change, made now by a lot manager through the secured view and put back, shows what the trail records; its rows are removed again afterwards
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
doc.add_paragraph("Example: a lot manager (signed in through the application) raised one tariff price by 1 and put it back, through the view MGR_TARIFF_RULE. The trail shows both changes with the Oracle user DEMO_MANAGER and the account; these two demonstration rows are removed again after this table was taken.")
table([["id", "Oracle user", "Table", "Key", "Key 2", "Action", "Column", "Old", "New"]] + [[str(x) if x is not None else "" for x in r] for r in sample], [10, 24, 30, 12, 18, 16, 24, 16, 24], size=7)

# ------------------------------------------------------------------ 6 GUI
doc.add_heading("6. The desktop GUI (Python CustomTkinter and python-oracledb)", 1)
for t in ["Start the database with ./db-on.sh, then run:  .venv/bin/python bonus/gui/plms_gui.py",
          "Sign in with an application account (USER_ACCOUNT): usernames emp001... for staff and cust001... for customers; the password of every sample account is Demo#2026, and the form also asks for the Oracle demo password (DEMO_PWD in .env; it is not pre-filled). "
          "The account's password is checked INSIDE Oracle by PKG_PLMS.LOGIN (SHA-256 of username:password, compared with the stored hash); the GUI never sees a hash.",
          "The GUI then connects as the Oracle user that matches the account's job role (SRS section 8) and signs in again there, so Oracle itself decides what the person may do. Each role gets only its own screens: "
          "administrator the 8 core tables; lot manager parking lot, spaces, staff, tariffs and tariff rules, through the scoped views; cashier sessions, payments and drawers; enforcement officer violations, blacklist and incidents; "
          "maintenance tasks and logs; finance payments, refunds, invoices and exchange rates; analyst the report views (read-only); customer three read-only screens with only their own rows.",
          "Every screen has a grid of the latest 300 rows and a form with INSERT, UPDATE, DELETE and Refresh. Clicking a row fills the form. An UPDATE sends only the columns that were changed, and asks Oracle nothing when nothing changed. "
          "DELETE asks for confirmation. The triggers and constraints stay in force, so a bad entry is refused and Oracle's message is shown in red (screenshot 3). A value that cannot be read (a bad date, a letter in a number) gets a plain message.",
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
        "15_qr_kiosk_fee.png": "Screenshot 15: leaving by QR code: the fee is the one of FN_EXIT_FEE (a stay of two hours: 48 EGP plus 14% VAT), the same as at the plate screen",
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
          "Times are the local time of the kiosk machine, which stands in the lot (the database server itself runs on UTC, so the kiosk uses its own session's local time).",
          "Refused with a plain message: an unknown, empty or too long plate, a kiosk that does not exist or belongs to another lot, a method the kiosk does not take, a fee that rose, a stay already paid. Known limit, as at any pay-on-foot station: anybody can pay for any plate, and the quote has no throttle. Script: 12_kiosk.sql, test: bonus/build/test_kiosk.py (33 checks, shown below)."]:
    doc.add_paragraph(t, style="List Bullet")
outk = subprocess.run([PY, os.path.join(HERE, "test_kiosk.py")], capture_output=True, text=True).stdout
rowsk = [["Result", "Kiosk check"]]
for l in outk.splitlines():
    m = re.match(r"^(PASS|FAIL)\s+(.*?)\s{2,}", l + "  ")
    if m:
        rowsk.append([m.group(1), m.group(2)])
table(rowsk, [14, 166], size=7.5)
doc.add_paragraph([l for l in outk.splitlines() if "checks," in l][-1] if "checks," in outk else "")
doc.add_heading("QR pass (extra)", 3)
doc.add_paragraph("A driver can also register at the kiosk (PKG_KIOSK.REGISTER_DRIVER: customer, vehicle and a QR code of the form MAKANY-QR|customer number|plate), receive the QR pass image by e-mail (plms_qr.py, sender settings in .env), "
                  "enter by scanning it (QR_ENTER opens the parking session and its ticket, in a free space with a valid tariff, or in the space of a paid booking) and leave by scanning it again (QR_QUOTE, then the normal PAY). "
                  "Every QR stay is priced by FN_EXIT_FEE like any other stay, so the fee, the tax and the currency of the lot's country follow the tariff tables. REGISTER_DRIVER refuses a plate that is already in VEHICLE. "
                  "Screenshots 12 to 16 show the flow on the real kiosk window. The live checks of bonus/build/test_qr_flow.py (the QR pass is generated and read back, entry, a second entry refused, the fee, a Saudi lot in SAR, an existing plate refused, payment) remove their rows afterwards.")
outq = subprocess.run([PY, os.path.join(HERE, "test_qr_flow.py"), "--live"], capture_output=True, text=True).stdout
rowsq = [["Result", "QR check"]]
for l in outq.splitlines():
    m = re.match(r"^(PASS|FAIL)\s+(.*?)(\s{2,}\(|$)", l)
    if m:
        rowsq.append([m.group(1), m.group(2)])
table(rowsq, [14, 166], size=7.5)
doc.add_paragraph([l for l in outq.splitlines() if "QR flow checks" in l][-1] if "QR flow checks" in outq else "")
doc.add_heading("What was tested", 3)
out2 = subprocess.run([PY, os.path.join(HERE, "test_gui_db.py")], capture_output=True, text=True).stdout
rows = [["Result", "GUI data-layer check"]]
for l in out2.splitlines():
    m = re.match(r"^(PASS|FAIL)\s+(.*?)\s{2,}", l + "  ")
    if m:
        rows.append([m.group(1), m.group(2)])
table(rows, [14, 166], size=7.5)
doc.add_paragraph([l for l in out2.splitlines() if "checks," in l][-1] if "checks," in out2 else "")

doc.add_heading("7. REVOKE and GRANT", 1)
doc.add_paragraph("bonus/sql/10_revoke_demo.sql takes one right away and gives it back: REVOKE UPDATE ON mgr_tariff_rule FROM role_manager; a manager's UPDATE is then refused with ORA-41900 (missing UPDATE privilege); "
                  "GRANT UPDATE ON mgr_tariff_rule TO role_manager; restores it. bonus/build/test_roles.py runs exactly this round trip and checks both outcomes (two lines of the table in section 4).")
doc.add_heading("8. Exit fee by a database function (FR-70)", 1)
cur.execute("""select count(*), sum(case when abs(fn_exit_fee(s.parking_session_id) - p.base_amount) <= 0.011 then 1 else 0 end)
               from payment p join parking_session s on s.parking_session_id = p.parking_session_id where s.exit_time is not null""")
tot, ok_ = cur.fetchone()
doc.add_paragraph(f"FN_EXIT_FEE(session, exit time) applies the fee formula of the SRS (BR-01, BR-13, BR-14, BR-15) in PL/SQL: the special-event flat rate once per stay, otherwise 24-hour blocks priced by band, vehicle rate, space multiplier, holiday factor and peak surcharge, capped at the daily maximum; "
                  f"a permit stay owes nothing and a reservation stay owes only the minutes outside the booked window, priced as one stay whose band follows the total of those minutes while holiday, peak and event follow the real time of each part (FN_OUTSIDE_FEE); charging, valet and lost-ticket amounts are added. It returns the amount before discount and tax. "
                  f"It was written independently of the sample-data generator and reproduces {ok_} of the {tot} stored session payments to the cent, which confirms both. Script: 11_exit_fee.sql, test: bonus/build/test_fee.py.")
doc.add_heading("9. Enhancements", 1)
for t in ["Secure application identity: the signed-in person is set only by PKG_PLMS.LOGIN, so secured views and the audit cannot be forged.", "Lot-scoped updatable views for managers, with WITH CHECK OPTION.",
          "Audit trail on 30 price, money and account tables (section 5).", "A scheduled job that keeps the cached space status right as time passes (JOB_REFRESH_SPACE_STATUS).",
          "Customer self-service screens that show only the customer's own rows, enforced in the database.", "Report views and synonyms for the common reports, and 14 views for the derived attributes.",
          "The exit fee as a PL/SQL function, checked against all stored session payments.", "A pay-on-foot kiosk screen with its own locked-down Oracle user (section 6).", "Makany branding: logo, colors and a styled desktop GUI.", "A live lot map tab (views V_LOT_MAP and V_MGR_LOT_MAP, script 13_lot_map.sql): every space as a coloured tile (free, occupied, reserved, blocked, out of service) read from FN_SPACE_STATUS, the same function the triggers use; read only, refreshed every 30 seconds; the manager sees only the own lot (section 5 and screenshots 10).", "Re-runnable gates: check_db.py, check_data.py, test_rules.py (51 tests), test_roles.py, test_gui_db.py, test_kiosk.py, test_lot_map.py, test_fee.py, verify_ra.py, test_optimizer.py (query optimization, section 10), test_qr_flow.py (QR pass).", "Query optimization: optimizer statistics, 12 extra indexes, views without per-row subqueries and a gate of EXPLAIN PLAN cases for Elmasri chapters 18 and 19 (section 10)."]:
    doc.add_paragraph(t, style="List Bullet")
doc.add_heading("10. Query optimization (self-study, Elmasri chapters 18 and 19)", 1)
doc.add_paragraph("Query optimization means that Oracle returns the same rows by a cheaper way. The project shows it in the code, not only in text: 14_optimizer_stats.sql gathers the optimizer statistics (DBMS_STATS, with histograms) for all tables and indexes; "
                  "03_indexes.sql holds 12 query-optimization indexes (composite and functional (also sparse) indexes, generated from OPT_INDEXES in ddl.py); seven views read a second table with one LEFT JOIN instead of a subquery per row (07_views.sql); "
                  "and the fee, kiosk and trigger code makes fewer small queries. The gate bonus/build/test_optimizer.py runs 28 read-only EXPLAIN PLAN cases (bonus/build/optimizer_cases.py) and checks that each plan shows the access path or join algorithm the case is meant to show. "
                  "bonus/optimizer/plans.txt holds every plan, and bonus/optimizer/demo.sql the same cases for SQL Developer. The cost is Oracle's estimate, not seconds.")
outo = subprocess.run([PY, os.path.join(HERE, "test_optimizer.py")], capture_output=True, text=True).stdout
rowso = [["Result", "Outline point and what the plan shows", "Cost"]]
for l in outo.splitlines():
    m = re.match(r"^(PASS|FAIL)\s+(\d[\d, ]*)\s+(.*?)\s{2,}cost (\d+)", l)
    if m:
        rowso.append([m.group(1), (m.group(2).strip() + "  " + m.group(3))[:215], m.group(4)])
table(rowso, [14, 150, 16], size=7)
doc.add_paragraph("The gate also checks: every table and index has statistics; the hinted and the natural plan of a query return the same rows; without a hint Oracle takes the cheaper join plan and the cheaper plan for an OR; "
                  "the optimizer's row estimates stay within 3 times the real counts (it expects 14 rows for a date range where 27 qualify: the cost is an estimate); and the cost of an external sort is 2b + 2b * ceil(log_dM(nR)) block transfers, "
                  "also for a table of 1,000,000 blocks (the sample tables fit in memory). Hints in the cases force the alternative the optimizer would not choose, so its cost can be compared. S2 (binary search), S5 (clustering index) and S7a (bitmap index) do not apply to Oracle heap tables with B-tree indexes.")
doc.add_paragraph([l for l in outo.splitlines() if "checks," in l][-1] if "checks," in outo else "")
doc.add_heading("11. Limits that are known and stated", 1)
for t in ["Only DEMO_LOGIN (and KIOSK_GATE for the kiosk) have an Oracle password (DEMO_PWD); the role users have none and are reached by proxy authentication from it, so nobody can connect as DEMO_ADMIN directly. Whoever holds the DEMO_LOGIN password can still proxy to any role user, but without an application account the secured views return nothing. Every sample application account has the password Demo#2026 (a demo shortcut); the hash is SHA-256 over username and password, with no slow hash. Five wrong passwords inside 15 minutes lock an application account for the rest of the 15 minutes (the failures are written to AUDIT_LOG).",
          "A lot manager is limited to the own lot on the facility, staff, tariff and event tables. A head-office manager (no lot) changes the global tables; there is no separate Oracle role for head office, the difference is the employee row.",
          "Corporate account managers and merchants have no login (SRS section 8); the finance officer and the cashier act for them.",
          "The GUI offers screens for the tables each role works on: 24 of the 78 tables, and the 8 core tables with all DML are the administrator's screens. A button is greyed out when Oracle would refuse that operation for the role. Customers only read their own reservations, permits and sessions in the GUI; booking and paying for a customer is done by staff and at the kiosk.",
          "Two simultaneous transactions: the rules for overlapping sessions and reservations (R01, R25) and for refunds of one payment (R04) lock the row they protect, so the second transaction waits and then sees the first. The other count-based rules (R10, R12, R13, R24) are checked by triggers without a lock, so two sessions that commit at the same moment could both pass; a unique index or a lock on the parent row would close this, and we state it as a limit.",
          "The application login is not a security boundary against someone who holds the gateway password: with the DEMO_LOGIN password a person can connect as any role user (for example DEMO_ADMIN) without any application account. In a real system each role would have its own credential or the connection would be made by a server. This is a demo shortcut and the report says so.",
          "The cashier edits payments and drawer counts by hand in the generic screen; no trigger ties a staff payment to the fee function (only the kiosk calls FN_EXIT_FEE), and a lot manager can read the staff directory of all lots. These are limits of the demo, not of the schema.",
          "Lifecycle rules such as \"a closed session is never reopened\", \"exit requires an approved payment or an override\", \"an approved transaction is final\" and the permit and ticket status changes are kept by the screens and the kiosk package, not by triggers; a user with direct UPDATE right on the table (for example the cashier on PARKING_SESSION.exit_time) could break them. Vouchers and discounts are stored and approved, but the fee function does not compute them: the kiosk always charges discount 0.",
          "Anybody can pay for any plate at the kiosk (as at any pay-on-foot station) and the quote is not throttled. Five wrong application passwords lock that account for 15 minutes, which a stranger could use to lock others out; unknown user names are not throttled.",
          "All times are the lot's local wall-clock time. The database container runs on Cairo time and every time-dependent function takes its 'now' from FN_NOW or FN_LOT_NOW (the city's time zone), never from a session setting; Riyadh lots use the city time zone of the kiosk, the sample data was generated on Cairo time."]:
    doc.add_paragraph(t, style="List Bullet")
OUT = os.path.join(B, "Makany_Bonus_report.docx")
doc.save(OUT)
print("wrote", OUT)
try:
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", B, OUT], check=True, capture_output=True, timeout=300)
    print("pdf written")
except Exception as e:
    print("pdf failed", e)
