"""Bonus gate: the live lot map (bonus/sql/13_lot_map.sql, bonus/gui/plms_lotmap.py).
Checks that the map shows every space once, that its colours agree with the database (fn_space_status and open sessions),
that each role sees only what it should, and that the map is read only.  Writes nothing (sign-ins update last_login_at; the audit rows they cause are removed).
Run:  .venv/bin/python bonus/build/test_lot_map.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gui"))
import oracledb
import plms_db as pdb
DEMO_APP_PASSWORD = "Demo#2026"      # the public sample-account password (documented in the Bonus report)

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
DSN, DP = env["DB_DSN"], env["DEMO_PWD"]
P = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=DSN)
pc = P.cursor()
AUDIT_BASE = pc.execute("SELECT NVL(MAX(audit_log_id),0) FROM audit_log").fetchone()[0]
out = []


def one(sql, **b):
    return pc.execute(sql, b).fetchone()[0]


def check(label, ok, note=""):
    out.append((label, "PASS" if ok else "FAIL", note))


def refused(fn, codes):
    try:
        fn()
        return False, "accepted"
    except oracledb.DatabaseError as e:
        msg = str(e).split("\n")[0]
        return any(c in msg for c in codes), msg[:100]


# ---- the map equals the database
spaces = one("SELECT COUNT(*) FROM parking_space")
check("one map row per space", one("SELECT COUNT(*) FROM v_lot_map") == spaces and one("SELECT COUNT(DISTINCT parking_space_id) FROM v_lot_map") == spaces,
      f"{spaces} spaces")
check("every status is one of the five", one("SELECT COUNT(*) FROM v_lot_map WHERE live_status NOT IN ('AVAILABLE','OCCUPIED','RESERVED','BLOCKED','OUT_OF_SERVICE')") == 0)
check("status equals fn_space_status", one("SELECT COUNT(*) FROM v_lot_map m WHERE m.live_status <> fn_space_status(m.parking_space_id)") == 0)
check("every open session shows its space as occupied",
      one("SELECT COUNT(*) FROM parking_session s JOIN v_lot_map m ON m.parking_space_id = s.parking_space_id WHERE s.exit_time IS NULL AND m.live_status <> 'OCCUPIED'") == 0)
check("open sessions on the map = open sessions in the table",
      one("SELECT COUNT(*) FROM v_lot_map WHERE parking_session_id IS NOT NULL") == one("SELECT COUNT(*) FROM parking_session WHERE exit_time IS NULL"))
check("a plate is shown only for a parked car", one("SELECT COUNT(*) FROM v_lot_map WHERE plate_number IS NOT NULL AND parking_session_id IS NULL") == 0)
check("minutes parked is never negative", one("SELECT COUNT(*) FROM v_lot_map WHERE minutes_parked < 0") == 0)

# ---- who may see it
for ora in ("DEMO_ADMIN", "DEMO_CASHIER", "DEMO_FLOOR"):
    try:
        names, rows = pdb.Db(ora, DP, DSN).view_rows("v_lot_map")
        check(f"{ora} reads the staff map", len(rows) == spaces, f"{len(rows)} rows")
    except Exception as e:
        check(f"{ora} reads the staff map", False, str(e).split("\n")[0][:100])

mgr_user, mgr_lot = pc.execute("""SELECT ua.username, e.parking_lot_id FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id
                                  WHERE e.job_role = 'MANAGER' AND e.parking_lot_id IS NOT NULL AND ua.account_status = 'ACTIVE'
                                  ORDER BY ua.username FETCH FIRST 1 ROW ONLY""").fetchone()
m = pdb.Db("DEMO_MANAGER", DP, DSN)
m.sign_in(mgr_user, DEMO_APP_PASSWORD)
names, rows = m.view_rows("v_mgr_lot_map")
lot_spaces = one("""SELECT COUNT(*) FROM parking_space s JOIN parking_zone z ON z.parking_zone_id = s.parking_zone_id
                    JOIN parking_level lv ON lv.parking_level_id = z.parking_level_id WHERE lv.parking_lot_id = :l""", l=mgr_lot)
lot_col = names.index("parking_lot_id")
check(f"lot manager ({mgr_user}) sees only the own lot", len(rows) == lot_spaces and {r[lot_col] for r in rows} == {mgr_lot}, f"{len(rows)} rows, lot {mgr_lot}")
check("manager map has no plate column", "plate_number" not in names)
ok, note = refused(lambda: m.view_rows("v_lot_map"), ["ORA-00942"])
check("manager cannot read the all-lot staff map", ok, note)

# a second lot manager sees his own lot and nothing of the first one's
second = pc.execute("""SELECT ua.username, e.parking_lot_id FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id
                       WHERE e.job_role = 'MANAGER' AND e.parking_lot_id IS NOT NULL AND e.parking_lot_id <> :l AND ua.account_status = 'ACTIVE'
                       ORDER BY ua.username FETCH FIRST 1 ROW ONLY""", l=mgr_lot).fetchone()
if second:
    m2 = pdb.Db("DEMO_MANAGER", DP, DSN)
    m2.sign_in(second[0], DEMO_APP_PASSWORD)
    n2, r2 = m2.view_rows("v_mgr_lot_map")
    check(f"second lot manager ({second[0]}) sees only the own lot", {r[n2.index("parking_lot_id")] for r in r2} == {second[1]} and len(r2) > 0, f"{len(r2)} rows, lot {second[1]}")

# the head-office manager (no lot) sees every lot; an account of another job role cannot use the manager's Oracle user at all
ho = pc.execute("""SELECT ua.username FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id
                   WHERE e.job_role = 'MANAGER' AND e.parking_lot_id IS NULL AND ua.account_status = 'ACTIVE' ORDER BY ua.username FETCH FIRST 1 ROW ONLY""").fetchone()
check("the sample data has a head-office manager account", ho is not None)
if ho:
    mh = pdb.Db("DEMO_MANAGER", DP, DSN)
    mh.sign_in(ho[0], DEMO_APP_PASSWORD)
    nh, rh = mh.view_rows("v_mgr_lot_map")
    check(f"head-office manager ({ho[0]}) sees every space of every lot", len(rh) == spaces and len({r[nh.index("parking_lot_id")] for r in rh}) == one("SELECT COUNT(*) FROM parking_lot"), f"{len(rh)} rows")
cashier = pc.execute("""SELECT ua.username FROM user_account ua JOIN employee e ON e.employee_id = ua.employee_id
                        WHERE e.job_role = 'CASHIER' AND ua.account_status = 'ACTIVE' ORDER BY ua.username FETCH FIRST 1 ROW ONLY""").fetchone()
if cashier:
    mc = pdb.Db("DEMO_MANAGER", DP, DSN)
    ok, note = refused(lambda: mc.sign_in(cashier[0], DEMO_APP_PASSWORD), ["ORA-20"])
    check("a cashier account cannot sign in through the manager's Oracle user", ok, note)

nobody = pdb.Db("DEMO_MANAGER", DP, DSN)            # not signed in: the scoped view shows nothing
check("manager map is empty without a sign-in", len(nobody.view_rows("v_mgr_lot_map")[1]) == 0)

c = pdb.Db("DEMO_CUSTOMER", DP, DSN)
ok, note = refused(lambda: c.view_rows("v_lot_map"), ["ORA-00942"])
check("customer cannot read the map", ok, note)

# ---- floor staff see the plate of a parked car on the map (ROLE_FLOOR can already read VEHICLE, 08_roles.sql: an attendant helps a customer find the car)
f = pdb.Db("DEMO_FLOOR", DP, DSN)
names_f, rows_f = f.view_rows("v_lot_map")
check("floor staff read the plate of a parked car through the map", "plate_number" in names_f and any(r[names_f.index("plate_number")] for r in rows_f))

# ---- read only
f = pdb.Db("DEMO_FLOOR", DP, DSN)
ok, note = refused(lambda: f.con.cursor().execute("UPDATE parking.v_lot_map SET space_number = space_number WHERE ROWNUM = 1"),
                   ["ORA-01031", "ORA-42399", "ORA-41900", "ORA-01732"])
f.con.rollback()
check("the map cannot be changed", ok, note)
check("both map views are declared WITH READ ONLY", one("SELECT COUNT(*) FROM user_views WHERE view_name IN ('V_LOT_MAP', 'V_MGR_LOT_MAP') AND read_only = 'Y'") == 2)

w = max(len(r[0]) for r in out)
bad = 0
for label, st, note in out:
    print(f"{st}  {label:<{w}}  {note}")
    bad += st != "PASS"
pc.execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=AUDIT_BASE)
P.commit()
print(f"\n{len(out)} checks, {len(out) - bad} passed, {bad} failed")
sys.exit(1 if bad else 0)
