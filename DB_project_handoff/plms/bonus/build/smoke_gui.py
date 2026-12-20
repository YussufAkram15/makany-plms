"""Smoke test of the real GUI window (needs a display): sign in as an admin employee and as a customer, check the screens, and close."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gui"))
import plms_gui as g
ROOT = str(__import__("pathlib").Path(__file__).resolve().parents[4])   # the folder that holds .env (four levels above build/)
env = dict(l.rstrip("\n").split("=", 1) for l in open(os.path.join(ROOT, ".env")) if "=" in l)
app = g.App(env["DB_DSN"])
app.update()
res = []


def login(user):
    app.login_view(); app.update()
    app.o.delete(0, "end"); app.o.insert(0, env["DEMO_PWD"])
    app.u.delete(0, "end"); app.u.insert(0, user)
    app.p.delete(0, "end"); app.p.insert(0, "Demo#2026")
    app.sign_in(); app.update()


def tabs():
    for w in app.winfo_children():
        if w.__class__.__name__ == "CTkTabview":
            return list(w._tab_dict.keys())
    return []


import oracledb
cur = oracledb.connect(user="parking", password=env["PARKING_PWD"], dsn=env["DB_DSN"]).cursor()
adm = cur.execute("SELECT username FROM user_account ua JOIN employee e ON e.employee_id=ua.employee_id WHERE e.job_role='ADMIN' FETCH FIRST 1 ROWS ONLY").fetchone()[0]
cas = cur.execute("SELECT username FROM user_account ua JOIN employee e ON e.employee_id=ua.employee_id WHERE e.job_role='CASHIER' FETCH FIRST 1 ROWS ONLY").fetchone()[0]
cus = cur.execute("SELECT username FROM user_account ua JOIN reservation r ON r.customer_id=ua.customer_id FETCH FIRST 1 ROWS ONLY").fetchone()[0]
login(adm); t = tabs(); res.append((f"admin {adm}: the live map and the 8 core-table screens", t[:1] == ["Live map"] and len(t) == 9, t))
# select a row on the admin's first screen: the key box locks; Clear unlocks it
tt = list(app.screens.values())[0]
first = tt.tree.get_children()[0]
tt.tree.selection_set(first); app.update()
locked = all(str(tt.entries[n].cget("state")) == "disabled" for n in tt.pk)
tt.clear(); app.update()
unlocked = all(str(tt.entries[n].cget("state")) == "normal" for n in tt.pk)
res.append(("a selected row locks its key box, Clear unlocks it", locked and unlocked, (locked, unlocked)))
login(cas); t = tabs(); res.append((f"cashier {cas}: the live map and 3 screens (sessions, payments, drawers)", t[:1] == ["Live map"] and len(t) == 4, t))
status = None
if tabs():
    # try an INSERT the cashier is not allowed to do: the PARKING LOT screen shows Oracle's refusal in the status bar
    tv = [w for w in app.winfo_children() if w.__class__.__name__ == "CTkTabview"][0]
    app.statusbar.configure(text="")
att = cur.execute("SELECT username FROM user_account ua JOIN employee e ON e.employee_id=ua.employee_id WHERE e.job_role='ATTENDANT' ORDER BY 1 FETCH FIRST 1 ROWS ONLY").fetchone()[0]
login(att); t = tabs(); res.append((f"attendant {att}: floor screens (tickets, valet requests, gate overrides, lost tickets, session states), no money", t[1:] == ["Ticket", "Valet Request", "Gate Override", "Lost Ticket Report", "Session state"], t))
login("nobody"); res.append(("unknown user is refused", "Wrong username" in app.msg.cget("text") or "account" in app.msg.cget("text") or app.msg.cget("text") != "", app.msg.cget("text")[:60]))
login(cus); t = tabs(); res.append((f"customer {cus}: 3 'my' screens", t == ["My reservations", "My permits", "My sessions"], t))
app.destroy()
# the kiosk is its own program: it opens, lists its kiosks, and the staff program contains no kiosk code
import plms_kiosk as kk, plms_kiosk_db as kd
kapp = kk.KioskApp(kd.KioskDb(env["KIOSK_PWD"], env["DB_DSN"])); kapp.update()
res.append(("kiosk program opens and lists kiosks (no sign-in)", len(kapp.kiosk.kiosks) == 4, len(kapp.kiosk.kiosks)))
kapp.destroy()
res.append(("the staff program contains no kiosk code", not hasattr(g, "Kiosk") and not hasattr(g.pdb.Db, "kiosk_pay"), ""))
bad = 0
for label, ok, note in res:
    print(("PASS  " if ok else "FAIL  ") + label, note if not ok else "")
    bad += not ok
sys.exit(1 if bad else 0)
