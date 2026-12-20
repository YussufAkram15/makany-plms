"""Live lot map for the Makany staff app (bonus enhancement).
Draws every parking space of the chosen lot as a coloured tile, grouped by level and zone, and refreshes itself every 30 seconds.
The status of each tile comes from Oracle (view V_LOT_MAP / V_MGR_LOT_MAP, which call fn_space_status), never from this code,
so the map shows exactly what the business rules see.  Read only: clicking a tile shows its details, nothing is written."""
import datetime as dt

import customtkinter as ctk

from plms_brand import CHARCOAL, MIST, SLATE, WHITE

REFRESH_MS = 30_000

# status -> (tile colour, text colour, label for the legend)
STATUS = {
    "AVAILABLE":      ("#2FB67C", WHITE, "Free"),
    "OCCUPIED":       ("#D9534F", WHITE, "Occupied"),
    "RESERVED":       ("#F0B429", CHARCOAL, "Reserved"),
    "BLOCKED":        ("#7B8794", WHITE, "Blocked"),
    "OUT_OF_SERVICE": ("#3E4C59", WHITE, "Out of service"),
}


def twelve_hour(t):
    """8:05 PM style (the project shows times in 12-hour format)."""
    if not isinstance(t, dt.datetime):
        return ""
    return t.strftime("%I:%M %p").lstrip("0")


def duration(minutes):
    if minutes is None:
        return ""
    minutes = int(minutes)
    return f"{minutes // 60} h {minutes % 60:02d} m" if minutes >= 60 else f"{minutes} m"


class LotMapTab:
    def __init__(self, parent, db, view, status):
        self.db, self.view, self.status = db, view, status
        self.parent = parent
        self.rows = []
        self.lot = None
        self.job = None

        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.pack(fill="x", padx=6, pady=(4, 0))
        self.lots = ctk.CTkSegmentedButton(bar, values=["-"], command=self.choose_lot)
        self.lots.pack(side="left")
        ctk.CTkButton(bar, text="Refresh", width=90, command=self.refresh).pack(side="right")
        self.updated = ctk.CTkLabel(bar, text="", text_color=SLATE)
        self.updated.pack(side="right", padx=10)

        self.legend = ctk.CTkFrame(parent, fg_color="transparent")
        self.legend.pack(fill="x", padx=6, pady=4)

        body = ctk.CTkFrame(parent, fg_color="transparent")
        body.pack(fill="both", expand=True)
        self.grid = ctk.CTkScrollableFrame(body, fg_color=MIST)
        self.grid.pack(side="left", fill="both", expand=True, padx=(6, 3), pady=4)
        self.detail = ctk.CTkFrame(body, fg_color=WHITE, width=260, corner_radius=10)
        self.detail.pack(side="right", fill="y", padx=(3, 6), pady=4)
        self.detail.pack_propagate(False)
        self.detail_text = ctk.CTkLabel(self.detail, text="Click a space to see its details.", justify="left", anchor="nw",
                                        wraplength=230, text_color=CHARCOAL)
        self.detail_text.pack(fill="both", expand=True, padx=14, pady=14)

        parent.bind("<Destroy>", self.stop, add="+")
        self.refresh()

    # ------------------------------------------------------------------ data
    def refresh(self):
        if self.job:
            self.parent.after_cancel(self.job)
            self.job = None
        self.job = self.parent.after(REFRESH_MS, self.refresh)       # schedule first: one failed refresh must not stop the map for good
        try:
            names, rows = self.db.view_rows(self.view)
        except Exception as e:                       # Oracle's own message, as on every other screen
            self.status(str(e).split("\n")[0], ok=False)
            return
        self.rows = [dict(zip(names, r)) for r in rows]
        lots = sorted({r["lot_name"] for r in self.rows})
        if not lots:
            self.status("No spaces visible for this account.", ok=False)
            return
        self.lots.configure(values=lots)
        if self.lot not in lots:
            self.lot = lots[0]
        self.lots.set(self.lot)
        self.draw()
        self.updated.configure(text="Updated " + twelve_hour(dt.datetime.now()))
        self.status("")

    def stop(self, _evt=None):
        if self.job:
            try:
                self.parent.after_cancel(self.job)
            except Exception:
                pass
            self.job = None

    def choose_lot(self, name):
        self.lot = name
        self.draw()

    # ------------------------------------------------------------------ drawing
    def draw(self):
        for w in self.grid.winfo_children() + self.legend.winfo_children():
            w.destroy()
        rows = [r for r in self.rows if r["lot_name"] == self.lot]

        counts = {k: 0 for k in STATUS}
        for r in rows:
            counts[r["live_status"]] = counts.get(r["live_status"], 0) + 1
        for key, (fill, fg, label) in STATUS.items():
            chip = ctk.CTkFrame(self.legend, fg_color=fill, corner_radius=12)
            chip.pack(side="left", padx=3)
            ctk.CTkLabel(chip, text=f"{label}  {counts.get(key, 0)}", text_color=fg, font=ctk.CTkFont(size=12, weight="bold")).pack(padx=10, pady=3)
        free = counts.get("AVAILABLE", 0)
        ctk.CTkLabel(self.legend, text=f"{free} of {len(rows)} free", text_color=CHARCOAL,
                     font=ctk.CTkFont(size=13, weight="bold")).pack(side="right", padx=6)

        levels = sorted({(r["level_number"], r["level_name"]) for r in rows})
        for number, name in levels:
            ctk.CTkLabel(self.grid, text=name, text_color=CHARCOAL, anchor="w",
                         font=ctk.CTkFont(size=15, weight="bold")).pack(fill="x", padx=6, pady=(10, 2))
            for zone in sorted({r["zone_code"] for r in rows if r["level_number"] == number}):
                card = ctk.CTkFrame(self.grid, fg_color=WHITE, corner_radius=10)
                card.pack(fill="x", padx=6, pady=4)
                ctk.CTkLabel(card, text=f"Zone {zone}", text_color=SLATE, anchor="w").pack(fill="x", padx=10, pady=(6, 0))
                tiles = ctk.CTkFrame(card, fg_color="transparent")
                tiles.pack(fill="x", padx=6, pady=6)
                spaces = sorted((r for r in rows if r["level_number"] == number and r["zone_code"] == zone), key=lambda r: r["space_number"])
                for i, r in enumerate(spaces):
                    self.tile(tiles, r).grid(row=i // 6, column=i % 6, padx=4, pady=4)

    def tile(self, parent, r):
        fill, fg, _ = STATUS.get(r["live_status"], ("#CBD2D9", CHARCOAL, r["live_status"]))
        who = r.get("plate_number") or (f"vehicle {r['vehicle_id']}" if r.get("vehicle_id") else "")
        text = r["space_number"] + (f"\n{who}\n{duration(r['minutes_parked'])}" if r["parking_session_id"] else "\n" + STATUS.get(r["live_status"], ("", "", ""))[2])
        return ctk.CTkButton(parent, text=text, width=112, height=74, corner_radius=8, fg_color=fill, hover_color=SLATE,
                             text_color=fg, font=ctk.CTkFont(size=12, weight="bold"), command=lambda r=r: self.show(r))

    def show(self, r):
        lines = [f"Space {r['space_number']}", f"{r['lot_name']}", f"{r['level_name']}, zone {r['zone_code']}", "",
                 f"Status: {STATUS.get(r['live_status'], ('', '', r['live_status']))[2]}"]
        if r["parking_session_id"]:
            who = r.get("plate_number") or f"vehicle {r.get('vehicle_id')}"
            lines += [f"Car: {who}", f"In since: {twelve_hour(r['entry_time'])}", f"Parked: {duration(r['minutes_parked'])}",
                      f"Session: {r['parking_session_id']}"]
        self.detail_text.configure(text="\n".join(lines))
