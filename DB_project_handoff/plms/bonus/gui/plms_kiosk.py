"""Makany self-service parking kiosk (bonus): separate from the staff app (plms_gui.py).
Supports:
  1. First-time driver registration in Oracle + automatic Makany QR access pass generation & email delivery.
  2. Entry Gate (Scan QR): opens the QR scanner; gate stays closed until a valid QR pass is scanned and Oracle opens a PARKING_SESSION.
  3. Exit & Pay (Scan QR or Plate): opens the QR scanner (or accepts plate number), computes the exact stay fee via FN_EXIT_FEE,
     takes payment via PKG_KIOSK.PAY, closes the session, and only then opens the exit barrier.

Connects as the restricted Oracle user DEMO_KIOSK through KIOSK_GATE (password KIOSK_PWD in .env).
DEMO_KIOSK has no table privilege and can only call PKG_KIOSK (12_kiosk.sql) and read V_KIOSKS.
Run:   .venv/Scripts/python DB_project_handoff/plms/bonus/gui/plms_kiosk.py [--kiosk-id N]"""
import os
import sys
import tkinter as tk

import customtkinter as ctk
import oracledb
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plms_brand import (ASSETS, CHARCOAL, GREEN, MIST, RED, SLATE, TEAL, TEAL_DARK, TEAL_LIGHT, WHITE, fmt_time, logo, oracle_message)
from plms_kiosk_db import KioskDb
from plms_qr import issue_and_email_qr_pass_async, save_parking_pass
from plms_scanner import QRScannerDialog


def kiosk_text(e):
    """The sentence shown to a driver: PKG_KIOSK messages (ORA-2013x) as written; any other error becomes a fixed sentence (no database words on a public screen)."""
    m = oracle_message(e)
    return m.split(": ", 1)[-1] if m.startswith("ORA-2013") else "This kiosk cannot do that now. Please ask the cashier."


class Kiosk:
    """Self-service parking machine: QR Entry, QR Exit & Pay, Plate Pay, and First-Time Registration."""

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
        self._pass_img = None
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
        self.card = ctk.CTkFrame(app, fg_color=WHITE, corner_radius=22, width=820, height=560)
        self.card.place(relx=0.5, rely=0.54, anchor="center")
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

    # ------------------------------------------------------------------ Home screen
    def step_plate(self, message="", color=RED):
        self.clear()
        self.quote = None
        ctk.CTkLabel(self.card, text="Makany Self-Service Kiosk", font=ctk.CTkFont(size=32, weight="bold"), text_color=CHARCOAL).pack(pady=(26, 4))

        # Gate status indicator: always CLOSED until a valid scan (entry) or scan + payment (exit)
        pill = ctk.CTkFrame(self.card, fg_color="#FDECEC", corner_radius=14)
        pill.pack(pady=(2, 16))
        ctk.CTkLabel(pill, text="\u25cf  BARRIER CLOSED — Scan your QR pass to enter or exit", text_color=RED,
                     font=ctk.CTkFont(size=13, weight="bold")).pack(padx=16, pady=5)

        # Primary QR Gate Actions: Enter & Exit
        qr_row = ctk.CTkFrame(self.card, fg_color="transparent")
        qr_row.pack(pady=(2, 14))
        ctk.CTkButton(
            qr_row, text="Enter Parking\n(Scan QR Code)", width=270, height=78,
            font=ctk.CTkFont(size=18, weight="bold"), fg_color=TEAL, hover_color=TEAL_DARK,
            command=self.open_entry_scanner,
        ).pack(side="left", padx=10)
        ctk.CTkButton(
            qr_row, text="Exit & Pay\n(Scan QR Code)", width=270, height=78,
            font=ctk.CTkFont(size=18, weight="bold"), fg_color=CHARCOAL, hover_color=SLATE,
            command=self.open_exit_scanner,
        ).pack(side="left", padx=10)

        # Divider + Plate number lookup fallback
        ctk.CTkLabel(self.card, text="— or pay by vehicle plate number —", font=ctk.CTkFont(size=13), text_color=SLATE).pack(pady=(4, 8))
        plate_row = ctk.CTkFrame(self.card, fg_color="transparent")
        plate_row.pack(pady=(0, 8))
        self.plate = ctk.CTkEntry(plate_row, width=320, height=54, font=ctk.CTkFont(size=24, weight="bold"), justify="center",
                                  placeholder_text="e.g. ABC 1234", border_color=TEAL, border_width=2, fg_color=MIST)
        self.plate.pack(side="left", padx=(0, 10))
        self.plate.bind("<KeyRelease>", lambda _e: (self.plate.delete(15, "end") if len(self.plate.get()) > 15 else None))
        ctk.CTkButton(plate_row, text="Find my car", width=180, height=54, font=ctk.CTkFont(size=18, weight="bold"),
                      fg_color=TEAL, hover_color=TEAL_DARK, command=self.find).pack(side="left")

        self.msg = ctk.CTkLabel(self.card, text=message, text_color=color, font=ctk.CTkFont(size=14, weight="bold"), wraplength=700)
        self.msg.pack(pady=(8, 4))

        # First-time registration button
        bottom = ctk.CTkFrame(self.card, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=36, pady=(0, 18))
        ctk.CTkButton(
            bottom, text="First-Time Registration (Get QR Pass by Email)", width=380, height=44,
            font=ctk.CTkFont(size=15, weight="bold"), fg_color=TEAL_LIGHT, text_color=TEAL_DARK, hover_color="#CBE8E8",
            command=self.step_register,
        ).pack(pady=(0, 6))
        ctk.CTkLabel(bottom, text="Lost your ticket, or a problem? Please ask the cashier.", text_color=SLATE, font=ctk.CTkFont(size=12)).pack()

        self.plate.focus()
        self.app.bind("<Return>", lambda _e: self.find())
        self.start_timer()

    # ------------------------------------------------------------------ QR Entry Flow
    def open_entry_scanner(self):
        QRScannerDialog(
            self.app,
            title="Entry Gate — Scan QR Pass",
            subtitle="Scan your Makany QR code to record entry time and open the barrier",
            on_scan=self._handle_qr_entry,
        )

    def _refuse(self, text):
        """Show a refusal on the current screen; when that screen has no message label any more (for example after registration), go back to the first screen with the message."""
        lbl = getattr(self, "msg", None)
        try:
            if lbl is not None and lbl.winfo_exists():
                lbl.configure(text=text, text_color=RED)
                return
        except Exception:
            pass
        self.step_plate(text)

    def _handle_qr_entry(self, qr_payload):
        try:
            info = self.db.qr_enter(qr_payload, self.kiosk_id())
        except oracledb.DatabaseError as e:
            self.db.rollback()
            self._refuse(f"BARRIER REMAINS CLOSED: {kiosk_text(e)}")
            return
        self.step_entered(info)

    def step_entered(self, info):
        self.clear()
        ctk.CTkLabel(self.card, text="\u2714", font=ctk.CTkFont(size=78, weight="bold"), text_color=GREEN).pack(pady=(28, 0))
        ctk.CTkLabel(self.card, text="ENTRY BARRIER OPEN", font=ctk.CTkFont(size=32, weight="bold"), text_color=GREEN).pack()
        ctk.CTkLabel(self.card, text=f"Welcome, {info['driver_name']}!", font=ctk.CTkFont(size=20, weight="bold"), text_color=CHARCOAL).pack(pady=(6, 12))

        box = ctk.CTkFrame(self.card, fg_color=MIST, corner_radius=14)
        box.pack(pady=8, padx=90, fill="x")
        details = [
            ("Vehicle Plate", info["plate"]),
            ("Parking Lot", info["lot"]),
            ("Assigned Space", f"{info['zone']}  —  Space {info['space_no']}"),
            ("Entry Time", fmt_time(info["entry"])),
            ("Ticket Number", info["ticket_no"]),
        ]
        for lab, val in details:
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=24, pady=5)
            ctk.CTkLabel(row, text=lab, text_color=SLATE, font=ctk.CTkFont(size=15)).pack(side="left")
            ctk.CTkLabel(row, text=str(val), text_color=CHARCOAL, font=ctk.CTkFont(size=15, weight="bold")).pack(side="right")

        ctk.CTkLabel(self.card, text="Scan the same QR pass when leaving to calculate your fare and open the exit barrier.",
                     text_color=TEAL_DARK, font=ctk.CTkFont(size=14)).pack(pady=(14, 6))
        ctk.CTkButton(self.card, text="Done", width=220, height=48, font=ctk.CTkFont(size=17, weight="bold"),
                      fg_color=TEAL, hover_color=TEAL_DARK, command=self.step_plate).pack(pady=10)
        self.start_timer(15000)

    # ------------------------------------------------------------------ QR Exit & Pay Flow
    def open_exit_scanner(self):
        QRScannerDialog(
            self.app,
            title="Exit Gate — Scan QR Pass to Pay & Leave",
            subtitle="Scan your Makany QR code to calculate your stay fee",
            on_scan=self._handle_qr_exit,
        )

    def _handle_qr_exit(self, qr_payload):
        try:
            q = self.db.qr_quote(qr_payload, self.kiosk_id())
        except oracledb.DatabaseError as e:
            self._refuse(f"BARRIER REMAINS CLOSED: {kiosk_text(e)}")
            return
        self.quote, self.plate_text = q, q["plate"].upper()
        self.step_pay()

    # ------------------------------------------------------------------ Plate Lookup Flow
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
        header_txt = f"{self.plate_text}   ·   {q['driver_name']}" if q.get("driver_name") else self.plate_text
        ctk.CTkLabel(self.card, text=header_txt, font=ctk.CTkFont(size=26, weight="bold"), text_color=CHARCOAL, fg_color=TEAL_LIGHT, corner_radius=10,
                     height=52).pack(pady=(24, 6), padx=80, fill="x")
        space_part = f"   |   space {q['space_no']}" if q.get("space_no") else ""
        ctk.CTkLabel(self.card, text=f"{q['lot']}{space_part}   |   in at {fmt_time(q['entry'])}   |   parked {h} h {m:02d} min",
                     text_color=SLATE, font=ctk.CTkFont(size=14)).pack()

        box = ctk.CTkFrame(self.card, fg_color=MIST, corner_radius=14)
        box.pack(pady=14, padx=80, fill="x")
        for lab, val in (("Parking fee", q["fee"]), (f"{q['tax_name']} {q['tax_rate']:g}%", q["tax"])):
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=26, pady=(10, 0))
            ctk.CTkLabel(row, text=lab, text_color=SLATE, font=ctk.CTkFont(size=16)).pack(side="left")
            ctk.CTkLabel(row, text=f"{float(val):,.2f} {q['currency']}", font=ctk.CTkFont(size=16)).pack(side="right")
        tot = ctk.CTkFrame(box, fg_color="transparent")
        tot.pack(fill="x", padx=26, pady=(10, 14))
        ctk.CTkLabel(tot, text="Total Due", font=ctk.CTkFont(size=22, weight="bold"), text_color=CHARCOAL).pack(side="left")
        ctk.CTkLabel(tot, text=f"{float(q['total']):,.2f} {q['currency']}", font=ctk.CTkFont(size=30, weight="bold"), text_color=TEAL_DARK).pack(side="right")

        if float(q["total"]) == 0:
            ctk.CTkLabel(self.card, text="Nothing to pay: your stay is covered.", font=ctk.CTkFont(size=18), text_color=GREEN).pack(pady=4)
            ctk.CTkButton(self.card, text="Confirm Exit & Open Barrier", width=420, height=58, font=ctk.CTkFont(size=20, weight="bold"),
                          fg_color=TEAL, hover_color=TEAL_DARK, command=lambda: self.pay("CARD")).pack(pady=6)
        else:
            ctk.CTkLabel(self.card, text="\u25cf  EXIT BARRIER CLOSED — Complete payment below to open",
                         font=ctk.CTkFont(size=13, weight="bold"), text_color=RED).pack(pady=(2, 6))
            bar = ctk.CTkFrame(self.card, fg_color="transparent")
            bar.pack(pady=4)
            _id, _lot, takes_cash, takes_card = self.kiosks[self.names.index(self.which.get())]
            for txt, meth in (("Pay by card", "CARD"), ("Pay cash", "CASH"), ("Wallet", "WALLET")):
                if (meth == "CASH" and takes_cash != "Y") or (meth != "CASH" and takes_card != "Y"):
                    continue
                ctk.CTkButton(bar, text=txt, width=200, height=56, font=ctk.CTkFont(size=18, weight="bold"), fg_color=TEAL, hover_color=TEAL_DARK,
                              command=lambda m=meth: self.pay(m)).pack(side="left", padx=8)

        self.msg = ctk.CTkLabel(self.card, text=message, text_color=RED, wraplength=660, font=ctk.CTkFont(size=14))
        self.msg.pack(pady=6)
        ctk.CTkButton(self.card, text="Back", width=120, fg_color="transparent", text_color=SLATE, hover_color=MIST,
                      command=self.step_plate).pack(side="bottom", pady=12)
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
                self.msg.configure(text=f"BARRIER REMAINS CLOSED: {text}")
            return
        self.step_done(pid, total)

    def step_done(self, pid, total):
        self.clear()
        q = self.quote
        ctk.CTkLabel(self.card, text="\u2714", font=ctk.CTkFont(size=86, weight="bold"), text_color=GREEN).pack(pady=(36, 0))
        ctk.CTkLabel(self.card, text="EXIT BARRIER OPEN", font=ctk.CTkFont(size=34, weight="bold"), text_color=GREEN).pack()
        ctk.CTkLabel(self.card, text="Thank you for parking with Makany!", font=ctk.CTkFont(size=20, weight="bold"), text_color=CHARCOAL).pack(pady=(4, 6))
        paid = f"Paid {float(total):,.2f} {q['currency']}   |   receipt no. {pid}" if pid else "No payment needed"
        ctk.CTkLabel(self.card, text=paid, font=ctk.CTkFont(size=18), text_color=SLATE).pack(pady=8)
        ctk.CTkLabel(self.card, text="The exit barrier is now open. Drive safely!", font=ctk.CTkFont(size=17), text_color=TEAL_DARK).pack(pady=2)
        ctk.CTkButton(self.card, text="Back to Home", width=240, height=50, font=ctk.CTkFont(size=18, weight="bold"), fg_color=TEAL, hover_color=TEAL_DARK,
                      command=self.step_plate).pack(pady=24)
        self.start_timer(12000)

    # ------------------------------------------------------------------ First-Time Registration Flow
    def step_register(self, message=""):
        self.clear()
        ctk.CTkLabel(self.card, text="First-Time Driver Registration", font=ctk.CTkFont(size=28, weight="bold"), text_color=CHARCOAL).pack(pady=(22, 2))
        ctk.CTkLabel(self.card, text="Register once and receive your personal Makany QR Access Pass by email automatically.",
                     font=ctk.CTkFont(size=14), text_color=SLATE).pack(pady=(0, 14))

        form = ctk.CTkFrame(self.card, fg_color=MIST, corner_radius=14)
        form.pack(padx=70, pady=4, fill="x")

        fields = [
            ("First Name *", "first_name", "e.g. Kareem"),
            ("Last Name *", "last_name", "e.g. Hassan"),
            ("Email Address *", "email", "name@example.com"),
            ("Mobile Phone *", "phone", "e.g. 010 1234 5678"),
            ("Vehicle Plate *", "plate", "e.g. CAI 4821"),
            ("Vehicle Color", "color", "e.g. White"),
            ("National ID (optional)", "national_id", "10 or 14 digits"),
        ]
        self.reg_entries = {}
        for idx, (label, key, ph) in enumerate(fields):
            r, c = divmod(idx, 2)
            cell = ctk.CTkFrame(form, fg_color="transparent")
            cell.grid(row=r, column=c, padx=16, pady=8, sticky="ew")
            form.grid_columnconfigure(c, weight=1)
            ctk.CTkLabel(cell, text=label, text_color=SLATE, font=ctk.CTkFont(size=12, weight="bold"), anchor="w").pack(fill="x")
            e = ctk.CTkEntry(cell, height=40, placeholder_text=ph, fg_color=WHITE, border_color="#CBD5D8")
            e.pack(fill="x", pady=(2, 0))
            self.reg_entries[key] = e

        self.msg = ctk.CTkLabel(self.card, text=message, text_color=RED, font=ctk.CTkFont(size=13, weight="bold"), wraplength=660)
        self.msg.pack(pady=(8, 4))

        btns = ctk.CTkFrame(self.card, fg_color="transparent")
        btns.pack(pady=8)
        ctk.CTkButton(btns, text="Register & Email My QR Pass", width=300, height=50, font=ctk.CTkFont(size=17, weight="bold"),
                      fg_color=TEAL, hover_color=TEAL_DARK, command=self.submit_registration).pack(side="left", padx=8)
        ctk.CTkButton(btns, text="Cancel", width=120, height=50, fg_color="transparent", border_width=1, border_color=SLATE,
                      text_color=SLATE, hover_color=MIST, command=self.step_plate).pack(side="left", padx=8)
        self.reg_entries["first_name"].focus()
        self.app.bind("<Return>", lambda _e: self.submit_registration())
        self.start_timer(120000)

    def submit_registration(self):
        vals = {k: e.get().strip() for k, e in self.reg_entries.items()}
        try:
            res = self.db.register_driver(
                vals["first_name"], vals["last_name"], vals["email"], vals["national_id"], vals["phone"],
                vals["plate"], vals["color"], self.kiosk_id()
            )
        except oracledb.DatabaseError as e:
            self.db.rollback()
            self.msg.configure(text=kiosk_text(e), text_color=RED)
            return

        driver_name = f"{vals['first_name']} {vals['last_name']}".strip()
        try:
            pass_path = save_parking_pass(res["customer_id"], driver_name, res["plate"], qr_payload=res["qr_code"])
        except Exception:                      # the customer is already saved: show the registration screen without the picture, never leave the form open
            pass_path = None
        self.step_registered(res, driver_name, vals["email"], pass_path)

    def step_registered(self, res, driver_name, email, pass_path):
        self.clear()
        ctk.CTkLabel(self.card, text="Registration Complete!", font=ctk.CTkFont(size=28, weight="bold"), text_color=GREEN).pack(pady=(18, 2))
        ctk.CTkLabel(self.card, text=f"{driver_name}   ·   Plate {res['plate']}   ·   Customer #{res['customer_id']}",
                     font=ctk.CTkFont(size=15, weight="bold"), text_color=CHARCOAL).pack(pady=(0, 8))

        # Show QR pass preview on screen
        try:
            pil = Image.open(pass_path)
            pil.thumbnail((220, 305))
            self._pass_img = ctk.CTkImage(light_image=pil, dark_image=pil, size=pil.size)
            ctk.CTkLabel(self.card, text="", image=self._pass_img).pack(pady=4)
        except Exception:
            ctk.CTkLabel(self.card, text=f"QR Code: {res['qr_code']}", font=ctk.CTkFont(size=16, weight="bold"), text_color=TEAL_DARK).pack(pady=20)

        mail_lbl = ctk.CTkLabel(self.card, text=f"Sending QR pass email automatically to {email}...",
                                font=ctk.CTkFont(size=14, weight="bold"), text_color=TEAL_DARK, wraplength=680)
        mail_lbl.pack(pady=(8, 4))

        mail_result = {}

        def _on_mail_done(ok, _path, status_msg):         # runs in the worker thread: it only stores the result, Tkinter is touched by the main thread below
            mail_result["r"] = (ok, status_msg)

        def _poll_mail():
            try:
                if not mail_lbl.winfo_exists():
                    return
                if "r" in mail_result:
                    ok, status_msg = mail_result["r"]
                    mail_lbl.configure(text=status_msg, text_color=GREEN if ok else SLATE)
                else:
                    self.app.after(300, _poll_mail)
            except Exception:
                pass

        issue_and_email_qr_pass_async(res["customer_id"], driver_name, email, res["plate"], qr_payload=res["qr_code"], callback=_on_mail_done)
        self.app.after(300, _poll_mail)

        btns = ctk.CTkFrame(self.card, fg_color="transparent")
        btns.pack(pady=10)
        ctk.CTkButton(btns, text="Enter Parking Now with This Pass", width=290, height=46, font=ctk.CTkFont(size=15, weight="bold"),
                      fg_color=TEAL, hover_color=TEAL_DARK, command=lambda: self._handle_qr_entry(res["qr_code"])).pack(side="left", padx=8)
        ctk.CTkButton(btns, text="Back to Home", width=150, height=46, fg_color=SLATE, hover_color=CHARCOAL,
                      command=self.step_plate).pack(side="left", padx=8)
        self.start_timer(45000)


class KioskApp(ctk.CTk):
    def __init__(self, db, kiosk_id=None):
        super().__init__()
        self.title("Makany: self-service parking kiosk")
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
