"""Screenshots of the kiosk QR pass flow for the Bonus report (needs a display).  Writes bonus/screens/11_qr_*.png and removes every row it made.
It drives the real kiosk window (plms_kiosk.py): registration form, registration done, entry, the fee on exit, payment, a refusal, and opens the scanner window (not photographed: it would show the webcam picture).
The e-mail is NOT sent in this run (the sending function is replaced by a stub that reports success), so no message leaves the computer.
Run:  .venv/bin/python bonus/build/shots_qr.py"""
import os, sys, time, glob
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gui"))
import oracledb
from PIL import ImageGrab

ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screens")
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
import plms_kiosk as kk, plms_kiosk_db as kd

KIOSK_ID = 4                                     # City Stars Parking (Egypt)
EMAIL, PLATE = "shots.qr@example.com", "SHT 1001"
sent = []


def fake_mail(customer_id, driver_name, driver_email, plate_number, qr_payload=None, callback=None):
    sent.append(driver_email)                    # nothing is sent: the callback is called with a success text, as the real sender does
    if callback:
        callback(True, None, f"QR pass emailed automatically to {driver_email}  (this screenshot run does not send mail)")


kk.issue_and_email_qr_pass_async = fake_mail
P = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
pc = P.cursor()
base_audit = pc.execute("SELECT NVL(MAX(audit_log_id),0) FROM audit_log").fetchone()[0]
base_log = pc.execute("SELECT NVL(MAX(space_occupancy_log_id),0) FROM space_occupancy_log").fetchone()[0]
app = kk.KioskApp(kd.KioskDb(env["KIOSK_PWD"], env["DB_DSN"]), KIOSK_ID)
app.geometry("1280x720+0+0")
app.attributes("-topmost", True)                 # keep the window in front so the capture shows it, not the desktop
app.update()
kiosk = app.kiosk


def settle(win=app, n=10):
    win.lift()
    for _ in range(n):
        app.update(); time.sleep(0.25)


def shot(name, win=None):
    win = win or app
    settle(win)
    x, y, w, h = win.winfo_rootx(), win.winfo_rooty(), win.winfo_width(), win.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(os.path.join(OUT, name))
    print("wrote", name, f"{w}x{h}")


results = []
try:
    shot("11_qr_kiosk_home.png")
    kiosk.step_register(); app.update()
    vals = dict(first_name="Salma", last_name="Nabil", email=EMAIL, phone="010 5550 1001", plate=PLATE, color="White", national_id="")
    for k, v in vals.items():
        kiosk.reg_entries[k].insert(0, v)
    shot("12_qr_kiosk_register.png")
    kiosk.submit_registration(); settle()
    row = pc.execute("SELECT customer_id FROM customer WHERE email = :e", e=EMAIL).fetchone()
    assert row, "the registration did not create the customer"
    cid = row[0]
    code = f"MAKANY-QR|{cid}|{PLATE}"
    results.append(("registration creates the customer and shows the pass screen", True))
    shot("13_qr_kiosk_registered.png")
    kiosk._handle_qr_entry(code); settle()
    sid = pc.execute("SELECT parking_session_id FROM parking_session WHERE exit_time IS NULL AND vehicle_id = (SELECT vehicle_id FROM vehicle WHERE plate_number = :p)", p=PLATE).fetchone()[0]
    results.append(("QR entry opens a stay", True))
    shot("14_qr_kiosk_entered.png")
    # a stay of a few seconds owes nothing: move the entry back 2 hours (the middle of a price band; never before the end of an earlier stay on that space) so that the fee is a real amount
    pc.execute("""UPDATE parking_session s SET entry_time = GREATEST(fn_session_now(s.parking_session_id) - NUMTODSINTERVAL(2, 'HOUR'),
                         NVL((SELECT MAX(o.exit_time) + INTERVAL '1' MINUTE FROM parking_session o WHERE o.parking_space_id = s.parking_space_id
                               AND o.parking_session_id <> s.parking_session_id AND o.exit_time IS NOT NULL), TIMESTAMP '1970-01-01 00:00:00'))
                  WHERE s.parking_session_id = :s""", s=sid)
    P.commit()
    kiosk._handle_qr_exit(code); settle()
    results.append(("QR exit shows the fee screen", kiosk.quote is not None and float(kiosk.quote["fee"]) > 0))
    shot("15_qr_kiosk_fee.png")
    kiosk.pay("CARD"); settle()
    results.append(("payment closes the stay", pc.execute("SELECT exit_time FROM parking_session WHERE parking_session_id = :s", s=sid).fetchone()[0] is not None))
    shot("16_qr_kiosk_paid.png")
    kiosk.step_plate(); app.update()
    kiosk._handle_qr_entry("MAKANY-QR|999999|ZZZ 0000"); settle()           # a code that belongs to nobody: the gate stays closed
    shot("17_qr_kiosk_refused.png")
    kiosk.step_plate(); app.update()
    import plms_scanner as ps
    # the scanner window is opened and closed to prove that it starts, but it is NOT photographed: with a webcam it shows whoever sits in front of the computer
    dlg = ps.QRScannerDialog(app, title="Entry Gate: Scan QR Pass", subtitle="Scan your Makany QR code to record entry time and open the barrier", on_scan=lambda p: None)
    settle(dlg, 6)
    results.append(("scanner window opens", dlg.winfo_exists() == 1))
    dlg.close()
finally:
    for name, ok in results:
        print(("PASS  " if ok else "FAIL  ") + name)
    print("mails sent by this run:", len(sent), "(the stub: none leave the computer)")
    try:
        app.destroy()
    except Exception:
        pass
    # remove every row this run made
    try:
        rows = pc.execute("SELECT customer_id FROM customer WHERE email = :e", e=EMAIL).fetchall()
        for (c,) in rows:
            for s in [r[0] for r in pc.execute("SELECT parking_session_id FROM parking_session WHERE vehicle_id IN (SELECT vehicle_id FROM customer_vehicle WHERE customer_id = :c)", c=c).fetchall()]:
                pc.execute("DELETE FROM payment_transaction WHERE payment_id IN (SELECT payment_id FROM payment WHERE parking_session_id = :s)", s=s)
                pc.execute("DELETE FROM payment WHERE parking_session_id = :s", s=s)
                pc.execute("DELETE FROM ticket WHERE parking_session_id = :s", s=s)
                pc.execute("DELETE FROM parking_session WHERE parking_session_id = :s", s=s)
            vids = [r[0] for r in pc.execute("SELECT vehicle_id FROM customer_vehicle WHERE customer_id = :c", c=c).fetchall()]
            pc.execute("DELETE FROM customer_vehicle WHERE customer_id = :c", c=c)
            pc.execute("DELETE FROM customer_phone WHERE customer_id = :c", c=c)
            pc.execute("DELETE FROM customer WHERE customer_id = :c", c=c)
            for v in vids:
                pc.execute("DELETE FROM vehicle WHERE vehicle_id = :v", v=v)
        pc.execute("DELETE FROM space_occupancy_log WHERE space_occupancy_log_id > :b", b=base_log)
        pc.execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=base_audit)
        pc.callproc("PROC_REFRESH_SPACE_STATUS")
        P.commit()
        for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gui", "qr_passes", "makany_pass_*_SHT_1001.png")):
            os.remove(f)
        print("cleaned up")
    except Exception as e:
        print("CLEANUP PROBLEM:", e)
