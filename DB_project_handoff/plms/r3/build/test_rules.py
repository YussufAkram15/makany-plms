"""Phase 1 gate, part 2: negative tests.  Each test tries ONE bad change that a rule must reject, and expects the exact Oracle error.
Every change is rolled back, so the data stays as loaded.  Run after the sample data is in:
    .venv/bin/python r3/build/test_rules.py
Exit code 1 if any rule fails to reject its bad row (or a positive control fails)."""
import os, sys, re, oracledb

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
con = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
cur = con.cursor()
results = []


def one(sql, **b):
    cur.execute(sql, b)
    r = cur.fetchone()
    return r[0] if r else None


def expect(label, code, sql, **b):
    """Run a statement that must fail with ORA-<code>."""
    cur.execute("SAVEPOINT t")
    try:
        cur.execute(sql, b)
        res = ("FAIL", "accepted a bad row (no error)")
    except oracledb.DatabaseError as e:
        msg = str(e.args[0].message if e.args else e)
        res = ("PASS", msg.split("\n")[0][:110]) if f"ORA-{int(code):05d}" in msg else ("FAIL", f"wrong error, wanted ORA-{code}: {msg[:110]}")
    cur.execute("ROLLBACK TO t")
    results.append((label, code, *res))


def check(label, ok, note=""):
    results.append((label, "ctl", "PASS" if ok else "FAIL", note))


# neutral rows: a vehicle that never parked (so it is not blacklisted and has no sessions) and a future time (no overlaps)
NV = one("SELECT vehicle_id FROM vehicle WHERE vehicle_id NOT IN (SELECT vehicle_id FROM parking_session) FETCH FIRST 1 ROWS ONLY")
FUT = "TIMESTAMP '2026-12-20 09:00:00'"
FUT2 = "TIMESTAMP '2026-12-20 17:00:00'"

# ---- find real rows to build the bad ones from
res_row = cur.execute("SELECT reservation_id, parking_space_id, start_time, end_time, customer_id, vehicle_id FROM reservation WHERE cancelled_at IS NULL FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R01 overlapping reservation", 20001,
       "INSERT INTO reservation (customer_id, vehicle_id, parking_space_id, start_time, end_time, quoted_price, booked_at) VALUES (:c,:v,:s,:st,:en,10,SYSTIMESTAMP)",
       c=res_row[4], v=res_row[5], s=res_row[1], st=res_row[2], en=res_row[3])
tar = cur.execute("SELECT parking_zone_id FROM tariff WHERE valid_to IS NULL FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R02 overlapping tariff in a zone", 20002, "INSERT INTO tariff (parking_zone_id, tariff_name, valid_from, valid_to, daily_max) VALUES (:z,'x',DATE '2026-06-01',NULL,50)", z=tar[0])
vo = cur.execute("SELECT v.validation_voucher_id, s.parking_session_id FROM validation_voucher v JOIN merchant m ON m.merchant_id=v.merchant_id, parking_session s "
                 "WHERE v.parking_session_id IS NULL AND fn_lot_of_space(s.parking_space_id) <> m.parking_lot_id FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R03 voucher used in another lot", 20003, "UPDATE validation_voucher SET parking_session_id=:s WHERE validation_voucher_id=:v", s=vo[1], v=vo[0])
pay = cur.execute("SELECT payment_id FROM payment FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R04 refund above the amount paid", 20004, "INSERT INTO refund (payment_id, employee_id, refund_amount, reason, refunded_at) VALUES (:p,(SELECT MIN(employee_id) FROM employee),999999,'x',SYSTIMESTAMP)", p=pay[0])
cr = cur.execute("SELECT a.access_credential_id, b.monthly_permit_id FROM access_credential a, monthly_permit b WHERE a.monthly_permit_id <> b.monthly_permit_id FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R05 replacement credential on another permit", 20005,
       "INSERT INTO access_credential (monthly_permit_id, replaces_credential_id, credential_type, serial_number, issued_date, expiry_date) VALUES (:p,:r,'QR','TEST-1',DATE '2026-12-01',DATE '2027-12-01')", p=cr[1], r=cr[0])
perm = cur.execute("SELECT mp.monthly_permit_id, sp.parking_lot_id FROM monthly_permit mp JOIN subscription_plan sp ON sp.subscription_plan_id=mp.subscription_plan_id WHERE mp.permit_status='ACTIVE' FETCH FIRST 1 ROWS ONLY").fetchone()
other_veh = one("SELECT vehicle_id FROM vehicle WHERE vehicle_id NOT IN (SELECT vehicle_id FROM permit_vehicle WHERE monthly_permit_id=:p) FETCH FIRST 1 ROWS ONLY", p=perm[0])
sp_in_lot = one("SELECT parking_space_id FROM parking_space WHERE fn_lot_of_space(parking_space_id)=:l FETCH FIRST 1 ROWS ONLY", l=perm[1])
tar_for = lambda sp: one("SELECT t.tariff_id FROM tariff t JOIN parking_space s ON s.parking_zone_id=t.parking_zone_id WHERE s.parking_space_id=:s AND t.valid_to IS NULL", s=sp)
expect("R06 session under a permit with a vehicle not on it", 20006,
       "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, monthly_permit_id, entry_time) VALUES (:v,:s,:t,:p,TIMESTAMP '2026-12-20 09:00:00')", v=other_veh, s=sp_in_lot, t=tar_for(sp_in_lot), p=perm[0])
rs = cur.execute("SELECT r.reservation_id, r.vehicle_id, s.parking_space_id FROM reservation r, parking_space s WHERE s.parking_space_id <> r.parking_space_id FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R07 reservation session in another space", 20007,
       "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, reservation_id, entry_time) VALUES (:v,:s,:t,:r,TIMESTAMP '2026-12-20 09:00:00')", v=rs[1], s=rs[2], t=tar_for(rs[2]), r=rs[0])
sp2 = one("SELECT parking_space_id FROM parking_space FETCH FIRST 1 ROWS ONLY")
wrong_t = one("SELECT t.tariff_id FROM tariff t, parking_space s WHERE s.parking_space_id=:s AND t.parking_zone_id <> s.parking_zone_id FETCH FIRST 1 ROWS ONLY", s=sp2)
expect("R08 tariff of another zone", 20008, "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time) VALUES ((SELECT MIN(vehicle_id) FROM vehicle WHERE vehicle_id NOT IN (SELECT vehicle_id FROM parking_session)),:s,:t,TIMESTAMP '2026-12-20 09:00:00')", s=sp2, t=wrong_t)
bl = one("SELECT vehicle_id FROM blacklist WHERE lifted_at IS NULL AND vehicle_id IS NOT NULL FETCH FIRST 1 ROWS ONLY")
expect("R09 blacklisted vehicle opens a session", 20009, "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time) VALUES (:v,:s,:t,TIMESTAMP '2026-12-20 09:00:00')", v=bl, s=sp2, t=tar_for(sp2))
corp = cur.execute("SELECT a.corporate_account_id, sp.subscription_plan_id FROM corporate_allocation a JOIN subscription_plan sp ON sp.parking_lot_id=a.parking_lot_id AND sp.plan_name='Monthly Family' WHERE a.overflow_allowed='N' FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R10 corporate permits above the quota", 20010,
       "INSERT INTO monthly_permit (subscription_plan_id, corporate_account_id, start_date, end_date, permit_status) VALUES (:p,:c,DATE '2026-10-01',DATE '2027-06-30','ACTIVE')", p=corp[1], c=corp[0])
al = cur.execute("SELECT corporate_account_id, parking_lot_id FROM corporate_allocation FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R11 overlapping allocation (closed period)", 20011, "INSERT INTO corporate_allocation (corporate_account_id, parking_lot_id, space_quota, monthly_fee, start_date, end_date) VALUES (:c,:l,1,1,DATE '2026-12-01',DATE '2026-12-31')", c=al[0], l=al[1])
# R12: fill a plan beyond max_permits
plan = cur.execute("SELECT subscription_plan_id, max_permits FROM subscription_plan ORDER BY max_permits FETCH FIRST 1 ROWS ONLY").fetchone()
cur.execute("SAVEPOINT t")
try:
    cust = [r[0] for r in cur.execute("SELECT customer_id FROM customer").fetchall()]
    for i in range(plan[1] + 2):
        cur.execute("INSERT INTO monthly_permit (subscription_plan_id, customer_id, start_date, end_date, permit_status) VALUES (:p,:c,DATE '2026-12-01',DATE '2027-12-01','ACTIVE')", p=plan[0], c=cust[i])
    results.append(("R12 plan over max_permits", 20012, "FAIL", "accepted"))
except oracledb.DatabaseError as e:
    m = str(e)
    results.append(("R12 plan over max_permits", 20012, "PASS" if "ORA-20012" in m else "FAIL", m.split("\n")[0][:110]))
cur.execute("ROLLBACK TO t")
pv = cur.execute("SELECT pv.monthly_permit_id FROM permit_vehicle pv JOIN monthly_permit mp ON mp.monthly_permit_id=pv.monthly_permit_id JOIN subscription_plan sp ON sp.subscription_plan_id=mp.subscription_plan_id "
                 "WHERE sp.max_vehicles=1 AND pv.removed_date IS NULL FETCH FIRST 1 ROWS ONLY").fetchone()
spare = one("SELECT MIN(vehicle_id) FROM vehicle WHERE vehicle_id NOT IN (SELECT vehicle_id FROM permit_vehicle WHERE monthly_permit_id=:p)", p=pv[0])
expect("R13 more vehicles than the plan allows", 20013, "INSERT INTO permit_vehicle (monthly_permit_id, vehicle_id, is_primary, added_date) VALUES (:p,:v,'N',DATE '2026-12-10')", p=pv[0], v=spare)
cpn = cur.execute("SELECT coupon_id FROM coupon FETCH FIRST 1 ROWS ONLY").fetchone()
ps = one("SELECT parking_session_id FROM parking_session WHERE parking_session_id NOT IN (SELECT parking_session_id FROM payment WHERE parking_session_id IS NOT NULL) AND exit_time IS NOT NULL AND monthly_permit_id IS NULL FETCH FIRST 1 ROWS ONLY")
expect("R14 expired coupon", 20014, "INSERT INTO payment (parking_session_id, coupon_id, payment_method, base_amount, created_at) VALUES (:s,:c,'CARD',10,TIMESTAMP '2028-01-01 10:00:00')", s=ps, c=cpn[0])
sn = cur.execute("SELECT s.device_id FROM sensor s FETCH FIRST 1 ROWS ONLY").fetchone()
far = one("SELECT parking_space_id FROM parking_space WHERE fn_lot_of_space(parking_space_id) <> (SELECT parking_lot_id FROM device WHERE device_id=:d) FETCH FIRST 1 ROWS ONLY", d=sn[0])
expect("R15 sensor space in another lot", 20015, "UPDATE sensor SET parking_space_id=:s WHERE device_id=:d", s=far, d=sn[0])
expect("R16 camera row for a sensor device", 20016, "INSERT INTO camera (device_id, camera_purpose) VALUES (:d,'CCTV')", d=sn[0])
sn_space = one("SELECT parking_space_id FROM sensor WHERE device_id=:d", d=sn[0])
other_space = one("SELECT parking_space_id FROM parking_space WHERE parking_space_id <> :s FETCH FIRST 1 ROWS ONLY", s=sn_space)
expect("R17 sensor row for a space it does not watch", 20017, "INSERT INTO space_occupancy_log (parking_space_id, device_id, changed_at, new_status) VALUES (:s,:d,SYSTIMESTAMP,'OCCUPIED')", s=other_space, d=sn[0])
cs = cur.execute("SELECT e.device_id, s.parking_session_id FROM ev_charger e, parking_session s WHERE s.parking_space_id <> e.parking_space_id FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R18 charging session at another space's charger", 20018, "INSERT INTO charging_session (parking_session_id, device_id, start_time) VALUES (:s,:d,SYSTIMESTAMP)", s=cs[1], d=cs[0])
# R19 positive control: the cached status follows an occupancy row
free = one("SELECT parking_space_id FROM parking_space WHERE space_status='AVAILABLE' AND parking_space_id NOT IN (SELECT parking_space_id FROM space_occupancy_log WHERE changed_at > SYSTIMESTAMP - 1) FETCH FIRST 1 ROWS ONLY")
cur.execute("SAVEPOINT t")
cur.execute("INSERT INTO space_occupancy_log (parking_space_id, device_id, changed_at, new_status) VALUES (:s,NULL,SYSTIMESTAMP,'OCCUPIED')", s=free)
a = one("SELECT space_status FROM parking_space WHERE parking_space_id=:s", s=free)
cur.execute("INSERT INTO space_occupancy_log (parking_space_id, device_id, changed_at, new_status) VALUES (:s,NULL,SYSTIMESTAMP + INTERVAL '1' SECOND,'AVAILABLE')", s=free)
b = one("SELECT space_status FROM parking_space WHERE parking_space_id=:s", s=free)
cur.execute("ROLLBACK TO t")
check("R19 cached space_status follows the log (OCCUPIED then AVAILABLE)", (a, b) == ("OCCUPIED", "AVAILABLE"), f"got {a}, {b}")
usedtax = one("SELECT tax_id FROM payment WHERE tax_id IS NOT NULL FETCH FIRST 1 ROWS ONLY")
expect("R20 changing a tax row a payment uses", 20020, "UPDATE tax SET tax_rate=tax_rate+1 WHERE tax_id=:t", t=usedtax)
pp = cur.execute("SELECT p.payment_id, t.tax_id FROM payment p JOIN tax t ON 1=1 WHERE p.tax_id IS NOT NULL AND p.tax_id <> t.tax_id AND t.country_id <> (SELECT country_id FROM tax WHERE tax_id=p.tax_id) AND p.parking_session_id IS NOT NULL FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R21 payment with the tax of another country", 20021, "UPDATE payment SET tax_id=:t WHERE payment_id=:p", t=pp[1], p=pp[0])
il = cur.execute("SELECT i.invoice_id, mp.monthly_permit_id FROM invoice i, monthly_permit mp WHERE i.customer_id IS NOT NULL AND (mp.customer_id IS NULL OR mp.customer_id <> i.customer_id) AND mp.corporate_account_id IS NULL FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R22 invoice line for a permit of another holder", 20022, "INSERT INTO invoice_line (invoice_id, line_no, monthly_permit_id, description, line_amount) VALUES (:i,99,:p,'x',1)", i=il[0], p=il[1])
fam = cur.execute("SELECT pv.monthly_permit_id FROM permit_vehicle pv JOIN monthly_permit mp ON mp.monthly_permit_id=pv.monthly_permit_id WHERE pv.removed_date IS NULL AND mp.permit_status='ACTIVE' AND mp.end_date >= DATE '2027-01-01' GROUP BY pv.monthly_permit_id HAVING COUNT(*) >= 2 FETCH FIRST 1 ROWS ONLY").fetchone()
if fam:
    vs = [r[0] for r in cur.execute("SELECT vehicle_id FROM permit_vehicle pv WHERE monthly_permit_id=:p AND removed_date IS NULL", p=fam[0]).fetchall()]
    lot_sp = [r[0] for r in cur.execute("SELECT s.parking_space_id FROM parking_space s JOIN monthly_permit mp ON mp.monthly_permit_id=:p JOIN subscription_plan pl ON pl.subscription_plan_id=mp.subscription_plan_id WHERE fn_lot_of_space(s.parking_space_id)=pl.parking_lot_id AND s.space_status='AVAILABLE' FETCH FIRST 2 ROWS ONLY", p=fam[0]).fetchall()]
    cur.execute("SAVEPOINT t")
    try:
        cur.execute("UPDATE parking_session SET exit_time = entry_time + INTERVAL '1' HOUR WHERE exit_time IS NULL AND (vehicle_id IN (:a,:b) OR monthly_permit_id = :p)", a=vs[0], b=vs[1], p=fam[0])
        cur.execute(f"INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, monthly_permit_id, entry_time, exit_time) VALUES (:v,:s,:t,:p,{FUT},{FUT2})", v=vs[0], s=lot_sp[0], t=tar_for(lot_sp[0]), p=fam[0])
        cur.execute(f"INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, monthly_permit_id, entry_time, exit_time) VALUES (:v,:s,:t,:p,{FUT},{FUT2})", v=vs[1], s=lot_sp[1], t=tar_for(lot_sp[1]), p=fam[0])
        results.append(("R24 two vehicles of one permit inside at once", 20024, "FAIL", "accepted"))
    except oracledb.DatabaseError as e:
        m = str(e)
        results.append(("R24 two vehicles of one permit inside at once", 20024, "PASS" if "ORA-20024" in m else "FAIL", m.split("\n")[0][:110]))
    cur.execute("ROLLBACK TO t")
else:
    results.append(("R24 two vehicles of one permit inside at once", 20024, "FAIL", "no suitable family permit in the data"))

# ---- R25: one vehicle (or one space) cannot have two overlapping sessions
ex = cur.execute("SELECT vehicle_id, parking_space_id, entry_time, exit_time FROM parking_session WHERE exit_time IS NOT NULL AND monthly_permit_id IS NULL FETCH FIRST 1 ROWS ONLY").fetchone()
sp_other = one("SELECT parking_space_id FROM parking_space WHERE parking_space_id <> :s FETCH FIRST 1 ROWS ONLY", s=ex[1])
vh_other = one("SELECT vehicle_id FROM vehicle WHERE vehicle_id NOT IN (SELECT vehicle_id FROM parking_session) FETCH FIRST 1 ROWS ONLY")
expect("R25 same vehicle, overlapping session in another space", 20025, "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time, exit_time) VALUES (:v,:s,:t,:en,:ex)", v=ex[0], s=sp_other, t=tar_for(sp_other), en=ex[2], ex=ex[3])
expect("R25 same space, overlapping session by another vehicle", 20025, "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time, exit_time) VALUES (:v,:s,:t,:en,:ex)", v=vh_other, s=ex[1], t=tar_for(ex[1]), en=ex[2], ex=ex[3])

# ---- reviewer findings P-02, P-03, P-04, P-10, P-11, P-12, P-13, P-14: bad changes refused, legal ones accepted
dead = cur.execute("SELECT mp.monthly_permit_id, pv.vehicle_id FROM monthly_permit mp JOIN permit_vehicle pv ON pv.monthly_permit_id=mp.monthly_permit_id WHERE mp.permit_status='CANCELLED' FETCH FIRST 1 ROWS ONLY").fetchone()
sp_dead = one("SELECT s.parking_space_id FROM parking_space s JOIN monthly_permit mp ON mp.monthly_permit_id=:p JOIN subscription_plan pl ON pl.subscription_plan_id=mp.subscription_plan_id WHERE fn_lot_of_space(s.parking_space_id)=pl.parking_lot_id FETCH FIRST 1 ROWS ONLY", p=dead[0])
expect("R06 session under a CANCELLED permit (P-02)", 20006, f"INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, monthly_permit_id, entry_time) VALUES (:v,:s,:t,:p,{FUT})", v=dead[1], s=sp_dead, t=tar_for(sp_dead), p=dead[0])
cr = cur.execute("SELECT reservation_id, vehicle_id, parking_space_id, start_time FROM reservation WHERE cancelled_at IS NOT NULL FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R07 session on a cancelled reservation (P-12)", 20007, "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, reservation_id, entry_time) VALUES (:v,:s,:t,:r,:en)", v=cr[1], s=cr[2], t=tar_for(cr[2]), r=cr[0], en=cr[3])
dp = one("SELECT payment_id FROM payment WHERE cash_drawer_session_id IS NOT NULL FETCH FIRST 1 ROWS ONLY")
expect("R21 a cash-drawer payment that is not cash (P-11)", 20021, "UPDATE payment SET payment_method='CARD' WHERE payment_id=:p", p=dp)
fut = cur.execute("SELECT r.reservation_id, r.parking_space_id FROM reservation r WHERE r.cancelled_at IS NULL ORDER BY r.start_time DESC FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R19 a block over a reservation (P-13)", 20019, "INSERT INTO space_block (parking_space_id, block_reason, start_time, end_time) SELECT parking_space_id,'EVENT',start_time,end_time FROM reservation WHERE reservation_id=:r", r=fut[0])
used = one("SELECT r.reservation_id FROM reservation r JOIN parking_session s ON s.reservation_id=r.reservation_id FETCH FIRST 1 ROWS ONLY")
other_sp = one("SELECT parking_space_id FROM parking_space WHERE parking_space_id <> (SELECT parking_space_id FROM reservation WHERE reservation_id=:r) FETCH FIRST 1 ROWS ONLY", r=used)
expect("R07 parent side: move a reservation that a session used (P-14)", 20007, "UPDATE reservation SET parking_space_id=:s WHERE reservation_id=:r", s=other_sp, r=used)
tw = one("SELECT t.tariff_id FROM tariff t JOIN parking_session s ON s.tariff_id=t.tariff_id FETCH FIRST 1 ROWS ONLY")
expect("R08 parent side: tariff validity moved past existing sessions (P-14)", 20008, "UPDATE tariff SET valid_from = DATE '2026-12-18' WHERE tariff_id=:t", t=tw)
# legal changes must be ACCEPTED
oneveh = cur.execute("SELECT pv.permit_vehicle_id, pv.monthly_permit_id FROM permit_vehicle pv JOIN monthly_permit mp ON mp.monthly_permit_id=pv.monthly_permit_id JOIN subscription_plan sp ON sp.subscription_plan_id=mp.subscription_plan_id WHERE sp.max_vehicles=1 AND pv.removed_date IS NULL AND mp.permit_status='ACTIVE' FETCH FIRST 1 ROWS ONLY").fetchone()
newv = one("SELECT MIN(vehicle_id) FROM vehicle WHERE vehicle_id NOT IN (SELECT vehicle_id FROM permit_vehicle WHERE removed_date IS NULL) AND vehicle_id NOT IN (SELECT vehicle_id FROM parking_session)")
cur.execute("SAVEPOINT t")
try:
    cur.execute("UPDATE permit_vehicle SET removed_date = TRUNC(SYSDATE) WHERE permit_vehicle_id=:p", p=oneveh[0])
    cur.execute("INSERT INTO permit_vehicle (monthly_permit_id, vehicle_id, is_primary, added_date) VALUES (:m,:v,'Y',TRUNC(SYSDATE))", m=oneveh[1], v=newv)
    check("R13 legal swap of the vehicle on a one-vehicle permit is accepted (P-04)", True)
except oracledb.DatabaseError as e:
    check("R13 legal swap of the vehicle on a one-vehicle permit is accepted (P-04)", False, str(e)[:120])
cur.execute("ROLLBACK TO t")
bl = cur.execute("SELECT vehicle_id, added_at FROM blacklist WHERE vehicle_id IS NOT NULL AND lifted_at IS NULL FETCH FIRST 1 ROWS ONLY").fetchone()
sp_old = one("SELECT parking_space_id FROM parking_space FETCH FIRST 1 ROWS ONLY")
cur.execute("SAVEPOINT t")
try:
    cur.execute("INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time, exit_time) VALUES (:v,:s,:t,TIMESTAMP '2026-02-01 10:00:00',TIMESTAMP '2026-02-01 12:00:00')", v=bl[0], s=sp_old, t=tar_for(sp_old))
    check("R09 back-filled session from before the blacklist entry is accepted (P-03)", True)
except oracledb.DatabaseError as e:
    check("R09 back-filled session from before the blacklist entry is accepted (P-03)", False, str(e)[:120])
cur.execute("ROLLBACK TO t")
free_sp = one("SELECT parking_space_id FROM parking_space WHERE space_status='AVAILABLE' AND parking_space_id NOT IN (SELECT parking_space_id FROM maintenance_task WHERE parking_space_id IS NOT NULL) FETCH FIRST 1 ROWS ONLY")
cur.execute("SAVEPOINT t")
cur.execute("INSERT INTO maintenance_task (parking_space_id, description, priority, reported_at) VALUES (:s,'test','LOW',SYSTIMESTAMP)", s=free_sp)
st1 = one("SELECT space_status FROM parking_space WHERE parking_space_id=:s", s=free_sp)
cur.execute("UPDATE maintenance_task SET task_status='DONE' WHERE parking_space_id=:s", s=free_sp)
st2 = one("SELECT space_status FROM parking_space WHERE parking_space_id=:s", s=free_sp)
cur.execute("ROLLBACK TO t")
check("R19 an open maintenance task makes the space OUT_OF_SERVICE, and DONE releases it (P-13)", (st1, st2) == ("OUT_OF_SERVICE", "AVAILABLE"), f"got {st1}, {st2}")
# ---- constraints that are not triggers
expect("arc CHECK: payment paying two things", 2290, "INSERT INTO payment (parking_session_id, reservation_id, payment_method, base_amount, created_at) VALUES (:s,:r,'CASH',1,SYSTIMESTAMP)", s=ps, r=res_row[0])
expect("UNIQUE: duplicate plate in a country", 1, "INSERT INTO vehicle (vehicle_model_id, country_id, plate_number) SELECT vehicle_model_id, country_id, plate_number FROM vehicle FETCH FIRST 1 ROWS ONLY")
expect("FOREIGN KEY: session for a missing vehicle", 2291, "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time) VALUES (-1,:s,:t,SYSTIMESTAMP)", s=sp2, t=tar_for(sp2))
expect("CHECK: exit before entry", 2290, "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time, exit_time) VALUES (:nv,:s,:t,TIMESTAMP '2026-12-20 10:00:00',TIMESTAMP '2026-12-20 09:00:00')", nv=NV, s=sp2, t=tar_for(sp2))
dup_appr = one("SELECT payment_id FROM payment_transaction WHERE txn_status='APPROVED' FETCH FIRST 1 ROWS ONLY")
expect("unique index: second APPROVED attempt for a payment", 1, "INSERT INTO payment_transaction (payment_id, attempt_time, txn_status, amount) VALUES (:p,SYSTIMESTAMP,'APPROVED',5)", p=dup_appr)
prim = one("SELECT monthly_permit_id FROM permit_vehicle WHERE removed_date IS NULL GROUP BY monthly_permit_id HAVING COUNT(*) >= 2 FETCH FIRST 1 ROWS ONLY")
expect("unique index: second primary vehicle on a permit", 1, "UPDATE permit_vehicle SET is_primary='Y' WHERE monthly_permit_id=:p AND is_primary='N' AND removed_date IS NULL", p=prim)
# ---- review round 2 (Q-30, Q-31, Q-32): status follows open sessions, a walk-in cannot take a paid booking, entry window of a reservation
nvv = one("SELECT vehicle_id FROM vehicle WHERE vehicle_id NOT IN (SELECT vehicle_id FROM parking_session) FETCH FIRST 1 ROWS ONLY")
sp_free = one("SELECT parking_space_id FROM parking_space WHERE space_status='AVAILABLE' AND parking_space_id NOT IN (SELECT parking_space_id FROM reservation) FETCH FIRST 1 ROWS ONLY")
cur.execute("SAVEPOINT t")
cur.execute("INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time) VALUES (:v,:s,:t,SYSTIMESTAMP - INTERVAL '5' MINUTE)", v=nvv, s=sp_free, t=tar_for(sp_free))
o1 = one("SELECT space_status FROM parking_space WHERE parking_space_id=:s", s=sp_free)
cur.execute("UPDATE parking_session SET exit_time = SYSTIMESTAMP - INTERVAL '1' MINUTE WHERE vehicle_id=:v AND exit_time IS NULL", v=nvv)
o2 = one("SELECT space_status FROM parking_space WHERE parking_space_id=:s", s=sp_free)
cur.execute("ROLLBACK TO t")
check("R19 an open session makes the space OCCUPIED without any occupancy-log row, closing it releases it (Q-30)", (o1, o2) == ("OCCUPIED", "AVAILABLE"), f"got {o1}, {o2}")
paid = cur.execute("SELECT r.reservation_id, r.parking_space_id, r.start_time, r.end_time FROM reservation r WHERE r.cancelled_at IS NULL AND NOT EXISTS (SELECT 1 FROM parking_session s WHERE s.parking_space_id=r.parking_space_id AND s.entry_time < r.end_time + INTERVAL '2' HOUR AND NVL(s.exit_time, SYSTIMESTAMP) > r.start_time) AND EXISTS (SELECT 1 FROM payment p JOIN payment_transaction t ON t.payment_id=p.payment_id WHERE p.reservation_id=r.reservation_id AND t.txn_status='APPROVED') ORDER BY r.reservation_id FETCH FIRST 1 ROWS ONLY").fetchone()
expect("R25 a walk-in session inside a paid reservation window (Q-31)", 20025, "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time, exit_time) VALUES (:v,:s,:t,:a + INTERVAL '10' MINUTE,:a + INTERVAL '1' HOUR)", v=nvv, s=paid[1], t=tar_for(paid[1]), a=paid[2])
expect("R07 entry later than 30 minutes after the booked start (Q-32)", 20007, "INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, reservation_id, entry_time) SELECT vehicle_id, parking_space_id, :t, reservation_id, start_time + INTERVAL '45' MINUTE FROM reservation WHERE reservation_id=:r", t=tar_for(paid[1]), r=paid[0])
# ---- R14 companion: approving a declined payment may not push a coupon over max_uses (review D-03)
cp = cur.execute("SELECT coupon_id FROM coupon ORDER BY coupon_id FETCH FIRST 1 ROWS ONLY").fetchone()[0]
n_ap = one("SELECT COUNT(*) FROM payment p WHERE p.coupon_id=:c AND EXISTS (SELECT 1 FROM payment_transaction t WHERE t.payment_id=p.payment_id AND t.txn_status='APPROVED')", c=cp)
two = [r[0] for r in cur.execute("SELECT s.parking_session_id FROM parking_session s WHERE s.exit_time IS NULL AND s.monthly_permit_id IS NULL AND s.reservation_id IS NULL AND NOT EXISTS (SELECT 1 FROM payment p WHERE p.parking_session_id=s.parking_session_id) ORDER BY 1 FETCH FIRST 2 ROWS ONLY").fetchall()]
cur.execute("SAVEPOINT t")
cur.execute("UPDATE coupon SET max_uses = :m WHERE coupon_id = :c", m=n_ap + 1, c=cp)
pids = []
for sid in two:
    o = cur.var(int)
    cur.execute("INSERT INTO payment (parking_session_id, coupon_id, payment_method, base_amount, discount_value, tax_amount, created_at) VALUES (:s,:c,'CARD',10,1,1,SYSTIMESTAMP) RETURNING payment_id INTO :o", s=sid, c=cp, o=o)
    pids.append(o.getvalue()[0])
    if len(pids) == 1:
        cur.execute("INSERT INTO payment_transaction (payment_id, attempt_time, txn_status, amount, gateway_ref) VALUES (:p, SYSTIMESTAMP, 'DECLINED', 10, 'T1')", p=pids[0])
expect("R14 a declined payment approved later cannot exceed the coupon's max_uses", 20014, "UPDATE payment_transaction SET txn_status = 'APPROVED', decline_reason = NULL WHERE payment_id = :p", p=pids[0])
cur.execute("ROLLBACK TO t")

# ---- R26 / R27: overlapping price bands and peak periods
expect("R26 a price band that overlaps another band of the same tariff", 20026, "INSERT INTO tariff_rule (tariff_id, from_minute, to_minute, price) VALUES (1, 30, 90, 10)")
expect("R26 moving a band over the next one", 20026, "UPDATE tariff_rule SET to_minute = 120 WHERE tariff_id = 1 AND from_minute = 0")
expect("R27 a peak period that overlaps another one on the same weekday", 20027, "INSERT INTO peak_period (tariff_id, weekday, start_minute, end_minute, surcharge_pct) VALUES (1, 7, 480, 540, 5)")
cur.execute("SAVEPOINT t")
try:
    cur.execute("INSERT INTO peak_period (tariff_id, weekday, start_minute, end_minute, surcharge_pct) VALUES (1, 7, 600, 660, 5)")      # touches the 7:00-10:00 peak at 10:00: allowed
    check("R27 a peak period that only touches another one is accepted", True)
except oracledb.DatabaseError as e:
    check("R27 a peak period that only touches another one is accepted", False, str(e)[:100])
cur.execute("ROLLBACK TO t")
# round 3 (R-04, R-05, R-06): good data must be accepted
op = cur.execute("SELECT s.parking_session_id, s.parking_space_id FROM parking_session s WHERE s.exit_time IS NULL AND NOT EXISTS (SELECT 1 FROM parking_session x WHERE x.parking_space_id=s.parking_space_id AND x.exit_time IS NULL AND x.parking_session_id<>s.parking_session_id) FETCH FIRST 1 ROWS ONLY").fetchone()
cur.execute("SAVEPOINT t")
cur.execute("UPDATE parking_session SET exit_time = SYSTIMESTAMP WHERE parking_session_id=:i", i=op[0])
c1 = one("SELECT space_status FROM parking_space WHERE parking_space_id=:s", s=op[1])
cur.execute("ROLLBACK TO t")
check("R19 closing a real open session (the log says OCCUPIED) frees its space (round 3, R-04)", c1 != "OCCUPIED", f"got {c1}")
cur.execute("SAVEPOINT t")
try:
    cur.execute("INSERT INTO parking_session (vehicle_id, parking_space_id, tariff_id, entry_time, exit_time) VALUES (:v,:s,:t,:a + INTERVAL '45' MINUTE,:a + INTERVAL '1' HOUR + INTERVAL '30' MINUTE)", v=nvv, s=paid[1], t=tar_for(paid[1]), a=paid[2])
    check("R25 a walk-in 45 minutes after the start of an unused booking is accepted (BR-16, round 3, R-05)", True)
except oracledb.DatabaseError as e:
    check("R25 a walk-in 45 minutes after the start of an unused booking is accepted (BR-16, round 3, R-05)", False, str(e)[:120])
cur.execute("ROLLBACK TO t")
cur.execute("SAVEPOINT t")
try:
    mp = cur.execute("SELECT mp.monthly_permit_id, pv.vehicle_id, mp.end_date FROM monthly_permit mp JOIN permit_vehicle pv ON pv.monthly_permit_id=mp.monthly_permit_id AND pv.removed_date IS NULL WHERE mp.permit_status='ACTIVE' AND mp.customer_id IS NOT NULL FETCH FIRST 1 ROWS ONLY").fetchone()
    cur.execute("UPDATE subscription_plan SET max_permits = max_permits + 5 WHERE subscription_plan_id = (SELECT subscription_plan_id FROM monthly_permit WHERE monthly_permit_id=:p)", p=mp[0])   # room in the plan, so only R13 is tested
    cur.execute("INSERT INTO monthly_permit (subscription_plan_id, customer_id, start_date, end_date, permit_status) SELECT subscription_plan_id, customer_id, end_date + 1, end_date + 31, 'ACTIVE' FROM monthly_permit WHERE monthly_permit_id=:p", p=mp[0])
    cur.execute("INSERT INTO permit_vehicle (monthly_permit_id, vehicle_id, is_primary, added_date) VALUES ((SELECT MAX(monthly_permit_id) FROM monthly_permit), :v, 'Y', :d)", v=mp[1], d=mp[2] + __import__('datetime').timedelta(days=1))
    check("R13 the same vehicle may be put on a renewal permit that starts after the old one ends (round 3, R-06)", True)
except oracledb.DatabaseError as e:
    check("R13 the same vehicle may be put on a renewal permit that starts after the old one ends (round 3, R-06)", False, str(e)[:140])
cur.execute("ROLLBACK TO t")
con.rollback()

w = max(len(r[0]) for r in results)
fails = 0
for label, code, st, note in results:
    print(f"{st}  {label:<{w}}  ORA-{code if code != 'ctl' else '-----'}  {note}")
    fails += st != "PASS"
print(f"\n{len(results)} tests, {len(results) - fails} passed, {fails} failed")
sys.exit(1 if fails else 0)
