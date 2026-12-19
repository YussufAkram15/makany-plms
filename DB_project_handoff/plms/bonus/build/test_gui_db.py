"""Bonus gate: the GUI's data layer does INSERT, UPDATE, DELETE and SELECT on the 8 core tables (NFR-05) and passes Oracle's refusals through.
Runs as DEMO_ADMIN and removes everything it adds, so the data is as it was.  Run:  .venv/bin/python bonus/build/test_gui_db.py"""
import datetime as dt
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gui"))
import oracledb
import plms_db as pdb
DEMO_APP_PASSWORD = "Demo#2026"      # the public sample-account password (documented in the Bonus report)

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
DSN, DP = env["DB_DSN"], env["DEMO_PWD"]
P = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=DSN)
AUDIT_BASE = P.cursor().execute("SELECT NVL(MAX(audit_log_id),0) FROM audit_log").fetchone()[0]   # the test leaves no audit rows behind
pc = P.cursor()


def one(sql, **b):
    pc.execute(sql, b)
    return pc.fetchone()[0]


def count(t):
    return one(f"SELECT COUNT(*) FROM {t}")


before = {t: count(t) for t in pdb.CORE}
db = pdb.Db("DEMO_ADMIN", DP, DSN)
out = []


KEY = {"CUSTOMER": "cust", "VEHICLE": "veh", "PARKING_LOT": "lot", "PARKING_SPACE": "space", "PARKING_SESSION": "sess", "RESERVATION": "res", "MONTHLY_PERMIT": "perm", "PAYMENT": "pay"}


def step(label, fn):
    # safety: an UPDATE or DELETE runs only on a row that THIS test inserted (never on an existing sample row)
    words = label.split()
    if ("update" in label or "delete" in label) and words[0] in KEY and ids.get(KEY[words[0]]) is None:
        out.append((label, "FAIL", "skipped: the row this test inserted does not exist"))
        return
    try:
        fn()
        out.append((label, "PASS", ""))
    except Exception as e:
        db.rollback()
        out.append((label, "FAIL", str(e).split("\n")[0][:140]))


ids = {}


def number_cases():
    """Thousands separators and decimal commas in a number field (a comma used to turn 1,000 into 1.0 without a word)."""
    cases = [("1,000", 1000), ("1,250,000.50", pdb.Decimal("1250000.50")), ("2,5", pdb.Decimal("2.5")), ("1000.5", pdb.Decimal("1000.5")), ("  42 ", 42), ("1 000", 1000)]
    for text, want in cases:
        got = pdb.Db.to_python(text, "NUMBER(10,2)")
        assert got == want and (isinstance(got, int) == isinstance(want, int)), f"{text!r} gave {got!r}, wanted {want!r}"
    for bad in ("1,2,3", "12,345,6", "1,0000", "abc"):
        try:
            pdb.Db.to_python(bad, "NUMBER(10)")
        except pdb.InputProblem:
            continue
        raise AssertionError(f"{bad!r} was accepted")


step("number field: 1,000 reads as 1000, 2,5 as 2.5, nonsense is refused", number_cases)


def last(table):
    """id of the row just inserted, or None when the insert did not add a row."""
    pk = db.pk_columns(table)[0]
    if count(table) != before[table] + 1:
        return None
    return one(f"SELECT MAX({pk}) FROM {table}")


# ----- parents first
step("CUSTOMER insert", lambda: db.insert("CUSTOMER", dict(customer_id="", first_name="Test", last_name="Gui", national_id="29901011234567", email="gui.test@example.com", registered_at="")))
ids["cust"] = last("CUSTOMER")
step("CUSTOMER update", lambda: db.update("CUSTOMER", {"customer_id": ids["cust"]}, dict(first_name="Tested", last_name="Gui", national_id="29901011234567", email="gui.test2@example.com", registered_at="2026-12-18")))
step("VEHICLE insert", lambda: db.insert("VEHICLE", dict(vehicle_id="", vehicle_model_id="1", country_id="1", plate_number="TST 0001", color="Pink")))
ids["veh"] = last("VEHICLE")
step("VEHICLE update", lambda: db.update("VEHICLE", {"vehicle_id": ids["veh"]}, dict(vehicle_model_id="1", country_id="1", plate_number="TST 0001", color="Purple")))
step("PARKING_LOT insert", lambda: db.insert("PARKING_LOT", dict(parking_lot_id="", parking_operator_id="1", district_id="1", lot_name="GUI Test Lot", address="1 Test Street", lot_status="")))
ids["lot"] = last("PARKING_LOT")
step("PARKING_LOT update", lambda: db.update("PARKING_LOT", {"parking_lot_id": ids["lot"]}, dict(parking_operator_id="1", district_id="1", lot_name="GUI Test Lot 2", address="1 Test Street", lot_status="MAINTENANCE")))
# the new lot needs a level, zone and tariff for a session: reuse zone 1 of lot 1 for the space and session
step("PARKING_SPACE insert", lambda: db.insert("PARKING_SPACE", dict(parking_space_id="", parking_zone_id="1", space_type_id="1", space_number="GUI-99", space_status="")))
ids["space"] = last("PARKING_SPACE")
step("PARKING_SPACE update", lambda: db.update("PARKING_SPACE", {"parking_space_id": ids["space"]}, dict(parking_zone_id="1", space_type_id="1", space_number="GUI-98", space_status="AVAILABLE")))
tariff = one("SELECT tariff_id FROM tariff WHERE parking_zone_id=1 AND valid_to IS NULL")
step("PARKING_SESSION insert", lambda: db.insert("PARKING_SESSION", dict(parking_session_id="", vehicle_id=ids["veh"], parking_space_id=ids["space"], tariff_id=tariff, reservation_id="", monthly_permit_id="", entry_time="2026-12-21 08:00", exit_time="")))
ids["sess"] = last("PARKING_SESSION")
step("PARKING_SESSION update (exit time)", lambda: db.update("PARKING_SESSION", {"parking_session_id": ids["sess"]}, dict(vehicle_id=ids["veh"], parking_space_id=ids["space"], tariff_id=tariff, reservation_id="", monthly_permit_id="", entry_time="2026-12-21 08:00", exit_time="2026-12-21 10:30")))
sp2 = one("SELECT MAX(parking_space_id) FROM parking_space WHERE parking_zone_id=1 AND parking_space_id <> :s", s=ids["space"])
step("RESERVATION insert", lambda: db.insert("RESERVATION", dict(reservation_id="", customer_id=ids["cust"], vehicle_id=ids["veh"], parking_space_id=ids["space"], start_time="2026-12-22 09:00", end_time="2026-12-22 11:00",
                                                                  quoted_price="40", booked_at="2026-12-18 12:00", cancelled_at="", cancel_reason="", cancel_penalty="")))
ids["res"] = last("RESERVATION")
step("RESERVATION update (cancel)", lambda: db.update("RESERVATION", {"reservation_id": ids["res"]}, dict(customer_id=ids["cust"], vehicle_id=ids["veh"], parking_space_id=ids["space"], start_time="2026-12-22 09:00", end_time="2026-12-22 11:00",
                                                                  quoted_price="40", booked_at="2026-12-18 12:00", cancelled_at="2026-12-19 09:00", cancel_reason="GUI test", cancel_penalty="8")))
plan = one("SELECT MIN(p.subscription_plan_id) FROM subscription_plan p WHERE (SELECT COUNT(*) FROM monthly_permit m WHERE m.subscription_plan_id=p.subscription_plan_id AND m.permit_status='ACTIVE' AND m.end_date >= TRUNC(SYSDATE)) < p.max_permits")
step("MONTHLY_PERMIT insert", lambda: db.insert("MONTHLY_PERMIT", dict(monthly_permit_id="", subscription_plan_id=plan, customer_id=ids["cust"], corporate_account_id="", start_date="2026-12-18", end_date="2027-01-17", permit_status="")))
ids["perm"] = last("MONTHLY_PERMIT")
step("MONTHLY_PERMIT update (suspend)", lambda: db.update("MONTHLY_PERMIT", {"monthly_permit_id": ids["perm"]}, dict(subscription_plan_id=plan, customer_id=ids["cust"], corporate_account_id="", start_date="2026-12-18", end_date="2027-01-17", permit_status="SUSPENDED")))
tax = one("SELECT t.tax_id FROM tax t JOIN country c ON c.country_id=t.country_id WHERE c.iso_code='EG' AND t.valid_to IS NULL")
step("PAYMENT insert (booking payment of the reservation)", lambda: db.insert("PAYMENT", dict(payment_id="", parking_session_id="", reservation_id=ids["res"], monthly_permit_id="", violation_id="", tax_id=tax, coupon_id="", discount_id="",
                                                                                          device_id="", cash_drawer_session_id="", payment_method="CARD", base_amount="40", discount_value="", tax_amount="5.6", created_at="2026-12-18 12:01")))
ids["pay"] = last("PAYMENT")
step("PAYMENT update (amount)", lambda: db.update("PAYMENT", {"payment_id": ids["pay"]}, dict(parking_session_id="", reservation_id=ids["res"], monthly_permit_id="", violation_id="", tax_id=tax, coupon_id="", discount_id="",
                                                                                           device_id="", cash_drawer_session_id="", payment_method="WALLET", base_amount="40", discount_value="0", tax_amount="5.6", created_at="2026-12-18 12:01")))
rows = db.list_rows("PAYMENT")
out.append(("SELECT lists the payments (newest first, includes the new one)", "PASS" if rows[1][0][0] == ids["pay"] else "FAIL", f"first id {rows[1][0][0]}"))
# ----- delete in reverse order
for t, k in (("PAYMENT", "pay"), ("MONTHLY_PERMIT", "perm"), ("RESERVATION", "res"), ("PARKING_SESSION", "sess"), ("PARKING_SPACE", "space"), ("PARKING_LOT", "lot"), ("VEHICLE", "veh"), ("CUSTOMER", "cust")):
    pk = db.pk_columns(t)[0]
    step(f"{t} delete", lambda t=t, k=k, pk=pk: db.delete(t, {pk: ids[k]}))
# the identity columns were moved past the sample data, so a GUI insert never collides: checked by the inserts above (no ORA-00001)
after = {t: count(t) for t in pdb.CORE}
out.append(("the 8 core tables hold exactly the rows they held before", "PASS" if after == before else "FAIL", f"{before} -> {after}" if after != before else ""))
# ----- Oracle's refusal reaches the GUI
cash = pdb.Db("DEMO_CASHIER", DP, DSN)
try:
    cash.insert("PARKING_LOT", dict(parking_lot_id="", parking_operator_id="1", district_id="1", lot_name="Not allowed", address="x", lot_status=""))
    out.append(("cashier INSERT into PARKING_LOT is refused", "FAIL", "accepted"))
except oracledb.DatabaseError as e:
    cash.rollback()
    out.append(("cashier INSERT into PARKING_LOT is refused (message shown in the GUI)", "PASS", str(e).split("\n")[0][:90]))
try:
    cash.update("PARKING_LOT", {"parking_lot_id": "1"}, dict(parking_operator_id="1", district_id="1", lot_name="Hacked", address="x", lot_status="ACTIVE"))
    out.append(("cashier UPDATE of PARKING_LOT is refused", "FAIL", "accepted"))
except oracledb.DatabaseError as e:
    cash.rollback()
    out.append(("cashier UPDATE of PARKING_LOT is refused", "PASS", str(e).split("\n")[0][:90]))
# ----- sign-in is checked INSIDE Oracle (pkg_plms.login) and the secure context says who is signed in
lg = pdb.Db("DEMO_LOGIN", DP, DSN)
try:
    lg.sign_in("emp001", DEMO_APP_PASSWORD)
    acct = lg.my_account()
    out.append(("sign-in with the right password sets the identity (emp001 is the administrator)", "PASS" if acct and acct[3] == "ADMIN" else "FAIL", str(acct)))
except oracledb.DatabaseError as e:
    out.append(("sign-in with the right password", "FAIL", str(e).split("\n")[0][:100]))
lg2 = pdb.Db("DEMO_LOGIN", DP, DSN)
try:
    lg2.sign_in("emp001", "wrong")
    out.append(("sign-in with a wrong password is refused", "FAIL", "accepted"))
except oracledb.DatabaseError as e:
    out.append(("sign-in with a wrong password is refused (ORA-20100)", "PASS" if "ORA-20100" in str(e) else "FAIL", str(e).split("\n")[0][:80]))
# ----- an update sends only the changed columns, and nothing at all when nothing changed
cu = one("SELECT MAX(customer_id) FROM customer")
orig = {"customer_id": str(cu), "first_name": "", "last_name": "", "national_id": "", "email": "", "registered_at": ""}
row = pc.execute("SELECT first_name, last_name, national_id, email, registered_at FROM customer WHERE customer_id=:c", c=cu).fetchone()
orig.update(first_name=row[0], last_name=row[1], national_id=row[2] or "", email=row[3] or "", registered_at=pdb.Db.to_text(row[4]))
n = db.update("CUSTOMER", {"customer_id": cu}, dict(orig), original=dict(orig))
out.append(("an update with no changed column sends nothing", "PASS" if n == 0 else "FAIL", f"rows {n}"))
# ----- friendly input errors
try:
    db.insert("CUSTOMER", dict(customer_id="", first_name="X", last_name="Y", national_id="", email="", registered_at="not a date"))
    out.append(("a bad date gives a plain message, not a Python error", "FAIL", "accepted"))
except pdb.InputProblem as e:
    out.append(("a bad date gives a plain message, not a Python error", "PASS", str(e)))
# ----- screens by role
out.append(("every Oracle user of a role has a screen list; the manager works on scoped views only", "PASS" if all(v[1].startswith("MGR_") for v in pdb.SCREENS["DEMO_MANAGER"]) and set(pdb.SCREENS) >= set(pdb.ROLE_USER.values()) else "FAIL", ""))

# ----- 12-hour times in the staff grid: typed and shown as 11:00 PM, 24-hour still accepted
t12 = pdb.Db.to_python("2026-11-04 11:00 PM", "TIMESTAMP")
t24 = pdb.Db.to_python("2026-11-04 23:00", "TIMESTAMP")
out.append(("a time typed as 11:00 PM and as 23:00 is the same value", "PASS" if t12 == t24 == dt.datetime(2026, 11, 4, 23, 0) else "FAIL", str(t12)))
out.append(("the grid shows times in 12-hour format", "PASS" if pdb.Db.to_text(t24) == "2026-11-04 11:00 PM" and pdb.Db.to_text(dt.datetime(2026, 11, 4, 9, 5, 30)) == "2026-11-04 09:05:30 AM" else "FAIL", pdb.Db.to_text(t24)))

# ----- the manager's Employee screen reads the scoped view, which has no national_id (review H-01); buttons follow what Oracle grants (H-02)
mg = pdb.Db("DEMO_MANAGER", DP, DSN)
mg.use_source("EMPLOYEE", "MGR_EMPLOYEE")
try:
    names, rows = mg.list_rows("EMPLOYEE")
    out.append(("manager's Employee screen lists the scoped view without national_id", "PASS" if "NATIONAL_ID" not in [n.upper() for n in names] else "FAIL", f"{len(rows)} rows"))
except oracledb.DatabaseError as e:
    out.append(("manager's Employee screen lists the scoped view without national_id", "FAIL", str(e)[:80]))
mg.close()
ck = pdb.Db("DEMO_CASHIER", DP, DSN)
cp = (ck.privileges("PAYMENT"), ck.privileges("PARKING_SESSION"))
out.append(("cashier: Payment gets Insert only, no Update or Delete button", "PASS" if "INSERT" in cp[0] and not cp[0] & {"UPDATE", "DELETE"} else "FAIL", str(sorted(cp[0]))))
out.append(("cashier: Parking session has no Delete button", "PASS" if "DELETE" not in cp[1] else "FAIL", str(sorted(cp[1]))))
ck.close()
out.append(("admin: all three buttons on Parking lot", "PASS" if {"INSERT", "UPDATE", "DELETE"} <= db.privileges("PARKING_LOT") else "FAIL", ""))

w = max(len(r[0]) for r in out)
bad = 0
for label, st, note in out:
    print(f"{st}  {label:<{w}}  {note}")
    bad += st != "PASS"
P.cursor().execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=AUDIT_BASE)
P.commit()
print(f"\n{len(out)} checks, {len(out) - bad} passed, {bad} failed")
sys.exit(1 if bad else 0)
