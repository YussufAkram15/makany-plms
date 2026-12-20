"""Measure the views that KAHRABH rewrote: old definition (from git, commit 5ee7f8f) against the view now in the database.
Reads only (SELECT and EXPLAIN PLAN; its plan_table rows are never committed).  Prints average milliseconds to fetch every row, the optimizer's cost, and whether both return the same rows.
Run:  .venv/bin/python bonus/build/measure_optimizer.py"""
import pathlib, re, subprocess, time, oracledb
ROOT = pathlib.Path(__file__).resolve().parents[4]
env = dict(l.rstrip("\n").split("=", 1) for l in open(ROOT/".env") if "=" in l)
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"]); cur = con.cursor()
old = subprocess.run(["git","show","5ee7f8f:DB_project_handoff/plms/bonus/sql/07_views.sql"],cwd=ROOT,capture_output=True,text=True).stdout
def body(name):
    m = re.search(r"CREATE OR REPLACE VIEW "+name+r"\s+AS[^\n]*\n(.*?);\s*\n", old, re.S|re.I)
    return m.group(1)
def t(sql, n=60):
    cur.execute(sql); cur.fetchall()
    s=time.perf_counter()
    for _ in range(n): cur.execute(sql); cur.fetchall()
    return (time.perf_counter()-s)/n*1000
def cost(sql):
    cur.execute("DELETE FROM plan_table"); cur.execute("EXPLAIN PLAN SET STATEMENT_ID='s' FOR "+sql)
    cur.execute("SELECT cost FROM plan_table WHERE statement_id='s' AND id=0"); return cur.fetchone()[0]
print(f"{'view':28} {'old ms':>8} {'new ms':>8} {'old cost':>9} {'new cost':>9}   rows equal")
for v in ["v_reservation_state","v_allocation_quota","v_ticket_lost","v_device_service","v_violation_status","v_drawer_expected","v_report_revenue_monthly"]:
    ob = "SELECT * FROM (" + body(v) + ")"; nb = f"SELECT * FROM {v}"
    cur.execute(f"SELECT COUNT(*) FROM (({ob}) MINUS ({nb}))"); a=cur.fetchone()[0]
    cur.execute(f"SELECT COUNT(*) FROM (({nb}) MINUS ({ob}))"); b=cur.fetchone()[0]
    cur.execute(f"SELECT (SELECT COUNT(*) FROM ({ob})) - (SELECT COUNT(*) FROM ({nb})) FROM dual"); a += abs(cur.fetchone()[0])      # MINUS compares sets: the row counts must also be equal
    print(f"{v:28} {t(ob):8.2f} {t(nb):8.2f} {cost(ob):9} {cost(nb):9}   {'yes' if a==b==0 else 'NO'}")
# fee function and the kiosk lookup on the new code
s=time.perf_counter()
cur.execute("SELECT COUNT(*), SUM(fn_exit_fee(parking_session_id)) FROM parking_session WHERE ROWNUM <= 100"); cur.fetchone()
print("fn_exit_fee, 100 sessions, new code: %.1f ms (old code not measured: it would need a second copy of the function)" % ((time.perf_counter()-s)*1000))
cur.execute("SELECT REPLACE(UPPER(v.plate_number),' ','') FROM parking_session s JOIN vehicle v ON v.vehicle_id = s.vehicle_id WHERE s.exit_time IS NULL FETCH FIRST 1 ROWS ONLY")
plate = cur.fetchone()[0]          # the plate of a car that is parked now
for name, hint in (("kiosk lookup, both new indexes (plate and open stays)", ""), ("kiosk lookup, both hinted away (full scans)", "/*+ NO_INDEX(v IX_VEHICLE_PLATE_NORM) NO_INDEX(s IX_SESSION_OPEN_VEH) */"),
                   ("kiosk lookup, only the plate index hinted away", "/*+ NO_INDEX(v IX_VEHICLE_PLATE_NORM) */")):
    sql=f"SELECT {hint} s.parking_session_id FROM parking_session s JOIN vehicle v ON v.vehicle_id = CASE WHEN s.exit_time IS NULL THEN s.vehicle_id END WHERE REPLACE(UPPER(v.plate_number),' ','') = '{plate}'"
    print(f"{name}: {t(sql,200):.3f} ms, cost {cost(sql)}")
