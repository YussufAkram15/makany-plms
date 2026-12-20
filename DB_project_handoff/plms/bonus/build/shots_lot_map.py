"""Screenshots of the live map tab for the bonus report (needs a display).  Writes bonus/screens/10_live_map_<role>.png.  Run: .venv/bin/python bonus/build/shots_lot_map.py"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gui"))
import oracledb
import plms_gui as g
from PIL import ImageGrab
ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screens")
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
cur = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"]).cursor()
who = lambda role: cur.execute("SELECT ua.username FROM user_account ua JOIN employee e ON e.employee_id=ua.employee_id WHERE e.job_role=:r AND ua.account_status='ACTIVE' "
                               "AND (:r <> 'MANAGER' OR e.parking_lot_id IS NOT NULL) ORDER BY 1 FETCH FIRST 1 ROWS ONLY", r=role).fetchone()[0]
app = g.App(env["DB_DSN"])
app.geometry("1280x720+0+0")
app.attributes("-topmost", True)      # keep the window in front so the capture shows the GUI, not the desktop


def shot(name):
    app.lift(); app.focus_force()
    for _ in range(10):
        app.update(); time.sleep(0.25)
    x, y, w, h = app.winfo_rootx(), app.winfo_rooty(), app.winfo_width(), app.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(os.path.join(OUT, name))
    print("wrote", name)


def login(u):
    app.login_view(); app.update()
    app.o.insert(0, env["DEMO_PWD"]); app.u.insert(0, u); app.p.insert(0, "Demo#2026"); app.sign_in(); app.update()


for role, label in (("ADMIN", "admin"), ("CASHIER", "cashier"), ("ATTENDANT", "floor"), ("MANAGER", "manager")):
    login(who(role))
    app.tabview.set("Live map"); app.set_status(""); shot(f"10_live_map_{label}.png")
    app.sign_out(); app.update()
app.destroy()
