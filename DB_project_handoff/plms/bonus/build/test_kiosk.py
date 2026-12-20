"""Gate: the pay-on-foot kiosk.  Connects as DEMO_KIOSK (through DEMO_LOGIN, no sign-in), quotes and pays for a real open session, then restores everything.
Checks: the quote equals FN_EXIT_FEE, the payment and its approved transaction are recorded against the kiosk, the session is closed and the space freed,
a second payment is refused, bad input gets plain messages, a kiosk of another lot is refused, a rising fee is refused, and the kiosk can read nothing else.
Run:  .venv/bin/python bonus/build/test_kiosk.py"""
import os, sys, threading
import oracledb

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
DSN, DP = env["DB_DSN"], env["DEMO_PWD"]
P = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=DSN)
K = oracledb.connect(user="KIOSK_GATE[DEMO_KIOSK]", password=env["KIOSK_PWD"], dsn=DSN)     # the kiosk has its own gateway user and password
pc, kc = P.cursor(), K.cursor()
res = []


def check(label, ok, note=""):
    res.append((label, "PASS" if ok else "FAIL", note))


def val(sql, **b):
    pc.execute(sql, b)
    r = pc.fetchone()
    return r[0] if r else None


def quote(plate):
    out = [kc.var(str), kc.var(oracledb.DB_TYPE_TIMESTAMP), kc.var(oracledb.NUMBER), kc.var(str),
           kc.var(oracledb.NUMBER), kc.var(str), kc.var(oracledb.NUMBER), kc.var(oracledb.NUMBER), kc.var(oracledb.NUMBER)]
    kc.callproc("PARKING.PKG_KIOSK.QUOTE", [plate] + out)
    return [o.getvalue() for o in out]


def pay(plate, kiosk, method, expected):
    pid, tot = kc.var(oracledb.NUMBER), kc.var(oracledb.NUMBER)
    kc.callproc("PARKING.PKG_KIOSK.PAY", [plate, kiosk, method, expected, pid, tot])
    return pid.getvalue(), tot.getvalue()


def refused(label, fn, code):
    try:
        fn()
        check(label, False, "accepted")
    except oracledb.DatabaseError as e:
        check(label, f"ORA-{code}" in str(e), str(e).split("\n")[0][:90])


race_sid = None
base_audit = val("SELECT NVL(MAX(audit_log_id),0) FROM audit_log")
base_log = val("SELECT NVL(MAX(space_occupancy_log_id),0) FROM space_occupancy_log")
# a real open walk-in session (no permit, no reservation) that owes something
row = pc.execute("""SELECT s.parking_session_id, v.plate_number, s.parking_space_id, fn_lot_of_space(s.parking_space_id)
                    FROM parking_session s JOIN vehicle v ON v.vehicle_id = s.vehicle_id
                    WHERE s.exit_time IS NULL AND s.monthly_permit_id IS NULL AND s.reservation_id IS NULL
                      AND fn_exit_fee(s.parking_session_id) > 0 ORDER BY s.parking_session_id FETCH FIRST 1 ROWS ONLY""").fetchone()
sid, plate, space, lot = row
kiosk = val("SELECT kiosk_id FROM v_kiosks WHERE accepts_cash='Y' AND accepts_card='Y' AND lot_name=(SELECT lot_name FROM parking_lot WHERE parking_lot_id=:l)", l=lot)
other = val("SELECT kiosk_id FROM v_kiosks WHERE lot_name<>(SELECT lot_name FROM parking_lot WHERE parking_lot_id=:l) FETCH FIRST 1 ROWS ONLY", l=lot)
try:
    q = quote(plate.lower().replace(" ", ""))             # lower case and no space: still found
    lotname, entry, mins, cur, fee, tname, trate, tax, total = q
    exp_fee = float(val("SELECT fn_exit_fee(:s, fn_session_now(:s)) FROM dual", s=sid))
    check("the quote finds the car by plate (case and spaces ignored) and names its lot", lotname == val("SELECT lot_name FROM parking_lot WHERE parking_lot_id=:l", l=lot), lotname)
    check("the quoted fee equals FN_EXIT_FEE (to the cent, the clock moves seconds)", abs(float(fee) - exp_fee) < 0.011, f"{fee} vs {exp_fee}")
    check("the quote adds the tax of the country (VAT)", abs(float(tax) - round(float(fee) * float(trate) / 100, 2)) < 0.006 and abs(float(total) - (float(fee) + float(tax))) < 0.006, f"{fee} + {tax} = {total} {cur}")
    kc.execute("ALTER SESSION SET TIME_ZONE = '-12:00'")                    # the caller cannot change the clock the kiosk uses (review G-01)
    q_tz = quote(plate)
    kc.execute("ALTER SESSION SET TIME_ZONE = '+02:00'")
    check("the quote does not depend on the caller's session time zone", abs(float(q_tz[4]) - float(fee)) < 0.011 and q_tz[2] == mins or abs(float(q_tz[4]) - float(fee)) < 0.011, f"{q_tz[4]} vs {fee}")
    refused("an unknown plate gets a plain message", lambda: quote("ZZZ 0000"), "20130")
    refused("an empty plate gets a plain message", lambda: quote(" "), "20130")
    refused("a plate that is far too long gets a plain message", lambda: quote("X" * 500), "20130")
    refused("a kiosk that does not exist is refused with its own message", lambda: pay(plate, 999999, "CARD", total), "20132")
    refused("no kiosk at all is refused", lambda: pay(plate, None, "CARD", total), "20132")
    refused("no payment method is refused with the right message", lambda: pay(plate, kiosk, None, total), "20132")
    refused("a kiosk of another lot is refused", lambda: pay(plate, other, "CARD", total), "20132")
    refused("a payment method that does not exist is refused", lambda: pay(plate, kiosk, "BITCOIN", total), "20132")
    refused("a fee that went up since the quote is refused", lambda: pay(plate, kiosk, "CARD", float(total) - 5), "20131")
    check("nothing was recorded by the refused attempts", val("SELECT COUNT(*) FROM payment WHERE parking_session_id=:s", s=sid) == 0)
    pid, paid = pay(plate, kiosk, "CARD", total)
    p = pc.execute("SELECT device_id, payment_method, base_amount, discount_value, tax_amount FROM payment WHERE payment_id=:p", p=pid).fetchone()
    t = pc.execute("SELECT txn_status, amount FROM payment_transaction WHERE payment_id=:p", p=pid).fetchone()
    ex = val("SELECT exit_time FROM parking_session WHERE parking_session_id=:s", s=sid)
    st = val("SELECT space_status FROM parking_space WHERE parking_space_id=:s", s=space)
    check("the payment is recorded against the kiosk with its approved transaction", p[0] == kiosk and p[1] == "CARD" and t[0] == "APPROVED" and abs(float(t[1]) - float(paid)) < 0.006, f"{p} {t}")
    check("the session is closed", ex is not None)
    check("the space is not occupied any more", st != "OCCUPIED", st)
    refused("paying again for the same plate is refused (no open session)", lambda: pay(plate, kiosk, "CARD", total), "20130")
    try:
        pay(plate, kiosk, "CARD", total)
        check("a car that has just left or paid gets that message, not 'no car here'", False, "accepted")
    except oracledb.DatabaseError as e:
        check("a car that has just left or paid gets that message, not 'no car here'", "just been paid or has left" in str(e), str(e).split("\n")[0][:90])
    refused("a plate that never parked here still gets 'no car with this plate'", lambda: quote("ZZZ 0000"), "20130")
    try:
        quote("ZZZ 0000")
        check("... with the plain no-car message", False, "accepted")
    except oracledb.DatabaseError as e:
        check("... with the plain no-car message", "No car with this plate" in str(e))
    # a stay that owes nothing (a permit) just leaves, and no payment is written
    prow = pc.execute("""SELECT v.plate_number, s.parking_session_id FROM parking_session s JOIN vehicle v ON v.vehicle_id=s.vehicle_id
                         WHERE s.exit_time IS NULL AND s.monthly_permit_id IS NOT NULL FETCH FIRST 1 ROWS ONLY""").fetchone()
    if prow:
        plot = val("SELECT fn_lot_of_space(parking_space_id) FROM parking_session WHERE parking_session_id=:s", s=prow[1])
        pk = val("SELECT kiosk_id FROM v_kiosks WHERE lot_name=(SELECT lot_name FROM parking_lot WHERE parking_lot_id=:l)", l=plot)
        refused("a stay that owes nothing is also checked: no kiosk, or another lot's kiosk, is refused", lambda: pay(prow[0], None, "CARD", 0), "20132")
        refused("a zero-fee stay cannot be closed at the kiosk of another lot", lambda: pay(prow[0], other if other != pk else kiosk, "CARD", 0), "20132")
        pid2, tot2 = pay(prow[0], pk, "CARD", 0)
        check("a stay covered by a permit leaves without any payment", pid2 is None and float(tot2) == 0 and val("SELECT exit_time FROM parking_session WHERE parking_session_id=:s", s=prow[1]) is not None)
    # the kiosk can read nothing else
    for what, sql in (("payments", "SELECT * FROM parking.payment"), ("vehicles", "SELECT * FROM parking.vehicle"), ("customers", "SELECT * FROM parking.customer"),
                      ("sessions", "SELECT * FROM parking.parking_session"), ("accounts", "SELECT * FROM parking.user_account")):
        try:
            kc.execute(sql)
            check(f"the kiosk reads {what}", False, "allowed")
        except oracledb.DatabaseError as e:
            check(f"the kiosk cannot read {what}", "ORA-00942" in str(e), "ORA-00942")
    try:
        kc.execute("UPDATE parking.parking_session SET exit_time = NULL")
        check("the kiosk cannot change sessions directly", False, "allowed")
    except oracledb.DatabaseError as e:
        check("the kiosk cannot change sessions directly", "ORA-00942" in str(e) or "ORA-01031" in str(e))
    # two kiosks pay for the same plate at the same moment: one payment, the other is refused after waiting for the lock
    rr = pc.execute("""SELECT s.parking_session_id, v.plate_number, fn_lot_of_space(s.parking_space_id) FROM parking_session s JOIN vehicle v ON v.vehicle_id = s.vehicle_id
                       WHERE s.exit_time IS NULL AND s.monthly_permit_id IS NULL AND s.reservation_id IS NULL AND s.parking_session_id <> :a
                         AND NOT EXISTS (SELECT 1 FROM payment p WHERE p.parking_session_id = s.parking_session_id) AND fn_exit_fee(s.parking_session_id) > 0
                       ORDER BY s.parking_session_id FETCH FIRST 1 ROWS ONLY""", a=sid).fetchone()
    if rr:
        race_sid = rr[0]
        rk = val("SELECT kiosk_id FROM v_kiosks WHERE accepts_card='Y' AND lot_name=(SELECT lot_name FROM parking_lot WHERE parking_lot_id=:l) FETCH FIRST 1 ROWS ONLY", l=rr[2])
        rtotal = float(quote(rr[1])[8]) + 50
        K2 = oracledb.connect(user="KIOSK_GATE[DEMO_KIOSK]", password=env["KIOSK_PWD"], dsn=DSN)
        outcome, gate = {}, threading.Barrier(2)

        def racer(name, con):
            c = con.cursor()
            pid_, tot_ = c.var(oracledb.NUMBER), c.var(oracledb.NUMBER)
            gate.wait()
            try:
                c.callproc("PARKING.PKG_KIOSK.PAY", [rr[1], rk, "CARD", rtotal, pid_, tot_])
                outcome[name] = "paid"
            except oracledb.DatabaseError as e:
                outcome[name] = str(e).split("\n")[0][:100]
            except Exception as e:                      # a thread must always leave a result, or the check below fails
                outcome[name] = "crashed: " + repr(e)[:80]

        ths = [threading.Thread(target=racer, args=("kiosk A", K)), threading.Thread(target=racer, args=("kiosk B", K2))]
        [x.start() for x in ths]
        [x.join() for x in ths]
        K2.close()
        n_pay = val("SELECT COUNT(*) FROM payment WHERE parking_session_id = :s", s=race_sid)
        check("two kiosks paying for one plate at the same moment: exactly one payment is written, one kiosk is told it paid", n_pay == 1 and len(outcome) == 2 and list(outcome.values()).count("paid") == 1, f"{n_pay} payment(s); {outcome}")
        check("... and the other kiosk gets a plain message (ORA-20130), not a raw Oracle error", len(outcome) == 2 and all(v == "paid" or "ORA-20130" in v for v in outcome.values()), str(outcome))
    else:
        check("two kiosks paying for one plate at the same moment (needs a second open walk-in stay that owes a fee)", False, "no such stay in the data")
    # a stay that the cashier already took payment for is not charged again (the cashier writes the payment, the driver then types the plate)
    o2 = pc.execute("SELECT s.parking_session_id, v.plate_number FROM parking_session s JOIN vehicle v ON v.vehicle_id=s.vehicle_id WHERE s.exit_time IS NULL AND s.parking_session_id <> :a AND s.monthly_permit_id IS NULL AND s.reservation_id IS NULL AND fn_exit_fee(s.parking_session_id) > 0 FETCH FIRST 1 ROWS ONLY", a=sid).fetchone()
    cashier_session = o2[0]
    pc.execute("INSERT INTO payment (parking_session_id, payment_method, base_amount, discount_value, tax_amount, created_at) VALUES (:s, 'CASH', 10, 0, 1.4, fn_now)", s=cashier_session)
    P.commit()                                                              # the kiosk is another connection: it sees only committed rows
    try:
        refused("a stay already paid at the cashier is not paid again at the kiosk", lambda: quote(o2[1]), "20133")
    finally:
        pc.execute("DELETE FROM payment WHERE parking_session_id = :s", s=cashier_session)
        P.commit()
    # the kiosk's own gateway opens the kiosk user and nothing else; the staff gateway no longer opens the kiosk
    for who, gate in (("another role user (DEMO_ADMIN)", "KIOSK_GATE[DEMO_ADMIN]"), ("the kiosk through the staff gateway DEMO_LOGIN", "DEMO_LOGIN[DEMO_KIOSK]")):
        try:
            oracledb.connect(user=gate, password=env["KIOSK_PWD"] if gate.startswith("KIOSK") else DP, dsn=DSN)
            check(f"the kiosk credential cannot open {who}", False, "connected")
        except oracledb.DatabaseError as e:
            check(f"the kiosk credential cannot open {who}", "ORA-01017" in str(e) or "ORA-28" in str(e), str(e).split("\n")[0][:60])
    try:
        kc.callproc("PARKING.PKG_PLMS.LOGIN", ["emp001", "x"])
        check("the kiosk cannot call the login package", False, "allowed")
    except oracledb.DatabaseError as e:
        check("the kiosk cannot call the login package", "PLS-00201" in str(e) or "ORA-06550" in str(e) or "ORA-00942" in str(e), str(e).split("\n")[0][:60])
    kiosks = kc.execute("SELECT COUNT(*) FROM parking.v_kiosks").fetchone()[0]
    check("the kiosk lists the kiosks (4)", kiosks == 4, str(kiosks))
finally:
    # restore: payments, transactions, exit times, log and audit rows made by this test
    P.rollback()
    both = (sid, prow[1] if "prow" in dir() and prow else sid) + ((race_sid,) if race_sid else ())
    P.rollback()                      # by session, not by time: the test only ever paid these
    for x in both:
        pc.execute("DELETE FROM payment_transaction WHERE payment_id IN (SELECT payment_id FROM payment WHERE parking_session_id = :s)", s=x)
        pc.execute("DELETE FROM payment WHERE parking_session_id = :s", s=x)
        pc.execute("UPDATE parking_session SET exit_time = NULL WHERE parking_session_id = :s", s=x)
    pc.execute("DELETE FROM space_occupancy_log WHERE space_occupancy_log_id > :b", b=base_log)
    pc.execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=base_audit)
    pc.callproc("PROC_REFRESH_SPACE_STATUS")
    P.commit()
back = val("SELECT COUNT(*) FROM parking_session WHERE exit_time IS NULL")
check("the test restored the data (12 open sessions, no payment left on them)", back == 12 and val("SELECT COUNT(*) FROM payment WHERE parking_session_id IN (SELECT parking_session_id FROM parking_session WHERE exit_time IS NULL)") == 0, str(back))
w = max(len(r[0]) for r in res)
bad = 0
for label, st, note in res:
    print(f"{st}  {label:<{w}}  {note}")
    bad += st != "PASS"
print(f"\n{len(res)} checks, {len(res) - bad} passed, {bad} failed")
sys.exit(1 if bad else 0)
