"""Makany brand for the GUIs: colors, logo images and table styles.  Used by the staff app (plms_gui.py) and the kiosk app (plms_kiosk.py)."""
import os
import tkinter  # noqa: F401  (ttk needs it loaded)
from tkinter import ttk

import customtkinter as ctk
from PIL import Image

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

# ---- Makany brand: teal and charcoal
TEAL, TEAL_DARK, TEAL_LIGHT = "#0FA3A3", "#0B7C7C", "#E3F4F4"
CHARCOAL, SLATE, MIST, WHITE = "#1F2933", "#52606D", "#F4F7F7", "#FFFFFF"
RED, GREEN = "#C0392B", "#1E8E5A"
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def logo(name, height):
    """A logo image from assets/ at the given height (keeps the proportions)."""
    im = Image.open(os.path.join(ASSETS, name))
    return ctk.CTkImage(light_image=im, dark_image=im, size=(round(im.width * height / im.height), height))


def style_tables():
    st = ttk.Style()
    st.theme_use("clam")
    st.configure("Treeview", rowheight=26, font=("Roboto", 10), background=WHITE, fieldbackground=WHITE, foreground=CHARCOAL, borderwidth=0)
    st.configure("Treeview.Heading", background=CHARCOAL, foreground=WHITE, font=("Roboto", 10, "bold"), relief="flat", padding=(6, 5))
    st.map("Treeview", background=[("selected", TEAL)], foreground=[("selected", WHITE)])
    st.map("Treeview.Heading", background=[("active", SLATE)])
    st.configure("Vertical.TScrollbar", background=MIST, troughcolor=MIST, arrowcolor=SLATE)
    st.configure("Horizontal.TScrollbar", background=MIST, troughcolor=MIST, arrowcolor=SLATE)


def zebra(tree):
    tree.tag_configure("odd", background="#F1F6F6")
    tree.tag_configure("even", background=WHITE)


def fmt_time(t):
    """12-hour display, e.g. 18 Dec 2026, 6:43 PM."""
    return t.strftime("%d %b %Y, ") + t.strftime("%I:%M %p").lstrip("0") if t else ""


PLAIN = {"ORA-00001": "That value already exists (it must be unique)", "ORA-01400": "A required field is empty", "ORA-01438": "A number has too many digits",
         "ORA-12899": "A text is too long for its field", "ORA-02290": "A value breaks a rule of the table", "ORA-02291": "A linked record does not exist (check the number of the other table)",
         "ORA-02292": "Other records still use this row, so it cannot be deleted", "ORA-01031": "Your role is not allowed to do this", "ORA-00942": "Your role cannot see this table",
         "ORA-01407": "A required field cannot be emptied", "ORA-01722": "A number was expected", "ORA-01861": "A date does not match the expected form"}


def oracle_message(e):
    """First line of an Oracle error; the common constraint errors are put in plain words (the technical text follows in brackets)."""
    msg = str(e.args[0].message if getattr(e, "args", None) and hasattr(e.args[0], "message") else e).strip().split("\n")[0]
    code = msg[:9]
    return f"{PLAIN[code]}  [{msg}]" if code in PLAIN else msg
