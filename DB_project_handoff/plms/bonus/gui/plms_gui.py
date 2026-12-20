"""Makany desktop GUI (bonus): Python CustomTkinter + python-oracledb.  Makany is the group that runs the parking lots of the PLMS database.
Sign in with an application account (USER_ACCOUNT). The password is checked INSIDE Oracle (pkg_plms.login), which also sets the secure context that says who is signed in.
The GUI then connects as the Oracle user that matches the account's job role (SRS section 8), so Oracle itself decides what is allowed: the screens a role gets are listed in
plms_db.SCREENS, a lot manager works on scoped views, a customer sees only own rows, an analyst only report views.
Run:   .venv/bin/python bonus/gui/plms_gui.py          (database must be running: ./db-on.sh)
The pay-on-foot kiosk is a separate program: bonus/gui/plms_kiosk.py (no staff code in it, its own Oracle gateway user).
Demo:  application password of every sample account is  Demo#2026  (usernames emp001..., cust001...).  The Oracle demo password (DEMO_PWD in .env) is typed in the form."""
import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk
import oracledb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plms_db as pdb
import plms_lotmap

from plms_brand import ASSETS, CHARCOAL, GREEN, MIST, RED, SLATE, TEAL, TEAL_DARK, WHITE, logo, oracle_message, style_tables, zebra
from plms_qr import issue_and_email_qr_pass_async


def col_width(c):
    """Grid column width from the column name and its type (VARCHAR2(80) is wide, NUMBER(10) is narrow)."""
    t = c["type"]
    n = int(t.split("(")[1].split(")")[0].split(",")[0]) if "(" in t else 10
    base = 150 if t.startswith("TIMESTAMP") else 100 if t.startswith("DATE") else min(260, max(70, 7 * n))
    return max(base, 9 * len(c["name"]) + 20)


class TableTab:
    """One screen: a grid of rows on the left, a form with INSERT / UPDATE / DELETE on the right."""

    def __init__(self, parent, db, table, status):
        self.db, self.table, self.status = db, table, status
        self.cols = db.columns(table)
        self.pk = db.pk_columns(table)
        self.original = {}
        right = ctk.CTkScrollableFrame(parent, width=330, fg_color=MIST, corner_radius=10)      # packed first so the form always keeps its width
        right.pack(side="right", fill="y", padx=(2, 4), pady=4)
        left = ctk.CTkFrame(parent, fg_color=WHITE, corner_radius=10)
        left.pack(side="left", fill="both", expand=True, padx=(4, 2), pady=4)
        self.tree = ttk.Treeview(left, columns=[c["name"] for c in self.cols], show="headings", height=18)
        for c in self.cols:
            self.tree.heading(c["name"], text=c["name"])
            self.tree.column(c["name"], width=col_width(c), stretch=False)
        sy = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        sx = ttk.Scrollbar(left, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        zebra(self.tree)
        sy.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.entries = {}
        for c in self.cols:
            label = c["name"] + (" *" if c["not_null"] and not c["identity"] and c["default"] is None else "") + ("  (auto)" if c["identity"] else "")
            ctk.CTkLabel(right, text=label, anchor="w", text_color=SLATE, font=ctk.CTkFont(size=11, weight="bold" if c["pk"] else "normal")).pack(fill="x", padx=6, pady=(5, 0))
            e = ctk.CTkEntry(right, placeholder_text=c["type"] + (f"  -> {c['fk']}" if c["fk"] else ""), fg_color=WHITE, border_color="#CBD5D8")
            e.pack(fill="x", padx=6)
            self.entries[c["name"]] = e
        bar = ctk.CTkFrame(right, fg_color="transparent")
        bar.pack(fill="x", pady=8)
        allowed = db.privileges(table)
        for txt, cmd in (("Insert", self.insert), ("Update", self.update), ("Delete", self.delete), ("Clear", self.clear), ("Refresh", self.refresh)):
            b = ctk.CTkButton(bar, text=txt, width=60, command=cmd, fg_color=RED if txt == "Delete" else SLATE if txt in ("Clear", "Refresh") else TEAL,
                              hover_color="#962D22" if txt == "Delete" else CHARCOAL if txt in ("Clear", "Refresh") else TEAL_DARK)
            if txt.upper() in ("INSERT", "UPDATE", "DELETE") and txt.upper() not in allowed:
                b.configure(state="disabled")               # Oracle would refuse it for this role
            b.pack(side="left", padx=2)
        self.refresh()

    # ---- helpers
    def form(self):
        return {n: e.get() for n, e in self.entries.items()}

    def key(self):
        """The key of the row that was selected in the grid (not the text in the key box, which could have been edited); a typed key is used when no row is selected."""
        f = self.form()
        return {n: (self.original.get(n) if self.original.get(n) not in (None, "") else f[n]) for n in self.pk}

    def set_keys(self, state):
        for n in self.pk:
            self.entries[n].configure(state=state)

    def clear(self):
        self.set_keys("normal")                       # a new row: the key may be typed again
        for e in self.entries.values():
            e.delete(0, "end")
        self.original = {}

    def on_select(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        self.clear()
        for (n, e), v in zip(self.entries.items(), vals):
            e.insert(0, "" if v == "None" else v)
        self.original = {n: ("" if v == "None" else v) for n, v in zip(self.entries, vals)}
        self.set_keys("disabled")                     # the key of a selected row cannot be edited: Update and Delete work on that row

    def run(self, label, fn):
        try:
            n = fn()
            self.status(f"{label}: {n} row(s)." if n else f"{label}: nothing changed (0 rows).", ok=True)
            self.refresh(quiet=True)
            if label == "DELETE" and n:
                self.clear()                          # the deleted row is gone: no stale key left in the form
        except pdb.InputProblem as e:
            self.status(f"{label}: {e}", ok=False)
        except oracledb.DatabaseError as e:
            self.db.rollback()
            self.status(f"{label} refused by Oracle: {oracle_message(e)}", ok=False)
        except Exception as e:
            self.status(f"{label} failed: {e}", ok=False)

    # ---- DML
    def insert(self):
        form_data = self.form()
        def _do_insert():
            n = self.db.insert(self.table, form_data)
            if n and self.table == "CUSTOMER" and form_data.get("email", "").strip():
                self._auto_email_customer_qr(form_data)
            return n
        self.run("INSERT", _do_insert)

    def _auto_email_customer_qr(self, form_data):
        """Automatically generate and email a Makany QR pass when a new CUSTOMER is registered in the staff GUI."""
        email = form_data.get("email", "").strip()
        name = f"{form_data.get('first_name', '').strip()} {form_data.get('last_name', '').strip()}".strip() or "Driver"
        try:
            cur = self.db.con.cursor()
            cur.execute(f"SELECT customer_id FROM {pdb.SCHEMA}.customer WHERE LOWER(email) = LOWER(:e) FETCH FIRST 1 ROWS ONLY", e=email)
            row = cur.fetchone()
            if not row:
                return
            cid = int(row[0])
            cur.execute(
                f"SELECT v.plate_number FROM {pdb.SCHEMA}.customer_vehicle cv "
                f"JOIN {pdb.SCHEMA}.vehicle v ON v.vehicle_id = cv.vehicle_id "
                f"WHERE cv.customer_id = :c AND cv.end_date IS NULL FETCH FIRST 1 ROWS ONLY",
                c=cid,
            )
            vrow = cur.fetchone()
        except Exception:
            return
        if not vrow:                       # a new customer has no vehicle yet: a pass without a plate would never be accepted at the gate
            return
        plate = vrow[0]
        result = {}

        def _done(ok, _path, msg):         # runs in the worker thread: only store the result, Tkinter is touched by the main thread (poll below)
            result["r"] = (ok, msg)

        def _poll():
            try:
                if not self.tree.winfo_exists():
                    return
                if "r" in result:
                    ok, msg = result["r"]
                    self.status(f"INSERT: 1 row(s). {msg}", ok=ok)
                else:
                    self.tree.after(300, _poll)
            except Exception:
                pass

        issue_and_email_qr_pass_async(cid, name, email, plate, callback=_done)
        self.tree.after(300, _poll)

    def update(self):
        self.run("UPDATE", lambda: self.db.update(self.table, self.key(), self.form(), self.original))

    def delete(self):
        if not messagebox.askyesno("Delete", f"Delete the selected {self.table} row (key {', '.join(str(v) for v in self.key().values())})?\nThis cannot be undone."):
            return
        self.run("DELETE", lambda: self.db.delete(self.table, self.key()))

    def refresh(self, quiet=False):
        try:
            names, rows = self.db.list_rows(self.table)
        except oracledb.DatabaseError as e:
            self.tree.delete(*self.tree.get_children())
            self.status(f"{self.table}: {oracle_message(e)}", ok=False)
            return
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(rows):
            self.tree.insert("", "end", values=[pdb.Db.to_text(v) for v in r], tags=("odd" if i % 2 else "even",))
        if not quiet:
            self.status(f"{self.table}: {len(rows)} row(s) shown.", ok=True)


class ViewTab:
    """Read-only screen (the customer's own rows, the analyst's report views)."""

    def __init__(self, parent, db, view):
        names, rows = db.view_rows(view)
        tree = ttk.Treeview(parent, columns=names, show="headings", height=18)
        for n in names:
            tree.heading(n, text=n)
            tree.column(n, width=max(110, 9 * len(n) + 20), stretch=False)
        zebra(tree)
        for i, r in enumerate(rows):
            tree.insert("", "end", values=[pdb.Db.to_text(v) for v in r], tags=("odd" if i % 2 else "even",))
        tree.pack(fill="both", expand=True, padx=4, pady=4)


class App(ctk.CTk):
    def __init__(self, dsn):
        super().__init__()
        self.title("Makany: parking management")
        self.geometry("1280x720")
        try:
            self.iconphoto(True, tk.PhotoImage(file=os.path.join(ASSETS, "icon.png")))
        except tk.TclError:
            pass
        style_tables()
        self.dsn = dsn
        self.db = None
        self.protocol("WM_DELETE_WINDOW", self.close_window)
        self.login_view()

    # ------------------------------------------------------------------ sign in
    def login_view(self):
        self.unbind("<Return>")
        self.configure(fg_color=WHITE)
        if self.db:
            self.db.close()
            self.db = None
        for w in self.winfo_children():
            w.destroy()
        left = ctk.CTkFrame(self, fg_color=CHARCOAL, corner_radius=0, width=520)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        ctk.CTkLabel(left, text="", image=logo("logo_large_dark.png", 110)).pack(pady=(120, 20))
        ctk.CTkLabel(left, text="One system for every lot,\nin every city.", font=ctk.CTkFont(size=24, weight="bold"), text_color=WHITE, justify="left").pack(padx=60, anchor="w", pady=(10, 14))
        for t in ("Cairo  \u00b7  Alexandria  \u00b7  Riyadh", "Walk-in, reservations and monthly permits", "Prices, payments and audit in one place"):
            ctk.CTkLabel(left, text="\u25cf  " + t, text_color="#AEC3C8", anchor="w", font=ctk.CTkFont(size=14)).pack(padx=60, anchor="w", pady=3)
        right = ctk.CTkFrame(self, fg_color=WHITE, corner_radius=0)
        right.pack(side="left", fill="both", expand=True)
        f = ctk.CTkFrame(right, fg_color="transparent")
        f.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(f, text="Welcome back", font=ctk.CTkFont(size=30, weight="bold"), text_color=CHARCOAL).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(f, text="Sign in with your Makany account", text_color=SLATE).grid(row=1, column=0, sticky="w", pady=(0, 18))
        self.u = ctk.CTkEntry(f, width=340, height=40, placeholder_text="Username, e.g. emp003 or cust001", border_color="#CBD5D8", fg_color=MIST)
        self.p = ctk.CTkEntry(f, width=340, height=40, show="*", placeholder_text="Password", border_color="#CBD5D8", fg_color=MIST)
        self.d = ctk.CTkEntry(f, width=340, height=40, placeholder_text="Database", border_color="#CBD5D8", fg_color=MIST)
        self.d.insert(0, self.dsn)
        self.o = ctk.CTkEntry(f, width=340, height=40, show="*", placeholder_text="Oracle demo password (DEMO_LOGIN)", border_color="#CBD5D8", fg_color=MIST)
        for i, w in enumerate((self.u, self.p, self.d, self.o)):
            w.grid(row=2 + i, column=0, pady=5)
        ctk.CTkButton(f, text="Sign in", width=340, height=44, font=ctk.CTkFont(size=16, weight="bold"), fg_color=TEAL, hover_color=TEAL_DARK,
                      command=self.sign_in).grid(row=6, column=0, pady=(14, 6))
        self.msg = ctk.CTkLabel(f, text="", text_color=RED, wraplength=340)
        self.msg.grid(row=8, column=0, pady=(10, 0))
        self.bind("<Return>", lambda _e: self.sign_in())

    def sign_in(self):
        user, pw, dsn, opw = self.u.get().strip(), self.p.get(), self.d.get(), self.o.get()
        lg = db = None
        try:
            # 1. a minimal login connection: Oracle checks the password and tells who and what the account is
            lg = pdb.Db("DEMO_LOGIN", opw, dsn)
            lg.sign_in(user, pw)
            ua_id, emp_id, cust_id, role = lg.my_account()
            # 2. the connection that does the work, as the Oracle user of the job role; signed in again so the secure context is set there too
            ora = "DEMO_CUSTOMER" if cust_id else pdb.ROLE_USER.get(role)
            if not ora:
                self.msg.configure(text=f"No Oracle role is defined for job role {role}.")
                return
            db = pdb.Db(ora, opw, dsn)
            db.sign_in(user, pw)
        except Exception as e:                        # a wrong password, no database, or an account that Oracle does not know: always a message, never a dead window
            if db:
                db.close()
            self.msg.configure(text=oracle_message(e).replace("ORA-20100: ", "") if isinstance(e, oracledb.DatabaseError) else f"Sign-in failed: {e}")
            return
        finally:
            if lg:
                lg.close()
        self.db = db
        try:
            self.main_view(user, "customer" if cust_id else role, ora)
        except Exception as e:                       # a screen that cannot be built must not leave a half window
            self.login_view()
            self.msg.configure(text=f"Could not open the screens: {oracle_message(e) if isinstance(e, oracledb.DatabaseError) else e}")

    # ------------------------------------------------------------------ work screens
    def main_view(self, user, role, ora):
        self.unbind("<Return>")
        self.configure(fg_color=MIST)
        for w in self.winfo_children():
            w.destroy()
        top = ctk.CTkFrame(self, fg_color=CHARCOAL, corner_radius=0, height=64)
        top.pack(fill="x")
        top.pack_propagate(False)
        ctk.CTkLabel(top, text="", image=logo("logo_dark.png", 42)).pack(side="left", padx=18)
        ctk.CTkButton(top, text="Sign out", width=90, fg_color="transparent", border_width=1, border_color=SLATE, text_color="#AEC3C8", hover_color=SLATE,
                      command=self.sign_out).pack(side="right", padx=16)
        chip = ctk.CTkFrame(top, fg_color=SLATE, corner_radius=16)
        chip.pack(side="right", padx=4)
        ctk.CTkLabel(chip, text=f"{user}   \u00b7   {role}   \u00b7   Oracle user {ora}", text_color=WHITE, font=ctk.CTkFont(size=12)).pack(padx=14, pady=5)
        self.statusbar = ctk.CTkLabel(self, text="", anchor="w", text_color=GREEN)
        self.statusbar.pack(side="bottom", fill="x", padx=14, pady=4)
        tabs = ctk.CTkTabview(self, command=lambda: self.set_status(""), fg_color=MIST, segmented_button_fg_color="#D5E3E4",
                              segmented_button_selected_color=TEAL, segmented_button_selected_hover_color=TEAL_DARK,
                              segmented_button_unselected_color="#D5E3E4", segmented_button_unselected_hover_color="#BFD6D8", text_color=CHARCOAL)
        tabs.pack(fill="both", expand=True, padx=10, pady=4)
        self.tabview = tabs
        self.screens = {}
        if pdb.MAP_VIEWS.get(ora):                   # live lot map first (bonus/sql/13_lot_map.sql), read only
            plms_lotmap.LotMapTab(tabs.add("Live map"), self.db, pdb.MAP_VIEWS[ora], self.set_status)
        for table, relation in pdb.SCREENS.get(ora, []):
            self.db.use_source(table, relation)
            self.screens[table] = TableTab(tabs.add(table.replace("_", " ").title()), self.db, table, self.set_status)
        for v in pdb.READ_ONLY_VIEWS.get(ora, []):
            ViewTab(tabs.add(v.replace("v_", "").replace("_", " ").capitalize()), self.db, v)
        if not self.screens and not pdb.READ_ONLY_VIEWS.get(ora):
            ctk.CTkLabel(tabs.add("No screens"), text="This role has no screens.").pack(pady=30)

    def set_status(self, text, ok=True):
        self.statusbar.configure(text=text, text_color=GREEN if ok else RED)

    def close_window(self):
        if self.db:
            self.db.close()
        self.destroy()

    def sign_out(self):
        self.login_view()


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
    env = {}
    p = os.path.join(root, ".env")
    if os.path.exists(p):
        env = dict(l.rstrip("\n").split("=", 1) for l in open(p) if "=" in l)
    # a person's Oracle password is never pre-filled: it is typed in the form
    app = App(env.get("DB_DSN", "localhost:1521/FREEPDB1"))
    if "--selftest" in sys.argv:
        app.after(2500, app.destroy)
    app.mainloop()


if __name__ == "__main__":
    main()
