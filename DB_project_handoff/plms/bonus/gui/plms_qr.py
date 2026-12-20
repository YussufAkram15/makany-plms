"""Makany QR Parking Pass generator and automatic SMTP email dispatcher (bonus).
Generates a Makany-branded QR access pass PNG for newly registered drivers and
automatically emails it (dual-MIME plain text + HTML + inline CID + PNG attachment).
All SMTP settings are read from the repository root .env file (never hardcoded)."""
import json
import os
import re
import smtplib
import threading
import uuid
from email.mime.application import MIMEApplication
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

try:
    import qrcode
except ImportError:
    qrcode = None

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
PASS_DIR = HERE / "qr_passes"

# Makany brand palette (matches plms_brand.py)
CHARCOAL = "#0F1F24"
TEAL = "#0E7C7B"
TEAL_DARK = "#0A5C5B"
MIST = "#F4F7F7"
SLATE = "#4A6066"
WHITE = "#FFFFFF"


def load_smtp_config(env_path=None):
    """Read SMTP settings from .env (and environment variables as fallback)."""
    cfg = {
        "sender_email": os.environ.get("SENDER_EMAIL", ""),
        "sender_password": os.environ.get("SENDER_PASSWORD", ""),
        "smtp_host": os.environ.get("SMTP_HOST", "smtp.gmail.com"),
        "smtp_port": int(os.environ.get("SMTP_PORT", "587")),
        "sender_name": os.environ.get("SENDER_NAME", "Makany Parking Access"),
    }
    p = Path(env_path) if env_path else (REPO_ROOT / ".env")
    if p.exists():
        for raw in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k == "SENDER_EMAIL":
                cfg["sender_email"] = v
            elif k == "SENDER_PASSWORD":
                cfg["sender_password"] = v.replace(" ", "")
            elif k == "SMTP_HOST" and v:
                cfg["smtp_host"] = v
            elif k == "SMTP_PORT" and v.isdigit():
                cfg["smtp_port"] = int(v)
            elif k == "SENDER_NAME" and v:
                cfg["sender_name"] = v
    return cfg


def build_qr_payload(customer_id, plate_number):
    """Canonical QR payload format expected by Oracle PKG_KIOSK."""
    return f"MAKANY-QR|{int(customer_id)}|{str(plate_number).strip().upper()}"


def parse_qr_payload(raw_text):
    """Normalize a scanned QR string (canonical MAKANY-QR|cid|plate or JSON) into canonical form."""
    if not raw_text:
        return ""
    text = str(raw_text).strip()
    if text.upper().startswith("MAKANY-QR|"):
        return text
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            cid = obj.get("customer_id") or obj.get("cid") or obj.get("id")
            plate = obj.get("plate") or obj.get("plate_number")
            if cid and plate:
                return build_qr_payload(cid, plate)
        except Exception:
            pass
    return text


def _load_font(size, bold=False):
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for fp in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()


def generate_qr_image(payload, box_size=10, border=4):
    """Return a crisp RGB PIL Image containing the QR code."""
    if qrcode is None:
        raise RuntimeError("The 'qrcode' package is not installed. Run: pip install qrcode")
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    return qr.make_image(fill_color=CHARCOAL, back_color=WHITE).convert("RGB")


def create_parking_pass_image(customer_id, driver_name, plate_number, qr_payload=None):
    """Render a 620x860 Makany digital parking access pass with embedded QR code."""
    payload = qr_payload or build_qr_payload(customer_id, plate_number)
    qr_img = generate_qr_image(payload, box_size=10, border=4)

    card_w, card_h = 620, 860
    card = Image.new("RGB", (card_w, card_h), MIST)
    draw = ImageDraw.Draw(card)

    # Header banner
    header_h = 150
    draw.rectangle([(0, 0), (card_w, header_h)], fill=CHARCOAL)
    draw.rectangle([(0, header_h - 6), (card_w, header_h)], fill=TEAL)
    draw.text((card_w // 2, 46), "MAKANY PARKING SYSTEMS", fill="#AEC3C8", font=_load_font(14, True), anchor="mm")
    draw.text((card_w // 2, 96), "DIGITAL ACCESS PASS", fill=WHITE, font=_load_font(30, True), anchor="mm")

    # Plate pill
    pill_y, pill_h, pill_w = header_h + 28, 42, 260
    pill_x0 = (card_w - pill_w) // 2
    draw.rounded_rectangle([(pill_x0, pill_y), (pill_x0 + pill_w, pill_y + pill_h)], radius=20, fill=TEAL)
    draw.text((card_w // 2, pill_y + pill_h // 2), f"PLATE: {plate_number.upper()}", fill=WHITE, font=_load_font(18, True), anchor="mm")

    # Driver name
    name_y = pill_y + pill_h + 36
    disp_name = driver_name if len(driver_name) <= 30 else driver_name[:28] + "..."
    draw.text((card_w // 2, name_y), disp_name, fill=CHARCOAL, font=_load_font(28, True), anchor="mm")

    # QR code container
    qr_box = 400
    qx0 = (card_w - qr_box) // 2
    qy0 = name_y + 34
    draw.rounded_rectangle([(qx0, qy0), (qx0 + qr_box, qy0 + qr_box)], radius=18, fill=WHITE, outline="#CBD5D8", width=2)
    target = 350
    resized = qr_img.resize((target, target), Image.Resampling.NEAREST)
    card.paste(resized, (qx0 + (qr_box - target) // 2, qy0 + (qr_box - target) // 2))

    # Footer
    fy1 = qy0 + qr_box + 34
    draw.text((card_w // 2, fy1), f"CUSTOMER ID: #{customer_id}", fill=CHARCOAL, font=_load_font(16, True), anchor="mm")
    draw.text((card_w // 2, fy1 + 28), "Scan at Entry Gate to enter  |  Scan at Kiosk to pay & exit", fill=SLATE, font=_load_font(13, False), anchor="mm")
    draw.text((card_w // 2, fy1 + 52), "The barrier opens automatically after a valid scan.", fill=SLATE, font=_load_font(12, False), anchor="mm")
    draw.rounded_rectangle([(0, 0), (card_w - 1, card_h - 1)], radius=12, outline="#CBD5D8", width=1)
    return card


def save_parking_pass(customer_id, driver_name, plate_number, qr_payload=None, out_dir=None):
    """Generate and save the Makany QR pass PNG to disk. Returns Path to the saved file."""
    target_dir = Path(out_dir) if out_dir else PASS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_plate = re.sub(r"[^A-Za-z0-9]+", "_", str(plate_number).upper()).strip("_") or "PASS"
    out_path = target_dir / f"makany_pass_{customer_id}_{safe_plate}.png"
    img = create_parking_pass_image(customer_id, driver_name, plate_number, qr_payload=qr_payload)
    img.save(out_path, format="PNG")
    return out_path


def compose_parking_pass_email(sender_email, sender_name, driver_name, driver_email, customer_id, plate_number, pass_image_path):
    """Build an anti-spam RFC 5322 dual-MIME email with inline CID pass preview and PNG attachment."""
    msg_root = MIMEMultipart("related")
    domain = sender_email.split("@")[-1] if "@" in sender_email else "makany.local"
    msg_root["Message-ID"] = make_msgid(idstring=f"makany-pass-{customer_id}-{uuid.uuid4().hex[:6]}", domain=domain)
    msg_root["Date"] = formatdate(localtime=True)
    msg_root["From"] = formataddr((sender_name, sender_email))
    msg_root["To"] = formataddr((driver_name, driver_email))
    msg_root["Reply-To"] = sender_email
    msg_root["Subject"] = f"Makany Parking — Your QR Access Pass ({plate_number.upper()})"
    msg_root["MIME-Version"] = "1.0"

    alt = MIMEMultipart("alternative")
    msg_root.attach(alt)

    first = driver_name.split()[0] if driver_name else "Driver"
    plain = (
        f"Hello {first},\n\n"
        f"Welcome to Makany Parking! Your registration is complete.\n\n"
        f"PASS DETAILS:\n"
        f"- Driver Name: {driver_name}\n"
        f"- Customer ID: #{customer_id}\n"
        f"- Vehicle Plate: {plate_number.upper()}\n\n"
        f"HOW TO USE YOUR QR PASS:\n"
        f"1. At Entry: Scan your QR code at the parking lot machine to record your entry time and open the barrier.\n"
        f"2. At Exit: Scan the same QR code at the self-service machine to calculate your stay fare, pay, and open the exit barrier.\n\n"
        f"Please save the attached QR pass image on your phone.\n\n"
        f"Best regards,\n"
        f"Makany Parking Systems\n"
    )
    alt.attach(MIMEText(plain, "plain", "utf-8"))

    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="margin:0;padding:0;background-color:#F4F7F7;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#0F1F24;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding:28px 10px;background-color:#F4F7F7;">
    <tr><td align="center">
      <table role="presentation" width="100%" style="max-width:560px;background:#FFFFFF;border-radius:12px;overflow:hidden;border:1px solid #CBD5D8;" cellspacing="0" cellpadding="0">
        <tr>
          <td style="background:#0F1F24;padding:24px;text-align:center;border-bottom:4px solid #0E7C7B;">
            <p style="margin:0;font-size:11px;letter-spacing:1.5px;text-transform:uppercase;color:#AEC3C8;font-weight:700;">Makany Parking Systems</p>
            <h1 style="margin:6px 0 0;font-size:22px;color:#FFFFFF;">Your Digital QR Access Pass</h1>
          </td>
        </tr>
        <tr>
          <td style="padding:26px;">
            <p style="margin:0 0 14px;font-size:16px;">Hello <strong>{driver_name}</strong>,</p>
            <p style="margin:0 0 18px;font-size:14px;line-height:1.6;color:#4A6066;">
              Your Makany parking account is now active. Use the QR pass below to enter and exit any Makany parking lot automatically.
            </p>
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#F4F7F7;border-radius:8px;padding:12px 16px;margin-bottom:20px;">
              <tr>
                <td style="font-size:14px;color:#4A6066;"><strong>Customer ID:</strong> #{customer_id}</td>
                <td align="right"><span style="background:#0E7C7B;color:#FFFFFF;font-size:12px;font-weight:700;padding:4px 10px;border-radius:12px;">{plate_number.upper()}</span></td>
              </tr>
            </table>
            <div style="text-align:center;margin:20px 0;">
              <img src="cid:makany_qr_pass" alt="Makany QR Pass" style="width:100%;max-width:300px;height:auto;border-radius:10px;border:1px solid #CBD5D8;" />
            </div>
            <div style="background:#E6F4F4;border-left:4px solid #0E7C7B;padding:12px 16px;border-radius:4px;font-size:13px;line-height:1.5;color:#0F1F24;">
              <strong>Entry:</strong> Scan this QR code at the lot machine to record your entry time and open the gate.<br/>
              <strong>Exit:</strong> Scan the same QR code to see your stay fee, pay, and open the exit gate.
            </div>
          </td>
        </tr>
        <tr>
          <td style="background:#F4F7F7;padding:12px 24px;text-align:center;border-top:1px solid #E2E8F0;font-size:12px;color:#4A6066;">
            Makany Parking Lot Management System
          </td>
        </tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""
    alt.attach(MIMEText(html, "html", "utf-8"))

    img_path = Path(pass_image_path)
    if img_path.exists():
        img_bytes = img_path.read_bytes()
        inline = MIMEImage(img_bytes, _subtype="png")
        inline.add_header("Content-ID", "<makany_qr_pass>")
        inline.add_header("Content-Disposition", "inline", filename=img_path.name)
        msg_root.attach(inline)

        attach = MIMEApplication(img_bytes, _subtype="png")
        attach.add_header("Content-Disposition", "attachment", filename=img_path.name)
        msg_root.attach(attach)

    return msg_root


def issue_and_email_qr_pass(customer_id, driver_name, driver_email, plate_number, qr_payload=None, env_path=None):
    """Generate the QR pass PNG and automatically email it via SMTP if configured in .env.
    Returns (emailed: bool, pass_path: Path, message: str)."""
    pass_path = save_parking_pass(customer_id, driver_name, plate_number, qr_payload=qr_payload)
    if not driver_email or "@" not in str(driver_email):
        return False, pass_path, f"QR pass saved locally ({pass_path.name}); no valid email address provided."

    cfg = load_smtp_config(env_path=env_path)
    if not cfg["sender_email"] or not cfg["sender_password"]:
        return False, pass_path, (
            f"QR pass saved to {pass_path.name}. "
            "Set SENDER_EMAIL and SENDER_PASSWORD in .env to enable automatic email delivery."
        )

    msg = compose_parking_pass_email(
        sender_email=cfg["sender_email"],
        sender_name=cfg["sender_name"],
        driver_name=driver_name,
        driver_email=driver_email,
        customer_id=customer_id,
        plate_number=plate_number,
        pass_image_path=pass_path,
    )
    def _send_via(use_ssl, port):
        if use_ssl:
            srv = smtplib.SMTP_SSL(cfg["smtp_host"], port, timeout=25)
        else:
            srv = smtplib.SMTP(cfg["smtp_host"], port, timeout=25)
            srv.ehlo()
            srv.starttls()
            srv.ehlo()
        try:
            srv.login(cfg["sender_email"], cfg["sender_password"])
            srv.send_message(msg)
        finally:
            try:
                srv.quit()
            except Exception:
                pass

    if cfg["smtp_port"] == 465:
        _send_via(True, 465)
    else:
        try:
            _send_via(False, cfg["smtp_port"])
        except (smtplib.SMTPConnectError, OSError):
            _send_via(True, 465)
    return True, pass_path, f"QR pass emailed automatically to {driver_email}!"


def issue_and_email_qr_pass_async(customer_id, driver_name, driver_email, plate_number, qr_payload=None, callback=None):
    """Run issue_and_email_qr_pass on a daemon background thread so the GUI never freezes."""
    def _worker():
        try:
            ok, path, msg = issue_and_email_qr_pass(customer_id, driver_name, driver_email, plate_number, qr_payload=qr_payload)
        except Exception as e:
            ok, path, msg = False, None, f"QR pass email failed: {e}"
        if callback:
            callback(ok, path, msg)

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t
