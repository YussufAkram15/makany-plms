"""Makany pay-on-foot kiosk (bonus): its own small program, separate from the staff app (plms_gui.py).
A driver types the plate, sees the fee and pays; nobody signs in.  The kiosk connects as the Oracle user DEMO_KIOSK through its OWN gateway user KIOSK_GATE
(password KIOSK_PWD in the kiosk machine's .env); DEMO_KIOSK has no table privilege and can only call PKG_KIOSK (12_kiosk.sql).  This program contains no staff screens
and no staff login code.
Run:   .venv/bin/python bonus/gui/plms_kiosk.py [--kiosk-id N]      (database must be running: ./db-on.sh; N = the device id of the kiosk, see V_KIOSKS)"""
import os
import sys
import tkinter as tk

import customtkinter as ctk
import oracledb

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plms_brand import (ASSETS, CHARCOAL, GREEN, MIST, RED, SLATE, TEAL, TEAL_DARK, TEAL_LIGHT, WHITE, fmt_time, logo, oracle_message)
from plms_kiosk_db import KioskDb


def kiosk_text(e):
    """The sentence shown to a driver: PKG_KIOSK messages (ORA-2013x) as written; any other error becomes a fixed sentence (no database words on a public screen)."""
    m = oracle_message(e)
    return m.split(": ", 1)[-1] if m.startswith("ORA-2013") else "This kiosk cannot do that now. Please ask the cashier."


class Kiosk:
    """The pay-on-foot screens: plate, fee, pay.  Nobody signs in; the connection is the restricted Oracle user DEMO_KIOSK (PKG_KIOSK only)."""

    IDLE_MS = 60000            # a screen left alone for a minute goes back to the start (the next driver must not see a plate and a fee)

    def __init__(self, app, db, kiosk_id=None):
        self.app, self.db = app, db
        self.kiosks = db.kiosks()                       # (id, lot, accepts_cash, accepts_card)
        if kiosk_id is not None:                        # a real kiosk is bound to its own device
            self.kiosks = [k for k in self.kiosks if k[0] == kiosk_id]
        if not self.kiosks:
            raise ValueError("No active payment kiosk found for this setting.")
        self.quote = None
        self.timer = None
        self.timer_ms = self.IDLE_MS
        app.bind_all("<Key>", self.activity, add="+")
        app.bind_all("<Button-1>", self.activity, add="+")
        for w in app.winfo_children():
            w.destroy()
        app.configure(fg_color=CHARCOAL)
        top = ctk.CTkFrame(app, fg_color="transparent")
        top.pack(fill="x", padx=24, pady=(14, 0))
        ctk.CTkLabel(top, text="", image=logo("logo_dark.png", 52)).pack(side="left")
        self.names = [f"{lot}  (kiosk {kid})" for kid, lot, _c, _d in self.kiosks]
        self.which = ctk.CTkOptionMenu(top, values=self.names, width=260, fg_color=SLATE, button_color=TEAL_DARK, button_hover_color=TEAL,
                                       state="disabled" if kiosk_id is not None else "normal")
        self.which.pack(side="right", padx=12)
        ctk.CTkLabel(top, text="This kiosk:", text_color="#AEC3C8").pack(side="right")
        self.card = ctk.CTkFrame(app, fg_color=WHITE, corner_radius=22, width=760, height=520)
        self.card.place(relx=0.5, rely=0.55, anchor="center")
        self.card.pack_propagate(False)
        self.step_plate()

    def clear(self):
        if self.timer:                                  # a pending reset of an earlier screen must never fire on the next driver's screen
            self.app.after_cancel(self.timer)
            self.timer = None
        for w in self.card.winfo_children():
            w.destroy()

    def start_timer(self, ms=None):
        self.timer_ms = ms or self.IDLE_MS
        self.timer = self.app.after(self.timer_ms, self.step_plate)

    def activity(self, _evt=None):
        """A key or click restarts the idle countdown, so a driver who is still typing or reading is not thrown back to the first screen."""
        if self.timer:
            self.app.after_cancel(self.timer)
            self.timer = self.app.after(self.timer_ms, self.step_plate)

    def kiosk_id(self):
        return self.kiosks[self.names.index(self.which.get())][0]      # never empty: __init__ refuses to open without a kiosk

    def step_plate(self, message="", color=RED):
        self.clear()
        self.quote = None
        ctk.CTkLabel(self.card, text="Pay for your parking", font=ctk.CTkFont(size=34, weight="bold"), text_color=CHARCOAL).pack(pady=(44, 4))
        ctk.CTkLabel(self.card, text="Type the plate number of your car", font=ctk.CTkFont(size=16), text_color=SLATE).pack()
        self.plate = ctk.CTkEntry(self.card, width=420, height=70, font=ctk.CTkFont(size=34, weight="bold"), justify="center", placeholder_text="e.g. ABC 1234",
                                  border_color=TEAL, border_width=2, fg_color=MIST)
        self.plate.pack(pady=(26, 12))
        self.plate.bind("<KeyRelease>", lambda _e: (self.plate.delete(15, "end") if len(self.plate.get()) > 15 else None))      # a plate is never longer than this
        ctk.CTkButton(self.card, text="Find my car", width=420, height=58, font=ctk.CTkFont(size=20, weight="bold"), fg_color=TEAL, hover_color=TEAL_DARK,
                      command=self.find).pack(pady=6)
        self.msg = ctk.CTkLabel(self.card, text=message, text_color=color, font=ctk.CTkFont(size=15), wraplength=620)
        self.msg.pack(pady=14)
        ctk.CTkLabel(self.card, text="Lost your ticket, or a problem? Please ask the cashier.", text_color=SLATE).pack(side="bottom", pady=18)
        self.plate.focus()
        self.app.bind("<Return>", lambda _e: self.find())
        self.start_timer()

    def find(self):
        plate = self.plate.get().strip()
        try:
            q = self.db.kiosk_quote(plate)
        except oracledb.DatabaseError as e:
            self.msg.configure(text=kiosk_text(e), text_color=RED)
            return
        self.quote, self.plate_text = q, plate.upper()
        self.step_pay()

    def step_pay(self, message=""):
        q = self.quote
        self.clear()
        h, m = divmod(int(q["minutes"] or 0), 60)
        ctk.CTkLabel(self.card, text=self.plate_text, font=ctk.CTkFont(size=30, weight="bold"), text_color=CHARCOAL, fg_color=TEAL_LIGHT, corner_radius=10,
                     width=240, height=54).pack(pady=(30, 6))
        ctk.CTkLabel(self.card, text=f"{q['lot']}   |   in at {fmt_time(q['entry'])}   |   parked {h} h {m:02d} min", text_color=SLATE, font=ctk.CTkFont(size=15)).pack()
        box = ctk.CTkFrame(self.card, fg_color=MIST, corner_radius=14)
        box.pack(pady=18, padx=80, fill="x")
        for lab, val in (("Parking fee", q["fee"]), (f"{q['tax_name']} {q['tax_rate']:g}%", q["tax"])):
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=26, pady=(10, 0))
            ctk.CTkLabel(row, text=lab, text_color=SLATE, font=ctk.CTkFont(size=16)).pack(side="left")
            ctk.CTkLabel(row, text=f"{float(val):,.2f} {q['currency']}", font=ctk.CTkFont(size=16)).pack(side="right")
        tot = ctk.CTkFrame(box, fg_color="transparent")
        tot.pack(fill="x", padx=26, pady=(10, 14))
        ctk.CTkLabel(tot, text="Total", font=ctk.CTkFont(size=22, weight="bold"), text_color=CHARCOAL).pack(side="left")
        ctk.CTkLabel(tot, text=f"{float(q['total']):,.2f} {q['currency']}", font=ctk.CTkFont(size=30, weight="bold"), text_color=TEAL_DARK).pack(side="right")
        if float(q["total"]) == 0:
            ctk.CTkLabel(self.card, text="Nothing to pay: your stay is covered.", font=ctk.CTkFont(size=18), text_color=GREEN).pack(pady=4)
            ctk.CTkButton(self.card, text="Open the barrier", width=420, height=58, font=ctk.CTkFont(size=20, weight="bold"), fg_color=TEAL, hover_color=TEAL_DARK,
                          command=lambda: self.pay("CARD")).pack(pady=6)
        else:
            bar = ctk.CTkFrame(self.card, fg_color="transparent")
            bar.pack(pady=6)
            _id, _lot, takes_cash, takes_card = self.kiosks[self.names.index(self.which.get())]     # the buttons this kiosk really accepts (card and wallet need the card reader)
            for txt, meth in (("Pay by card", "CARD"), ("Pay cash", "CASH"), ("Wallet", "WALLET")):
                if (meth == "CASH" and takes_cash != "Y") or (meth != "CASH" and takes_card != "Y"):
                    continue
                ctk.CTkButton(bar, text=txt, width=200, height=58, font=ctk.CTkFont(size=18, weight="bold"), fg_color=TEAL, hover_color=TEAL_DARK,
                              command=lambda m=meth: self.pay(m)).pack(side="left", padx=8)
        self.msg = ctk.CTkLabel(self.card, text=message, text_color=RED, wraplength=620, font=ctk.CTkFont(size=14))
        self.msg.pack(pady=8)
        ctk.CTkButton(self.card, text="Back", width=120, fg_color="transparent", text_color=SLATE, hover_color=MIST, command=self.step_plate).pack(side="bottom", pady=14)
        self.app.bind("<Return>", lambda _e: None)
        self.start_timer()

    def pay(self, method):
        try:
            pid, total = self.db.kiosk_pay(self.plate_text, self.kiosk_id(), method, self.quote["total"])
        except oracledb.DatabaseError as e:
            self.db.rollback()
            text = kiosk_text(e)
            if "went up" in text:                                   # show the new fee
                try:
                    self.quote = self.db.kiosk_quote(self.plate_text)
                except oracledb.DatabaseError:
                    pass
                self.step_pay(text)
            else:
                self.msg.configure(text=text)
            return
        self.step_done(pid, total)

    def step_done(self, pid, total):
        self.clear()
        q = self.quote
        ctk.CTkLabel(self.card, text="\u2714", font=ctk.CTkFont(size=90, weight="bold"), text_color=GREEN).pack(pady=(40, 0))
        ctk.CTkLabel(self.card, text="Thank you!", font=ctk.CTkFont(size=38, weight="bold"), text_color=CHARCOAL).pack()
        paid = f"Paid {float(total):,.2f} {q['currency']}   |   receipt no. {pid}" if pid else "No payment needed"
        ctk.CTkLabel(self.card, text=paid, font=ctk.CTkFont(size=18), text_color=SLATE).pack(pady=8)
        ctk.CTkLabel(self.card, text="The barrier will open. Drive safely.", font=ctk.CTkFont(size=18), text_color=TEAL_DARK).pack(pady=2)
        ctk.CTkButton(self.card, text="New payment", width=240, height=50, font=ctk.CTkFont(size=18, weight="bold"), fg_color=TEAL, hover_color=TEAL_DARK,
                      command=self.step_plate).pack(pady=26)
        self.start_timer(12000)


class KioskApp(ctk.CTk):
    def __init__(self, db, kiosk_id=None):
        super().__init__()
        self.title("Makany: pay for your parking")
        self.geometry("1280x720")
        try:
            self.iconphoto(True, tk.PhotoImage(file=os.path.join(ASSETS, "icon.png")))
        except tk.TclError:
            pass
        self.db = db
        try:
            self.kiosk = Kiosk(self, db, kiosk_id=kiosk_id)
        except Exception:
            super().destroy()                          # no half-built window is left behind when there is no kiosk to run
            raise

    def destroy(self):
        self.db.close()
        super().destroy()


def main():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
    env = {}
    p = os.path.join(root, ".env")
    if os.path.exists(p):
        env = dict(l.rstrip("\n").split("=", 1) for l in open(p) if "=" in l)
    kid = int(sys.argv[sys.argv.index("--kiosk-id") + 1]) if "--kiosk-id" in sys.argv else None
    db = None
    try:
        db = KioskDb(env.get("KIOSK_PWD", ""), env.get("DB_DSN", "localhost:1521/FREEPDB1"))
        app = KioskApp(db, kid)
    except (oracledb.DatabaseError, ValueError) as e:
        print("kiosk:", e)
        if db:
            db.close()                                  # no kiosk to run: do not keep the Oracle session open behind the "out of service" screen
        root_w = ctk.CTk()
        root_w.title("Makany kiosk")
        root_w.geometry("1280x720")
        ctk.CTkLabel(root_w, text="This kiosk is out of service.\nPlease ask the cashier.", font=ctk.CTkFont(size=28, weight="bold"), text_color=CHARCOAL).pack(expand=True)
        app = root_w
    if "--selftest" in sys.argv:
        app.after(2500, app.destroy)
    app.mainloop()


if __name__ == "__main__":
    main()
