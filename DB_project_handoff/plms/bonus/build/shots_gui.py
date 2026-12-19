"""Screenshots of the real GUI for the bonus report (needs a display).  Writes bonus/screens/*.png"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gui"))
import oracledb
import plms_gui as g
from PIL import ImageGrab
ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screens")
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
cur = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"]).cursor()
who = lambda role: cur.execute("SELECT username FROM user_account ua JOIN employee e ON e.employee_id=ua.employee_id WHERE e.job_role=:r ORDER BY 1 FETCH FIRST 1 ROWS ONLY", r=role).fetchone()[0]
cus = cur.execute("SELECT username FROM user_account ua JOIN reservation r ON r.customer_id=ua.customer_id ORDER BY 1 FETCH FIRST 1 ROWS ONLY").fetchone()[0]
app = g.App(env["DB_DSN"])
app.geometry("1280x720+0+0")
app.attributes("-topmost", True)      # keep the window in front so the capture shows the GUI, not the desktop


def shot(name):
    app.lift(); app.focus_force()
    for _ in range(10):
        app.update(); time.sleep(0.25)
    x, y, w, h = app.winfo_rootx(), app.winfo_rooty(), app.winfo_width(), app.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(os.path.join(OUT, name))


def login(u):
    app.login_view(); app.update()
    app.o.insert(0, env["DEMO_PWD"]); app.u.insert(0, u); app.p.insert(0, "Demo#2026"); app.sign_in(); app.update()


app.update(); shot("01_login.png")
login(who("ADMIN"))
app.tabview.set("Customer"); app.update()
sc = app.screens["CUSTOMER"]
first = sc.tree.get_children()[0]; sc.tree.selection_set(first); sc.on_select(); shot("02_admin_customer_screen.png")
login(who("CASHIER"))
app.tabview.set("Cash Drawer Session"); app.update()
sc = app.screens["CASH_DRAWER_SESSION"]
first = sc.tree.get_children()[0]; sc.tree.selection_set(first); sc.on_select()
sc.entries["opening_balance"].delete(0, "end"); sc.entries["opening_balance"].insert(0, "5000")     # a cashier may close a drawer but not change what it opened with
sc.update(); shot("03_cashier_refused_by_oracle.png")
login(who("CASHIER"))
app.tabview.set("Parking Session"); app.set_status(""); shot("04_cashier_session_screen.png")
login(cus); shot("05_customer_own_rows.png")
mgr = cur.execute("SELECT username FROM user_account ua JOIN employee e ON e.employee_id=ua.employee_id WHERE e.job_role='MANAGER' AND e.parking_lot_id IS NOT NULL ORDER BY 1 FETCH FIRST 1 ROWS ONLY").fetchone()[0]
login(mgr); app.tabview.set("Parking Space"); app.set_status(""); shot("06_lot_manager_own_lot_only.png")
# ---- the kiosk: plate, fee, pay (a real payment on a real open session; everything is restored afterwards)
pc = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"])
c2 = pc.cursor()
base_log = c2.execute("SELECT NVL(MAX(space_occupancy_log_id),0) FROM space_occupancy_log").fetchone()[0]
base_audit = c2.execute("SELECT NVL(MAX(audit_log_id),0) FROM audit_log").fetchone()[0]
sid, plate = c2.execute("""SELECT s.parking_session_id, v.plate_number FROM parking_session s JOIN vehicle v ON v.vehicle_id=s.vehicle_id
                           WHERE s.exit_time IS NULL AND s.monthly_permit_id IS NULL AND s.reservation_id IS NULL AND fn_exit_fee(s.parking_session_id) > 0
                           ORDER BY s.parking_session_id FETCH FIRST 1 ROWS ONLY""").fetchone()
app.destroy()                                       # the kiosk is a separate program (plms_kiosk.py): its own window, its own gateway user and password
import plms_kiosk as kk, plms_kiosk_db as kd
app = kk.KioskApp(kd.KioskDb(env["KIOSK_PWD"], env["DB_DSN"]))
app.geometry("1280x720+0+0"); app.attributes("-topmost", True); app.update()
kiosk = app.kiosk
lot_of = c2.execute("SELECT l.lot_name FROM parking_lot l WHERE l.parking_lot_id = fn_lot_of_space((SELECT parking_space_id FROM parking_session WHERE parking_session_id=:s))", s=sid).fetchone()[0]
kiosk.which.set([n for n in kiosk.names if n.startswith(lot_of)][0])
shot("07_kiosk_enter_plate.png")
kiosk.plate.insert(0, plate); kiosk.find(); shot("08_kiosk_fee.png")
kiosk.pay("CARD"); shot("09_kiosk_paid.png")
c2.execute("DELETE FROM payment_transaction WHERE payment_id IN (SELECT payment_id FROM payment WHERE parking_session_id=:s)", s=sid)
c2.execute("DELETE FROM payment WHERE parking_session_id=:s", s=sid)
c2.execute("UPDATE parking_session SET exit_time = NULL WHERE parking_session_id=:s", s=sid)
c2.execute("DELETE FROM space_occupancy_log WHERE space_occupancy_log_id > :b", b=base_log)
c2.execute("DELETE FROM audit_log WHERE audit_log_id > :b", b=base_audit)
c2.callproc("PROC_REFRESH_SPACE_STATUS"); pc.commit()
app.destroy()
print("screens written")
