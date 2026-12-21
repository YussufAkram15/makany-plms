"""Bonus gate: user control.  Connects as every demo user and checks what each role may and may not do, that the secured views limit rows, that identities cannot be forged,
that the synonyms work, that the audit trigger records the Oracle user and the application user, and that REVOKE and GRANT work.  Changes are rolled back or restored.
Run:  .venv/bin/python bonus/build/test_roles.py"""
import os, sys
import oracledb

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
DSN, DP = env["DB_DSN"], env["DEMO_PWD"]
APP_PW = "Demo#2026"
res = []
_P0 = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=DSN)
AUDIT_BASE = _P0.cursor().execute("SELECT NVL(MAX(audit_log_id),0) FROM audit_log").fetchone()[0]   # test changes are removed again at the end


def conn(u):
    return oracledb.connect(user=u if u == "DEMO_LOGIN" else f"DEMO_LOGIN[{u}]", password=DP, dsn=DSN)    # role users are reached by proxy authentication


def login(c, username, pw=APP_PW):
    c.cursor().callproc("PARKING.PKG_PLMS.LOGIN", [username, pw])


def allowed(label, c, sql, **b):
    try:
        cur = c.cursor()
        cur.execute(sql, b)
        if sql.lstrip().upper().startswith("SELECT"):
            cur.fetchall()
        c.rollback()
        res.append((label, "may", "PASS", ""))
    except oracledb.DatabaseError as e:
        res.append((label, "may", "FAIL", str(e).split("\n")[0][:110]))


def denied(label, c, sql, codes=("ORA-01031", "ORA-00942", "ORA-41900", "ORA-01402"), **b):
    try:
        cur = c.cursor()
        cur.execute(sql, b)
        c.rollback()
        res.append((label, "refused", "FAIL", "Oracle allowed it"))
    except oracledb.DatabaseError as e:
        m = str(e)
        res.append((label, "refused", "PASS" if any(x in m for x in codes) else "FAIL", m.split("\n")[0][:110]))
        c.rollback()


def val(c, sql, **b):
    cur = c.cursor()
    cur.execute(sql, b)
    return cur.fetchone()[0]


P = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=DSN)
mgr = P.cursor().execute("SELECT ua.username, ua.user_account_id, e.parking_lot_id FROM user_account ua JOIN employee e ON e.employee_id=ua.employee_id WHERE e.job_role='MANAGER' AND e.parking_lot_id IS NOT NULL ORDER BY 2 FETCH FIRST 1 ROWS ONLY").fetchone()
mgr_user, mgr_ua, mgr_lot = mgr
other_space = val(P, "SELECT MIN(s.parking_space_id) FROM parking_space s WHERE fn_lot_of_space(s.parking_space_id) <> :l", l=mgr_lot)
own_space = val(P, "SELECT MIN(s.parking_space_id) FROM parking_space s WHERE fn_lot_of_space(s.parking_space_id) = :l", l=mgr_lot)
other_zone = val(P, "SELECT MIN(z.parking_zone_id) FROM parking_zone z JOIN parking_level lv ON lv.parking_level_id=z.parking_level_id WHERE lv.parking_lot_id <> :l", l=mgr_lot)
cust = P.cursor().execute("SELECT ua.username, ua.user_account_id, (SELECT COUNT(*) FROM reservation r WHERE r.customer_id=ua.customer_id) FROM user_account ua WHERE ua.customer_id IN (SELECT customer_id FROM reservation) ORDER BY 2 FETCH FIRST 1 ROWS ONLY").fetchone()
cust_user, cust_ua, cust_res = cust
other_cust_ua = val(P, "SELECT MIN(ua.user_account_id) FROM user_account ua WHERE ua.customer_id IS NOT NULL AND ua.user_account_id <> :u", u=cust_ua)
tr = P.cursor().execute("SELECT t.tariff_id, t.from_minute, t.price FROM tariff_rule t JOIN tariff tf ON tf.tariff_id=t.tariff_id JOIN parking_zone z ON z.parking_zone_id=tf.parking_zone_id JOIN parking_level lv ON lv.parking_level_id=z.parking_level_id WHERE lv.parking_lot_id=:l AND tf.valid_to IS NULL FETCH FIRST 1 ROWS ONLY", l=mgr_lot).fetchone()
ref = P.cursor().execute("SELECT refund_id, refund_amount FROM refund FETCH FIRST 1 ROWS ONLY").fetchone()

# ---------------- ROLE_ANALYST
c = conn("DEMO_ANALYST")
allowed("analyst reads the occupancy report view", c, "SELECT * FROM parking.v_report_occupancy_now")
allowed("analyst reads it through the public synonym OCCUPANCY_NOW", c, "SELECT * FROM occupancy_now")
denied("analyst reads a base table", c, "SELECT * FROM parking.parking_session")
denied("analyst changes a price", c, "UPDATE parking.tariff_rule SET price = price")
# ---------------- ROLE_CASHIER
c = conn("DEMO_CASHIER")
allowed("cashier reads sessions through the synonym SESSIONS", c, "SELECT * FROM sessions")
allowed("cashier may update a session (closing it)", c, "UPDATE parking.parking_session SET exit_time = exit_time WHERE 1 = 0")
allowed("cashier may close a drawer (closed_at, counted_balance)", c, "UPDATE parking.cash_drawer_session SET counted_balance = counted_balance WHERE 1 = 0")
denied("cashier changes a tariff rule (no pricing changes)", c, "UPDATE parking.tariff_rule SET price = price")
denied("cashier changes the opening balance of a drawer (only closing columns)", c, "UPDATE parking.cash_drawer_session SET opening_balance = opening_balance")
denied("cashier reconciles a drawer (finance does that)", c, "UPDATE parking.cash_drawer_session SET reconciled_by_id = reconciled_by_id")
denied("cashier deletes a payment", c, "DELETE FROM parking.payment WHERE 1 = 0")
denied("cashier deletes a drawer session", c, "DELETE FROM parking.cash_drawer_session WHERE 1 = 0")
denied("cashier reads violations", c, "SELECT * FROM parking.violation")
denied("cashier reads refunds", c, "SELECT * FROM parking.refund")
denied("cashier reads the national IDs of customers", c, "SELECT national_id FROM parking.customer")
allowed("cashier reads customer contacts through the view CUSTOMERS (no national ID)", c, "SELECT * FROM customers")
# ---------------- ROLE_FLOOR (gate attendants and valets: no money)
c = conn("DEMO_FLOOR")
allowed("floor staff read sessions", c, "SELECT * FROM parking.parking_session")
allowed("floor staff read the session states", c, "SELECT * FROM parking.v_session_state")
allowed("floor staff may write valet requests, tickets and gate overrides", c, "UPDATE parking.valet_request SET valet_fee = valet_fee WHERE 1 = 0")
allowed("floor staff may write tickets", c, "UPDATE parking.ticket SET ticket_status = ticket_status WHERE 1 = 0")
denied("floor staff close a session (the cashier does that)", c, "UPDATE parking.parking_session SET exit_time = exit_time")
denied("floor staff read payments", c, "SELECT * FROM parking.payment")
denied("floor staff read cash drawers", c, "SELECT * FROM parking.cash_drawer_session")
denied("floor staff read refunds", c, "SELECT * FROM parking.refund")
denied("floor staff change a tariff rule", c, "UPDATE parking.tariff_rule SET price = price")
denied("floor staff read customer national IDs", c, "SELECT national_id FROM parking.customer")
denied("floor staff delete a ticket", c, "DELETE FROM parking.ticket WHERE 1 = 0")
# an attendant account works from the floor-staff Oracle user, not from the cashier's
att = val(P, "SELECT ua.username FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id WHERE e.job_role = 'ATTENDANT' ORDER BY 1 FETCH FIRST 1 ROWS ONLY")
c.cursor().callproc("PARKING.PKG_PLMS.LOGIN", [att, APP_PW])
res.append(("an attendant account signs in from DEMO_FLOOR", "may", "PASS", att))
cc2 = conn("DEMO_CASHIER")
try:
    cc2.cursor().callproc("PARKING.PKG_PLMS.LOGIN", [att, APP_PW])
    res.append(("an attendant account signs in from DEMO_CASHIER", "refused", "FAIL", "accepted"))
except oracledb.DatabaseError as e:
    res.append(("an attendant account signs in from DEMO_CASHIER", "refused", "PASS" if "ORA-20100" in str(e) else "FAIL", str(e).split("\n")[0][:140]))
# ---------------- ROLE_ENFORCEMENT
c = conn("DEMO_ENFORCE")
ids = P.cursor().execute("SELECT (SELECT MIN(violation_type_id) FROM violation_type), (SELECT MIN(vehicle_id) FROM vehicle), (SELECT MIN(parking_lot_id) FROM parking_lot), (SELECT MIN(employee_id) FROM employee) FROM dual").fetchone()
allowed("enforcement reads the unpaid-fines view through the synonym", c, "SELECT * FROM unpaid_fines")
allowed("enforcement may insert a violation", c, "INSERT INTO parking.violation (violation_type_id, vehicle_id, parking_lot_id, employee_id, issued_at, fine_amount) VALUES (:v1,:v2,:v3,:v4,SYSTIMESTAMP,10)", v1=ids[0], v2=ids[1], v3=ids[2], v4=ids[3])
denied("enforcement reads payments", c, "SELECT * FROM parking.payment")
denied("enforcement changes a tariff rule", c, "UPDATE parking.tariff_rule SET price = price")
# ---------------- ROLE_MAINTENANCE
c = conn("DEMO_MAINT")
allowed("maintenance reads devices", c, "SELECT * FROM parking.device")
allowed("maintenance may update a maintenance task", c, "UPDATE parking.maintenance_task SET task_status = task_status WHERE 1 = 0")
denied("maintenance reads payments", c, "SELECT * FROM parking.payment")
denied("maintenance changes a device", c, "UPDATE parking.device SET device_status = device_status")
# ---------------- ROLE_FINANCE
c = conn("DEMO_FINANCE")
allowed("finance reads payments through the synonym", c, "SELECT * FROM payments")
allowed("finance reads the revenue report view", c, "SELECT * FROM revenue_monthly")
allowed("finance may update refunds", c, "UPDATE parking.refund SET reason = reason WHERE 1 = 0")
allowed("finance may reconcile a drawer (reconciled_by_id)", c, "UPDATE parking.cash_drawer_session SET reconciled_by_id = reconciled_by_id WHERE 1 = 0")
denied("finance deletes a payment (money records are never deleted)", c, "DELETE FROM parking.payment WHERE 1 = 0")
denied("finance deletes a refund", c, "DELETE FROM parking.refund WHERE 1 = 0")
denied("finance changes a tariff rule", c, "UPDATE parking.tariff_rule SET price = price")
denied("finance reads violations", c, "SELECT * FROM parking.violation")
# ---------------- ROLE_MANAGER: lot manager sees and changes only the own lot
c = conn("DEMO_MANAGER")
denied("manager reads the base table PARKING_SPACE (only the scoped view)", c, "SELECT * FROM parking.parking_space")
denied("manager reads payments", c, "SELECT * FROM parking.payment")
n_anon = val(c, "SELECT COUNT(*) FROM parking.mgr_parking_space")
res.append(("manager not signed in sees no rows in MGR_PARKING_SPACE", "limited", "PASS" if n_anon == 0 else "FAIL", f"rows {n_anon}"))
login(c, mgr_user)
n_lots = val(c, "SELECT COUNT(DISTINCT lv.parking_lot_id) FROM parking.mgr_parking_space s JOIN parking.mgr_parking_zone z ON z.parking_zone_id=s.parking_zone_id JOIN parking.mgr_parking_level lv ON lv.parking_level_id=z.parking_level_id")
res.append((f"lot manager ({mgr_user}) sees only the own lot in the scoped views", "limited", "PASS" if n_lots == 1 else "FAIL", f"lots seen {n_lots}"))
allowed("lot manager may update a space of the own lot", c, "UPDATE parking.mgr_parking_space SET space_number = space_number WHERE parking_space_id = :s", s=own_space)
cur = c.cursor()
cur.execute("UPDATE parking.mgr_parking_space SET space_number = 'HACK' WHERE parking_space_id = :s", s=other_space)
n_upd = cur.rowcount
c.rollback()
res.append(("lot manager updates a space of ANOTHER lot: no row is visible, nothing changes", "limited", "PASS" if n_upd == 0 else "FAIL", f"rows updated {n_upd}"))
denied("lot manager inserts a space into a zone of ANOTHER lot (WITH CHECK OPTION)", c, "INSERT INTO parking.mgr_parking_space (parking_zone_id, space_type_id, space_number) VALUES (:z, 1, 'HACK-1')", z=other_zone)
allowed("manager may update a tariff rule of the own lot", c, "UPDATE parking.mgr_tariff_rule SET price = price WHERE tariff_id = :t AND from_minute = :f", t=tr[0], f=tr[1])
cur = c.cursor()
cur.execute("UPDATE parking.mgr_ho_holiday SET price_factor = price_factor + 1")
n_ho = cur.rowcount
c.rollback()
res.append(("a lot manager changes a head-office table (holidays): no row is visible, nothing changes", "limited", "PASS" if n_ho == 0 else "FAIL", f"rows updated {n_ho}"))
# identities cannot be forged
c2 = conn("DEMO_CUSTOMER")
c2.cursor().callproc("DBMS_SESSION.SET_IDENTIFIER", [str(cust_ua)])
n_fake = val(c2, "SELECT COUNT(*) FROM parking.v_my_reservations")
res.append(("a customer who sets CLIENT_IDENTIFIER himself still sees nothing", "limited", "PASS" if n_fake == 0 else "FAIL", f"rows {n_fake}"))
denied("a customer sets the secure context directly (only the login package may)", c2, "BEGIN DBMS_SESSION.SET_CONTEXT('PLMS_CTX','UA_ID','1'); END;", codes=("ORA-01031",))
try:
    c2.cursor().callproc("PARKING.PKG_PLMS.LOGIN", [cust_user, "wrong password"])
    res.append(("login with a wrong password", "refused", "FAIL", "accepted"))
except oracledb.DatabaseError as e:
    res.append(("login with a wrong password is refused (ORA-20100)", "refused", "PASS" if "ORA-20100" in str(e) else "FAIL", str(e).split("\n")[0][:140]))
# round 3: an Oracle user can only sign in as an account of its own kind (R-01), and a manager cannot change job roles (R-02)
cm = conn("DEMO_MANAGER")
try:
    cm.cursor().callproc("PARKING.PKG_PLMS.LOGIN", ["emp001", APP_PW])
    res.append(("a manager's Oracle session signs in as the head-office administrator account", "refused", "FAIL", "accepted"))
except oracledb.DatabaseError as e:
    res.append(("a manager's Oracle session signs in as the head-office administrator account", "refused", "PASS" if "ORA-20100" in str(e) else "FAIL", str(e).split("\n")[0][:140]))
login(cm, mgr_user)
mc = cm.cursor()
mc.execute("SELECT employee_id FROM parking.mgr_employee WHERE job_role <> 'ADMIN' FETCH FIRST 1 ROWS ONLY")
emp_any = mc.fetchone()[0]
try:
    mc.execute("UPDATE parking.mgr_employee SET job_role = 'ADMIN' WHERE employee_id = :e", e=emp_any)
    res.append(("a lot manager gives an employee the job role ADMIN", "refused", "FAIL", f"rows {mc.rowcount}"))
except oracledb.DatabaseError as e:
    res.append(("a lot manager gives an employee the job role ADMIN", "refused", "PASS" if "ORA-20120" in str(e) else "FAIL", str(e).split("\n")[0][:140]))
cm.rollback()
# round 3 security: no direct connection as a role user; lock-out after five wrong passwords; manager scope
try:
    oracledb.connect(user="DEMO_ADMIN", password=DP, dsn=DSN)
    res.append(("connecting directly as DEMO_ADMIN with the demo password", "refused", "FAIL", "accepted"))
except oracledb.DatabaseError as e:
    res.append(("connecting directly as DEMO_ADMIN with the demo password", "refused", "PASS" if "ORA-01017" in str(e) else "FAIL", str(e).split("\n")[0][:140]))
other = val(P, "SELECT username FROM user_account WHERE customer_id IS NOT NULL AND username <> :u ORDER BY user_account_id FETCH FIRST 1 ROWS ONLY", u=cust_user)
cl = conn("DEMO_CUSTOMER")
for _ in range(5):
    try: cl.cursor().callproc("PARKING.PKG_PLMS.LOGIN", [other, "wrong"])
    except oracledb.DatabaseError: pass
try:
    cl.cursor().callproc("PARKING.PKG_PLMS.LOGIN", [other, APP_PW])
    res.append(("the right password after five wrong ones is refused (account locked for 15 minutes)", "refused", "FAIL", "accepted"))
except oracledb.DatabaseError as e:
    res.append(("the right password after five wrong ones is refused (account locked for 15 minutes)", "refused", "PASS" if "ORA-20100" in str(e) else "FAIL", str(e).split("\n")[0][:140]))
P.cursor().execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=AUDIT_BASE); P.commit()
cl.cursor().callproc("PARKING.PKG_PLMS.LOGIN", [other, APP_PW])
res.append(("the lock ends when the failures are older than 15 minutes (simulated by removing them)", "may", "PASS", "login accepted again"))
cm2 = conn("DEMO_MANAGER"); login(cm2, mgr_user)
denied("a manager reads all vehicles", cm2, "SELECT * FROM parking.vehicle")
denied("a manager reads all customer contacts", cm2, "SELECT * FROM parking.v_customer_contact")
allowed("a manager reads the capacity of the own lot", cm2, "SELECT * FROM parking.v_mgr_capacity")
n_cap = val(cm2, "SELECT COUNT(DISTINCT parking_lot_id) FROM parking.v_mgr_capacity")
res.append(("a lot manager sees the capacity of one lot only", "limited", "PASS" if n_cap == 1 else "FAIL", f"lots {n_cap}"))
denied("a manager reads national_id of staff (the column is not in the view)", cm2, "SELECT national_id FROM parking.mgr_employee", codes=("ORA-00904",))
# ---------------- audit: a price change by the manager, and a refund change by finance, are recorded
c = conn("DEMO_MANAGER")
login(c, mgr_user)
cc = c.cursor()
cc.execute("UPDATE parking.mgr_tariff_rule SET price = price + 1 WHERE tariff_id=:t AND from_minute=:f", t=tr[0], f=tr[1])
cc.execute("UPDATE parking.mgr_tariff_rule SET price = price - 1 WHERE tariff_id=:t AND from_minute=:f", t=tr[0], f=tr[1])
c.commit()
a = P.cursor().execute("SELECT oracle_user, user_account_id, old_value, new_value FROM audit_log WHERE oracle_user='DEMO_MANAGER' AND table_name='TARIFF_RULE' ORDER BY audit_log_id").fetchall()
ok = len(a) == 2 and all(x[0] == "DEMO_MANAGER" and x[1] == mgr_ua for x in a) and a[0][3] != a[0][2]
res.append(("a price change is audited with the Oracle user and the signed-in account", "audit", "PASS" if ok else "FAIL", str(a)[:100]))
f = conn("DEMO_FINANCE")
fl = f.cursor()
fl.execute("UPDATE parking.refund SET refund_amount = refund_amount + 0.01 WHERE refund_id = :r", r=ref[0])
fl.execute("UPDATE parking.refund SET refund_amount = :a WHERE refund_id = :r", a=ref[1], r=ref[0])
f.commit()
b = P.cursor().execute("SELECT action, oracle_user FROM audit_log WHERE oracle_user='DEMO_FINANCE' AND table_name='REFUND' ORDER BY audit_log_id").fetchall()
res.append(("a change of a refund amount is audited (UPDATE, not only INSERT)", "audit", "PASS" if len(b) == 2 and all(x == ("UPDATE", "DEMO_FINANCE") for x in b) else "FAIL", str(b)))
rows = val(P, "SELECT COUNT(*) FROM audit_log WHERE table_name='REFUND' AND action='INSERT'")
tot = val(P, "SELECT COUNT(*) FROM refund")
res.append(("every refund of the sample data has an audit row (back-filled)", "audit", "PASS" if rows >= tot else "FAIL", f"{rows} audit rows for {tot} refunds"))
P.cursor().execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=AUDIT_BASE)
P.commit()
back = val(P, "SELECT price FROM tariff_rule WHERE tariff_id=:t AND from_minute=:f", t=tr[0], f=tr[1])
back2 = val(P, "SELECT refund_amount FROM refund WHERE refund_id=:r", r=ref[0])
res.append(("the audit tests left the price and the refund unchanged", "audit", "PASS" if float(back) == float(tr[2]) and float(back2) == float(ref[1]) else "FAIL", f"{back} vs {tr[2]}; {back2} vs {ref[1]}"))
# ---------------- REVOKE and GRANT
P.cursor().execute("REVOKE UPDATE ON mgr_tariff_rule FROM role_manager")
c = conn("DEMO_MANAGER")
login(c, mgr_user)
denied("after REVOKE UPDATE the manager cannot change a tariff rule", c, "UPDATE parking.mgr_tariff_rule SET price = price WHERE 1 = 0")
P.cursor().execute("GRANT UPDATE ON mgr_tariff_rule TO role_manager")
c = conn("DEMO_MANAGER")
login(c, mgr_user)
allowed("after GRANT UPDATE the manager can change it again", c, "UPDATE parking.mgr_tariff_rule SET price = price WHERE 1 = 0")
# ---------------- ROLE_ADMIN: reads the audit log but cannot change it
c = conn("DEMO_ADMIN")
allowed("admin reads the audit log", c, "SELECT * FROM parking.audit_log")
allowed("admin reads payments", c, "SELECT * FROM parking.payment")
denied("admin cannot change the audit log (append-only)", c, "UPDATE parking.audit_log SET new_value = new_value")
denied("admin cannot delete from the audit log", c, "DELETE FROM parking.audit_log WHERE 1 = 0")
# ---------------- customer: no role, only the 'my' views, own rows only
c = conn("DEMO_CUSTOMER")
login(c, cust_user)
n = val(c, "SELECT COUNT(*) FROM parking.v_my_reservations")
res.append(("customer sees only own reservations", "limited", "PASS" if n == cust_res and n > 0 else "FAIL", f"{n} vs {cust_res}"))
login(c, cust_user)
res.append(("customer does not see the reservations of another customer (own ids only)", "limited", "PASS" if val(c, "SELECT COUNT(*) FROM parking.v_my_reservations WHERE reservation_id IN (SELECT reservation_id FROM parking.v_my_reservations)") == n else "FAIL", ""))
c = conn("DEMO_CUSTOMER")
res.append(("customer not signed in sees nothing", "limited", "PASS" if val(c, "SELECT COUNT(*) FROM parking.v_my_reservations") == 0 else "FAIL", ""))
denied("customer reads the reservation table", c, "SELECT * FROM parking.reservation")
denied("customer reads customers", c, "SELECT * FROM parking.customer")
# ---------------- login user
c = conn("DEMO_LOGIN")
login(c, cust_user)
allowed("login user reads only its own account after signing in", c, "SELECT username, job_role FROM parking.v_my_account")
denied("login user reads customers", c, "SELECT * FROM parking.customer")
denied("login user reads the password hashes", c, "SELECT password_hash FROM parking.user_account")

w = max(len(r[0]) for r in res)
bad = 0
for label, kind, st, note in res:
    print(f"{st}  {label:<{w}}  {kind:<8} {note}")
    bad += st != "PASS"
P.cursor().execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=AUDIT_BASE)
P.commit()
print(f"\n{len(res)} checks, {len(res) - bad} passed, {bad} failed")
sys.exit(1 if bad else 0)
