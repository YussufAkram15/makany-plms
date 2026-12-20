"""Data layer of the kiosk: a connection as the restricted Oracle user DEMO_KIOSK through its own gateway KIOSK_GATE, and the three calls the kiosk may make."""
import oracledb

SCHEMA = "PARKING"


class KioskDb:
    def __init__(self, password, dsn="localhost:1521/FREEPDB1"):
        # DEMO_KIOSK has no password: it is reached through its own gateway user KIOSK_GATE (not through the staff gateway DEMO_LOGIN)
        self.con = oracledb.connect(user="KIOSK_GATE[DEMO_KIOSK]", password=password, dsn=dsn)

    def close(self):
        try:
            self.con.close()
        except Exception:
            pass

    def rollback(self):
        self.con.rollback()

    def kiosks(self):
        cur = self.con.cursor()
        cur.execute(f"SELECT kiosk_id, lot_name, accepts_cash, accepts_card FROM {SCHEMA}.v_kiosks ORDER BY lot_name, kiosk_id")
        return cur.fetchall()

    def kiosk_quote(self, plate):
        """The stay of the car with this plate and what it owes now. Raises DatabaseError (ORA-20130) with a plain message when no car matches."""
        cur = self.con.cursor()
        out = [cur.var(str), cur.var(oracledb.DB_TYPE_TIMESTAMP), cur.var(oracledb.NUMBER), cur.var(str),
               cur.var(oracledb.NUMBER), cur.var(str), cur.var(oracledb.NUMBER), cur.var(oracledb.NUMBER), cur.var(oracledb.NUMBER)]
        cur.callproc(f"{SCHEMA}.PKG_KIOSK.QUOTE", [plate] + out)
        keys = ["lot", "entry", "minutes", "currency", "fee", "tax_name", "tax_rate", "tax", "total"]
        return dict(zip(keys, (o.getvalue() for o in out)))

    def kiosk_pay(self, plate, kiosk_id, method, expected_total):
        cur = self.con.cursor()
        pid, tot = cur.var(oracledb.NUMBER), cur.var(oracledb.NUMBER)
        cur.callproc(f"{SCHEMA}.PKG_KIOSK.PAY", [plate, kiosk_id, method, expected_total, pid, tot])
        return pid.getvalue(), tot.getvalue()

    def register_driver(self, first_name, last_name, email, national_id, phone, plate, color, kiosk_id):
        """First-time driver registration in Oracle. Returns dict with customer_id, vehicle_id, plate, qr_code."""
        cur = self.con.cursor()
        cid, vid = cur.var(oracledb.NUMBER), cur.var(oracledb.NUMBER)
        pnorm, qr = cur.var(str), cur.var(str)
        cur.callproc(f"{SCHEMA}.PKG_KIOSK.REGISTER_DRIVER",
                     [first_name, last_name, email, national_id or None, phone, plate, color or "White", kiosk_id, cid, vid, pnorm, qr])
        return {"customer_id": int(cid.getvalue()), "vehicle_id": int(vid.getvalue()), "plate": pnorm.getvalue(), "qr_code": qr.getvalue()}

    def qr_enter(self, qr_code, kiosk_id):
        """Scan QR code at entry gate: opens a PARKING_SESSION + TICKET in Oracle and returns entry details."""
        cur = self.con.cursor()
        out = [cur.var(oracledb.NUMBER), cur.var(str), cur.var(str), cur.var(str),
               cur.var(str), cur.var(str), cur.var(oracledb.DB_TYPE_TIMESTAMP), cur.var(str)]
        cur.callproc(f"{SCHEMA}.PKG_KIOSK.QR_ENTER", [qr_code, kiosk_id] + out)
        keys = ["session_id", "driver_name", "plate", "lot", "zone", "space_no", "entry", "ticket_no"]
        return dict(zip(keys, (o.getvalue() for o in out)))

    def qr_quote(self, qr_code, kiosk_id):
        """Scan QR code at exit machine: resolves the open stay and calculates the fare + tax via FN_EXIT_FEE."""
        cur = self.con.cursor()
        out = [cur.var(str), cur.var(str), cur.var(str), cur.var(str),
               cur.var(oracledb.DB_TYPE_TIMESTAMP), cur.var(oracledb.NUMBER), cur.var(str),
               cur.var(oracledb.NUMBER), cur.var(str), cur.var(oracledb.NUMBER), cur.var(oracledb.NUMBER), cur.var(oracledb.NUMBER)]
        cur.callproc(f"{SCHEMA}.PKG_KIOSK.QR_QUOTE", [qr_code, kiosk_id] + out)
        keys = ["driver_name", "plate", "lot", "space_no", "entry", "minutes", "currency", "fee", "tax_name", "tax_rate", "tax", "total"]
        return dict(zip(keys, (o.getvalue() for o in out)))
