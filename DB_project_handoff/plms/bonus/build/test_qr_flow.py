"""Tests for the Makany QR Access Pass, Scanner, Emailer, and Oracle PKG_KIOSK QR flow.
Run offline checks (no database needed):
  .venv/Scripts/python DB_project_handoff/plms/bonus/build/test_qr_flow.py
Run full Oracle integration checks (database must be running):
  .venv/Scripts/python DB_project_handoff/plms/bonus/build/test_qr_flow.py --live"""
import json
import os
import sys
import tempfile
from pathlib import Path

GUI_DIR = Path(__file__).resolve().parents[1] / "gui"
sys.path.insert(0, str(GUI_DIR))

from plms_qr import (
    build_qr_payload,
    compose_parking_pass_email,
    parse_qr_payload,
    save_parking_pass,
)
from plms_scanner import decode_qr_from_image

res = []


def check(label, ok, note=""):
    res.append((label, "PASS" if ok else "FAIL", note))


def run_offline_checks():
    payload = build_qr_payload(42, "CAI 4821")
    check("canonical QR payload format", payload == "MAKANY-QR|42|CAI 4821", payload)
    check("parse canonical QR payload", parse_qr_payload("  MAKANY-QR|42|CAI 4821 ") == "MAKANY-QR|42|CAI 4821")
    json_payload = json.dumps({"cid": 42, "plate": "cai 4821"})
    check("parse JSON QR payload to canonical", parse_qr_payload(json_payload) == "MAKANY-QR|42|CAI 4821")

    with tempfile.TemporaryDirectory() as tmp:
        pass_path = save_parking_pass(42, "Kareem Hassan", "CAI 4821", out_dir=tmp)
        check("QR pass PNG created on disk", pass_path.exists() and pass_path.stat().st_size > 5000, str(pass_path.name))

        decoded = decode_qr_from_image(pass_path)
        check("OpenCV scanner decodes generated QR pass accurately", decoded == payload, f"decoded={decoded!r}")

        msg = compose_parking_pass_email(
            sender_email="makany@example.com",
            sender_name="Makany Parking",
            driver_name="Kareem Hassan",
            driver_email="kareem@example.com",
            customer_id=42,
            plate_number="CAI 4821",
            pass_image_path=pass_path,
        )
        raw = msg.as_string()
        check("email has plain text, HTML, inline CID and PNG attachment",
              "text/plain" in raw and "text/html" in raw and "makany_qr_pass" in raw and "attachment" in raw)


def backdate(pc, P, session_id, hours=2):
    """Move the entry of a just-opened stay back by `hours`, but never earlier than the end of the previous stay on the same space (rule R25 forbids an overlap).
    2 hours is the middle of the 60 to 180 minute price band: exactly 3 hours is a band edge, and the fee would change between the quote and the payment seconds later."""
    pc.execute("""UPDATE parking_session s SET entry_time = GREATEST(fn_session_now(s.parking_session_id) - NUMTODSINTERVAL(:h, 'HOUR'),
                         NVL((SELECT MAX(o.exit_time) + INTERVAL '1' MINUTE FROM parking_session o WHERE o.parking_space_id = s.parking_space_id
                               AND o.parking_session_id <> s.parking_session_id AND o.exit_time IS NOT NULL), TIMESTAMP '1970-01-01 00:00:00'))
                  WHERE s.parking_session_id = :s""", h=hours, s=session_id)
    P.commit()


def run_live_checks():
    import oracledb
    from plms_kiosk_db import KioskDb

    root = Path(__file__).resolve().parents[4]
    env = dict(l.rstrip("\n").split("=", 1) for l in open(root / ".env") if "=" in l)
    dsn = env["DB_DSN"]
    P = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=dsn)
    K = KioskDb(env["KIOSK_PWD"], dsn=dsn)
    pc = P.cursor()
    kiosk_id = K.kiosks()[0][0]
    test_email = "qr.selftest.makany@example.com"
    test_plate = "QRT 9981"
    cid = vid = sid = pid = None
    base_audit = pc.execute("SELECT NVL(MAX(audit_log_id), 0) FROM audit_log").fetchone()[0]
    base_log = pc.execute("SELECT NVL(MAX(space_occupancy_log_id), 0) FROM space_occupancy_log").fetchone()[0]
    try:
        reg = K.register_driver("Test", "Driver", test_email, None, "010 1234 5601", test_plate, "Silver", kiosk_id)
        cid, vid, qr = reg["customer_id"], reg["vehicle_id"], reg["qr_code"]
        check("live REGISTER_DRIVER creates customer + vehicle + QR code", cid > 0 and vid > 0 and qr.startswith("MAKANY-QR|"), qr)
        check("live REGISTER_DRIVER stores the phone number, so rule R23 (V_MISSING_CHILDREN) finds nothing missing", pc.execute("SELECT COUNT(*) FROM customer_phone WHERE customer_id = :c", c=cid).fetchone()[0] == 1
              and pc.execute("SELECT COUNT(*) FROM v_missing_children WHERE parent_id = :c AND parent_table = 'CUSTOMER'", c=cid).fetchone()[0] == 0)
        for bad_phone in (None, "123", "abc defg hij"):
            try:
                K.register_driver("No", "Phone", "qr.selftest4.makany@example.com", None, bad_phone, "QRT 9983", "Red", kiosk_id)
                check(f"live REGISTER_DRIVER refuses the phone {bad_phone!r}", False, "accepted")
            except oracledb.DatabaseError as e:
                check(f"live REGISTER_DRIVER refuses the phone {bad_phone!r} (ORA-20134)", "ORA-20134" in str(e))

        with tempfile.TemporaryDirectory() as tmp:
            p_img = save_parking_pass(cid, "Test Driver", reg["plate"], qr_payload=qr, out_dir=tmp)
            scanned = decode_qr_from_image(p_img)
            check("live round-trip: generated pass scanned back to Oracle QR", scanned == qr, scanned)

        ent = K.qr_enter(qr, kiosk_id)
        sid = int(ent["session_id"])
        check("live QR_ENTER opens session + ticket", sid > 0 and ent["ticket_no"].startswith("QR-"), f"sid={sid} space={ent['space_no']}")

        sp_type = pc.execute("""SELECT st.type_name FROM parking_session s JOIN parking_space sp ON sp.parking_space_id = s.parking_space_id
                                JOIN space_type st ON st.space_type_id = sp.space_type_id WHERE s.parking_session_id = :s""", s=sid).fetchone()[0]
        check("live QR_ENTER puts a walk-in in a STANDARD space (never accessible, premium or charging)", sp_type == "STANDARD", sp_type)
        try:
            K.qr_enter(qr, kiosk_id)
            check("live duplicate QR_ENTER refused", False, "accepted")
        except oracledb.DatabaseError as e:
            check("live duplicate QR_ENTER refused (ORA-20136)", "ORA-20136" in str(e))

        # a stay of a few seconds owes nothing; move the entry back 2 hours (middle of a price band) so the fee is a real amount
        backdate(pc, P, sid)
        q = K.qr_quote(qr, kiosk_id)
        check("live QR_QUOTE resolves open stay and computes total", q["plate"] == test_plate and q["total"] is not None, f"total={q['total']}")
        exp = float(pc.execute("SELECT fn_exit_fee(:s, fn_session_now(:s)) FROM dual", s=sid).fetchone()[0])
        check("live QR stay is priced by FN_EXIT_FEE, the same fee as any other stay (no special QR rate)", abs(float(q["fee"]) - exp) < 0.011, f"{q['fee']} vs {exp}")
        check("live QR fee for a stay of about 2 hours is a real tariff amount: above 0 and nowhere near 10,000 per hour (if this fails with 0, the space was used less than an hour ago)", 0 < float(q["fee"]) < 1000, f"{q['fee']} {q['currency']}")

        other_k = pc.execute("""SELECT d.device_id FROM payment_kiosk k JOIN device d ON d.device_id = k.device_id AND d.device_status = 'ACTIVE'
                                WHERE d.parking_lot_id <> (SELECT parking_lot_id FROM device WHERE device_id = :k) FETCH FIRST 1 ROWS ONLY""", k=kiosk_id).fetchone()
        try:
            K.qr_quote(qr, other_k[0])
            check("live QR_QUOTE at the kiosk of another lot is refused", False, "accepted")
        except oracledb.DatabaseError as e:
            check("live QR_QUOTE at the kiosk of another lot is refused (ORA-20132)", "ORA-20132" in str(e))
        pid, total = K.kiosk_pay(q["plate"], kiosk_id, "CARD", q["total"])
        ex = pc.execute("SELECT exit_time FROM parking_session WHERE parking_session_id = :s", s=sid).fetchone()[0]
        check("live PAY closes QR session and opens exit barrier", ex is not None, f"pid={pid} total={total}")

        # an existing plate is never handed to a new customer
        existing = pc.execute("""SELECT plate_number FROM vehicle v WHERE NOT EXISTS (SELECT 1 FROM customer_vehicle cv WHERE cv.vehicle_id = v.vehicle_id AND cv.end_date IS NULL)
                                 ORDER BY vehicle_id FETCH FIRST 1 ROWS ONLY""").fetchone()[0]        # a car with NO active owner: the case that used to be handed to the new customer
        n_before = pc.execute("SELECT COUNT(*) FROM customer").fetchone()[0]
        try:
            K.register_driver("Other", "Person", "qr.selftest2.makany@example.com", None, "010 1234 5602", existing.lower().replace(" ", ""), "Red", kiosk_id)
            check("live REGISTER_DRIVER refuses a plate that is already in VEHICLE", False, "accepted")
        except oracledb.DatabaseError as e:
            check("live REGISTER_DRIVER refuses a plate that is already in VEHICLE (ORA-20134)", "ORA-20134" in str(e), str(e).split("\n")[0][:80])
        check("... and no customer was created by the refused registration", pc.execute("SELECT COUNT(*) FROM customer").fetchone()[0] == n_before)

        # a Saudi lot: the QR stay is in SAR and still follows the tariff
        sa = pc.execute("""SELECT d.device_id FROM payment_kiosk k JOIN device d ON d.device_id = k.device_id AND d.device_status = 'ACTIVE'
                           WHERE fn_country_of_lot(d.parking_lot_id) = (SELECT country_id FROM country WHERE iso_code = 'SA') FETCH FIRST 1 ROWS ONLY""").fetchone()
        if sa:
            reg2 = K.register_driver("Test", "Saudi", "qr.selftest3.makany@example.com", None, "010 1234 5603", "QRT 9982", "Blue", sa[0])
            cid2, vid2 = reg2["customer_id"], reg2["vehicle_id"]
            sid2 = None
            try:
                sid2 = int(K.qr_enter(reg2["qr_code"], sa[0])["session_id"])
                backdate(pc, P, sid2)
                q2 = K.qr_quote(reg2["qr_code"], sa[0])
                exp2 = float(pc.execute("SELECT fn_exit_fee(:s, fn_session_now(:s)) FROM dual", s=sid2).fetchone()[0])
                check("live QR stay in a Saudi lot is quoted in SAR with the tariff fee", q2["currency"] == "SAR" and float(q2["fee"]) > 0 and abs(float(q2["fee"]) - exp2) < 0.011, f"{q2['fee']} {q2['currency']} vs {exp2}")
            finally:
                if sid2:
                    pc.execute("DELETE FROM ticket WHERE parking_session_id = :s", s=sid2)
                    pc.execute("DELETE FROM parking_session WHERE parking_session_id = :s", s=sid2)
                pc.execute("DELETE FROM customer_vehicle WHERE customer_id = :c", c=cid2)
                pc.execute("DELETE FROM customer_phone WHERE customer_id = :c", c=cid2)
                pc.execute("DELETE FROM customer WHERE customer_id = :c", c=cid2)
                pc.execute("DELETE FROM vehicle WHERE vehicle_id = :v", v=vid2)
                P.commit()
        else:
            check("live QR stay in a Saudi lot (needs an active kiosk in a Saudi lot)", False, "no such kiosk")
    finally:
        # Clean up test rows in reverse FK order
        if pid:
            pc.execute("DELETE FROM payment_transaction WHERE payment_id = :p", p=pid)
            pc.execute("DELETE FROM payment WHERE payment_id = :p", p=pid)
        if sid:
            pc.execute("DELETE FROM ticket WHERE parking_session_id = :s", s=sid)
            pc.execute("DELETE FROM parking_session WHERE parking_session_id = :s", s=sid)
        if cid:
            pc.execute("DELETE FROM customer_vehicle WHERE customer_id = :c", c=cid)
            pc.execute("DELETE FROM customer_phone WHERE customer_id = :c", c=cid)
            pc.execute("DELETE FROM customer WHERE customer_id = :c", c=cid)
        # whatever a failed check let through (a refused registration that was accepted) is removed by its test e-mail address
        pc.execute("DELETE FROM customer_vehicle WHERE customer_id IN (SELECT customer_id FROM customer WHERE email LIKE 'qr.selftest%makany@example.com')")
        pc.execute("DELETE FROM customer_phone WHERE customer_id IN (SELECT customer_id FROM customer WHERE email LIKE 'qr.selftest%makany@example.com')")
        pc.execute("DELETE FROM customer WHERE email LIKE 'qr.selftest%makany@example.com'")
        if vid:
            pc.execute("DELETE FROM vehicle WHERE vehicle_id = :v", v=vid)
        pc.execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=base_audit)               # the rows the test's own inserts and deletes caused
        pc.execute("DELETE FROM space_occupancy_log WHERE space_occupancy_log_id > :b", b=base_log)
        pc.callproc("PROC_REFRESH_SPACE_STATUS")
        P.commit()
        K.close()
        P.close()


if __name__ == "__main__":
    run_offline_checks()
    if "--live" in sys.argv:
        run_live_checks()
    fails = [r for r in res if r[1] != "PASS"]
    for label, status, note in res:
        print(f"{status:4}  {label}" + (f"  ({note})" if note else ""))
    print(f"\nQR flow checks: {len(res) - len(fails)}/{len(res)} PASS")
    sys.exit(1 if fails else 0)
