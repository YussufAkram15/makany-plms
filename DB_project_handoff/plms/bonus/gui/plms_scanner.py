"""Makany QR Code Scanner dialog for CustomTkinter (bonus).
Opens the device webcam via OpenCV (cv2.QRCodeDetector) for live QR scanning,
with built-in fallback to scan a QR PNG/JPG image file or accept keyboard/USB-scanner input."""
import os
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image

try:
    import cv2
except ImportError:
    cv2 = None

from plms_brand import CHARCOAL, GREEN, MIST, RED, SLATE, TEAL, TEAL_DARK, WHITE
from plms_qr import PASS_DIR, parse_qr_payload


def decode_qr_from_image(image_path):
    """Decode a QR code from an image file on disk. Returns normalized payload string or ''."""
    if cv2 is None:
        raise RuntimeError("opencv-python is not installed. Run: pip install opencv-python")
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not open image file: {image_path}")
    detector = cv2.QRCodeDetector()
    data, _pts, _ = detector.detectAndDecode(img)
    return parse_qr_payload(data) if data else ""


class QRScannerDialog(ctk.CTkToplevel):
    """Modal dialog that scans a Makany QR pass via webcam, image file, or USB/manual input."""

    def __init__(self, parent, title="Scan Makany QR Pass", subtitle="Hold your QR pass in front of the camera", on_scan=None):
        super().__init__(parent)
        self.title(title)
        self.geometry("680x620")
        self.resizable(False, False)
        self.configure(fg_color=CHARCOAL)
        self.transient(parent)
        self.grab_set()

        self.on_scan = on_scan
        self.result = None
        self.cap = None
        self.detector = cv2.QRCodeDetector() if cv2 is not None else None
        self.running = False
        self._photo = None
        self._after_id = None

        ctk.CTkLabel(self, text=title, font=ctk.CTkFont(size=22, weight="bold"), text_color=WHITE).pack(pady=(16, 2))
        ctk.CTkLabel(self, text=subtitle, font=ctk.CTkFont(size=13), text_color="#AEC3C8").pack(pady=(0, 10))

        # Camera viewport
        self.cam_frame = ctk.CTkFrame(self, fg_color="#071114", corner_radius=14, width=560, height=340)
        self.cam_frame.pack(pady=6)
        self.cam_frame.pack_propagate(False)
        self.cam_label = ctk.CTkLabel(self.cam_frame, text="Starting camera...", text_color="#AEC3C8", font=ctk.CTkFont(size=15))
        self.cam_label.pack(expand=True, fill="both")

        self.status_lbl = ctk.CTkLabel(self, text="Waiting for QR code...", text_color="#AEC3C8", font=ctk.CTkFont(size=13))
        self.status_lbl.pack(pady=(6, 4))

        # Alternative input row: Scan from image file + USB scanner / manual entry
        alt = ctk.CTkFrame(self, fg_color="#162B31", corner_radius=12)
        alt.pack(fill="x", padx=32, pady=(4, 10))

        row1 = ctk.CTkFrame(alt, fg_color="transparent")
        row1.pack(fill="x", padx=14, pady=(10, 6))
        self.manual_entry = ctk.CTkEntry(
            row1, placeholder_text="Or scan with USB reader / paste MAKANY-QR|id|plate...",
            height=38, fg_color=WHITE, text_color=CHARCOAL, border_color=TEAL
        )
        self.manual_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.manual_entry.bind("<Return>", lambda _e: self._submit_manual())
        ctk.CTkButton(row1, text="Use Code", width=110, height=38, fg_color=TEAL, hover_color=TEAL_DARK,
                      command=self._submit_manual).pack(side="right")

        row2 = ctk.CTkFrame(alt, fg_color="transparent")
        row2.pack(fill="x", padx=14, pady=(2, 10))
        ctk.CTkButton(row2, text="Scan QR from Image File...", width=220, height=36, fg_color=SLATE, hover_color=TEAL_DARK,
                      command=self._scan_file).pack(side="left")
        ctk.CTkButton(row2, text="Cancel", width=110, height=36, fg_color="transparent", border_width=1, border_color=SLATE,
                      text_color="#AEC3C8", hover_color=SLATE, command=self.close).pack(side="right")

        self.protocol("WM_DELETE_WINDOW", self.close)
        self._start_camera()

    def _start_camera(self):
        if cv2 is None:
            self.cam_label.configure(text="Camera scanner unavailable (opencv-python not installed).\nUse 'Scan QR from Image File' or paste the code below.")
            return
        try:
            self.cap = cv2.VideoCapture(0, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(0)
            if not self.cap or not self.cap.isOpened():
                if self.cap:
                    self.cap.release()
                self.cap = cv2.VideoCapture(0)
        except Exception:
            self.cap = None

        if not self.cap or not self.cap.isOpened():
            self.cap = None
            self.cam_label.configure(text="No webcam detected.\nUse 'Scan QR from Image File' or paste your QR code below.")
            self.status_lbl.configure(text="Camera offline — image file or manual QR entry ready.", text_color="#FBBF24")
            return

        self.running = True
        self.status_lbl.configure(text="Camera active — point your Makany QR pass at the lens.", text_color=GREEN)
        self._poll_frame()

    def _poll_frame(self):
        if not self.running or not self.cap:
            return
        ok, frame = self.cap.read()
        if ok and frame is not None:
            data = ""
            try:
                data, pts, _ = self.detector.detectAndDecode(frame)
                if pts is not None and len(pts) > 0:
                    pts_int = pts[0].astype(int)
                    for i in range(len(pts_int)):
                        p1 = tuple(pts_int[i])
                        p2 = tuple(pts_int[(i + 1) % len(pts_int)])
                        cv2.line(frame, p1, p2, (0, 200, 120), 3)
            except Exception:
                data = ""

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            pil_img.thumbnail((540, 326))
            self._photo = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=pil_img.size)
            self.cam_label.configure(image=self._photo, text="")

            if data:
                self._finish(parse_qr_payload(data))
                return

        if self.running:
            self._after_id = self.after(35, self._poll_frame)

    def _scan_file(self):
        init_dir = str(PASS_DIR) if PASS_DIR.exists() else str(Path.home())
        path = filedialog.askopenfilename(
            parent=self,
            title="Select Makany QR Pass Image",
            initialdir=init_dir,
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            payload = decode_qr_from_image(path)
        except Exception as e:
            self.status_lbl.configure(text=f"Could not read image: {e}", text_color=RED)
            return
        if not payload:
            self.status_lbl.configure(text="No QR code found in that image. Try another file.", text_color=RED)
            return
        self._finish(payload)

    def _submit_manual(self):
        val = parse_qr_payload(self.manual_entry.get())
        if not val:
            self.status_lbl.configure(text="Please enter or scan a QR code first.", text_color=RED)
            return
        self._finish(val)

    def _finish(self, payload):
        self.result = payload
        cb = self.on_scan
        self.close()
        if cb:
            cb(payload)

    def close(self):
        self.running = False
        if self._after_id:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
